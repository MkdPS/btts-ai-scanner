"""Isolated v2 prospective calculations; no production scanner imports."""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from itertools import groupby
PILOT_LEAGUES = frozenset({
    "l_3hvsne", "l_47077Y", "l_1Isor4", "l_4DWyTT", "l_0ErfuF",
    "l_3kyHLd", "l_0ahLw8", "l_1W6idJ", "l_3FJFUl", "l_0275VP",
    "l_4WFCIZ", "l_0ALvwF", "l_0jy5yE",
})
THRESHOLD = 75.0
MIN_TOTAL = 8
MIN_VENUE = 5
MIN_LEAGUE = 30
PRIOR_MATCHES = 3
GAP_PPG = 0.5
HOLDOUT_START = "2026-11-01"


@dataclass(frozen=True)
class Match:
    id: str
    day: str
    league: str
    season: str
    home: str
    away: str
    hg: int
    ag: int

    @classmethod
    def from_record(cls, r: dict) -> Match:
        if r.get("status") != "finished":
            raise ValueError("non-final match")
        fields = [r.get(k) for k in ("id", "date", "league_id", "season", "home_team_id", "away_team_id")]
        if any(not isinstance(v, str) or not v.strip() for v in fields):
            raise ValueError("missing identity/date")
        match_id, day, league, season, home, away = fields
        if date.fromisoformat(day).isoformat() != day or home == away:
            raise ValueError("invalid date or teams")
        def goals(k):
            v = r.get(k)
            if type(v) is int and v >= 0:
                return v
            if type(v) is str and v.isascii() and v.isdigit():
                return int(v)
            raise ValueError("missing/invalid goals")
        return cls(match_id, day, league, season, home, away, goals("score_home"), goals("score_away"))


@dataclass(frozen=True)
class TeamGame:
    day: str
    home: bool
    gf: int
    ga: int

    @property
    def points(self) -> int:
        return 3 if self.gf > self.ga else 1 if self.gf == self.ga else 0



VERSION = "team-goal-context-v2-experimental"
PILOT_START, PILOT_END = "2026-11-01", "2026-12-17"
ELO_INITIAL, ELO_K, ELO_HOME = 1500.0, 20.0, 60.0
ELO_GAP = 100.0  # Fixed exploratory assumption, NOT a proven structural hierarchy.

def iso_timestamp(value):
    if not isinstance(value, str) or "T" not in value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None



def target_score(target, opponent, prior, side, cutoff_day):
    """Same symmetric four-part index as the original home-team prototype."""
    if side not in ("home", "away"):
        raise ValueError("invalid target venue")
    if any(x.day >= cutoff_day for x in (*target,*opponent,*prior)):
        raise ValueError("same-day/future data")
    target=sorted(target,key=lambda x:x.day);opponent=sorted(opponent,key=lambda x:x.day)
    home=side=="home"
    tv=[g for g in target if g.home==home][-10:]
    ov=[g for g in opponent if g.home!=home][-10:]
    samples={"target_total":len(target),"opponent_total":len(opponent),"target_venue":len(tv),
             "opponent_venue":len(ov),"league_prior":len(prior)}
    if min(len(target),len(opponent))<MIN_TOTAL or min(len(tv),len(ov))<MIN_VENUE or len(prior)<MIN_LEAGUE:
        return {"status":"insufficient_history","samples":samples,"score":None}
    base=sum((g.hg if home else g.ag)>0 for g in prior)/len(prior)
    def smooth(games,pred):
        return (sum(pred(g) for g in games)+PRIOR_MATCHES*base)/(len(games)+PRIOR_MATCHES)
    comp={"target_scores_at_venue":smooth(tv,lambda g:g.gf>0),
          "opponent_concedes_at_venue":smooth(ov,lambda g:g.ga>0),
          "target_scores_recently":sum(g.gf>0 for g in target[-5:])/5,
          "opponent_concedes_recently":sum(g.ga>0 for g in opponent[-5:])/5}
    score=100*sum(w*v for w,v in zip((.40,.35,.15,.10),comp.values()))
    ppg_gap=sum(g.points for g in target)/len(target)-sum(g.points for g in opponent)/len(opponent)
    return {"status":"scored","samples":samples,"score":score,"passes_score":score>=THRESHOLD,
            "components":comp,"league_target_goal_frequency":base,"ppg_gap":ppg_gap,
            "last_match_away_setback":not target[-1].home and target[-1].points<3,
            "target_last_two_venue_scored":sum(g.gf>0 for g in tv[-2:]),
            "opponent_last_two_venue_conceded":sum(g.ga>0 for g in ov[-2:])}


def elo_batch(ratings, matches):
    """Update after all matches on a day: no same-day games inform forecasts."""
    change=defaultdict(float)
    for m in matches:
        home,away=ratings.get(m.home,ELO_INITIAL),ratings.get(m.away,ELO_INITIAL)
        expected=1/(1+10**((away-home-ELO_HOME)/400))
        actual=1 if m.hg>m.ag else .5 if m.hg==m.ag else 0
        delta=ELO_K*(actual-expected)
        change[m.home]+=delta
        change[m.away]-=delta
    for team,delta in change.items():
        ratings[team]=ratings.get(team,ELO_INITIAL)+delta


def eligible_groups(rows):
    groups=defaultdict(list); reject=Counter(); duplicate_ids=set(); by_id={}; conflicted_groups=set()
    for row in rows:
        try:
            if not isinstance(row,dict): raise ValueError("invalid row")
            m=Match.from_record(row)
        except (TypeError,ValueError,KeyError):
            reject["invalid"]+=1; continue
        if m.league not in PILOT_LEAGUES:
            reject["outside_pilot"]+=1;continue
        if m.id in by_id:
            reject["duplicate"]+=1
            if m!=by_id[m.id]:
                duplicate_ids.add(m.id)
                conflicted_groups.update(((m.league,m.season),(by_id[m.id].league,by_id[m.id].season)))
            continue
        by_id[m.id]=m
    # All records for ambiguous IDs are excluded; their league-season is quarantined.
    if duplicate_ids:
        reject["conflicting_duplicate_ids"]=len(duplicate_ids)
    for m in by_id.values():
        group=(m.league,m.season)
        if group not in conflicted_groups:
            groups[group].append(m)
    for key,items in list(groups.items()):
        appearance=Counter((m.day,team) for m in items for team in (m.home,m.away))
        if max(appearance.values(),default=0)>1:
            reject["ambiguous_day_league_season"]+=1
            del groups[key]
    return groups,dict(reject)



def fixtures_from_scanner_snapshot(rows, snapshot, observed_at):
    """Optional bridge to existing scanner results, not full worldwide coverage.

    The published scanner payload has names but no team IDs. Require a unique
    exact league/name pair in the pilot archive, never guess a fuzzy match.
    """
    when=iso_timestamp(snapshot.get("generated_at"))
    if when is None or when>observed_at or (observed_at-when)>timedelta(hours=2):
        raise ValueError("scanner snapshot missing, future, or stale")
    indexes=defaultdict(lambda:defaultdict(set))
    for row in rows:
        try:
            if not isinstance(row,dict): raise ValueError("invalid row")
            m=Match.from_record(row)
        except (TypeError,ValueError,KeyError):
            continue
        if m.league not in PILOT_LEAGUES or m.day>=observed_at.date().isoformat():
            continue
        league=row.get("league_name")
        if not isinstance(league,str):
            continue
        for side,team in (("home",m.home),("away",m.away)):
            info=row.get(side+"_team")
            if isinstance(info,dict) and isinstance(info.get("name"),str):
                indexes[league][(m.league,m.season,info["name"])].add(team)
    fixtures=[];diagnostics=Counter()
    for f in snapshot.get("all_matches",[]):
        if not isinstance(f,dict) or f.get("status") not in {"scheduled","not_started","upcoming"}:
            continue
        league,home,away=f.get("league"),f.get("home_team"),f.get("away_team")
        index=indexes.get(league,{})
        if not index:
            diagnostics["league_outside_pilot_or_missing"]+=1;continue
        possibilities=[]
        for (lid,season,name),ids in index.items():
            opp=index.get((lid,season,away),set())
            if name==home and len(ids)==len(opp)==1 and ids!=opp:
                possibilities.append((lid,season,next(iter(ids)),next(iter(opp))))
        if len(possibilities)!=1:
            diagnostics["ambiguous_or_unmatched_identity"]+=1;continue
        lid,season,hid,aid=possibilities[0]
        fixtures.append({"id":f.get("match_id"),"league_id":lid,"season":season,
                         "home_team_id":hid,"away_team_id":aid,"home_team":home,"away_team":away,
                         "status":f.get("status"),"time_utc":f.get("kickoff_datetime_utc")})
    return fixtures,dict(diagnostics)



def scan_new(rows, snapshot, observed_at):
    """Same v2 score, freeze first observation; reject ambiguous fixture identity."""
    fixtures, bridge = fixtures_from_scanner_snapshot(rows, snapshot, observed_at)
    cutoff = observed_at.date().isoformat()
    groups, rejections = eligible_groups(rows)
    diagnostics, observations = Counter(), []
    ids = Counter(f.get("id") for f in fixtures)
    cache = {}
    for f in fixtures:
        mid, lid, season, home, away = (f.get(k) for k in ("id","league_id","season","home_team_id","away_team_id"))
        ko = iso_timestamp(f.get("time_utc"))
        if (not all(isinstance(v,str) and v for v in (mid,lid,season,home,away))
            or ids[mid]!=1 or home==away or not ko or not observed_at < ko < observed_at+timedelta(days=7)):
            diagnostics["invalid_or_duplicate_fixture"]+=1
            continue
        games = groups.get((lid,season),[])
        if not games or any(g.id==mid for g in games):
            diagnostics["missing_group_or_already_finished"]+=1
            continue
        if (lid,season) not in cache:
            prev=[g for g in games if g.day<cutoff]
            hist,ratings=defaultdict(list),{}
            for _,batch in groupby(sorted(prev,key=lambda x:(x.day,x.id)),key=lambda x:x.day):
                daily=list(batch);elo_batch(ratings,daily)
                for m in daily:
                    hist[m.home].append(TeamGame(m.day,True,m.hg,m.ag))
                    hist[m.away].append(TeamGame(m.day,False,m.ag,m.hg))
            cache[(lid,season)]=(prev,hist,ratings)
        prev,hist,ratings=cache[(lid,season)]
        for side,t,o in (("home",home,away),("away",away,home)):
            r=target_score(hist[t],hist[o],prev,side,cutoff)
            if r["status"]!="scored":
                diagnostics["insufficient_team_history"]+=1
                continue
            gap=ratings.get(t,ELO_INITIAL)-ratings.get(o,ELO_INITIAL)
            observations.append(dict(match_id=mid,team_id=t,opponent_id=o,side=side,league_id=lid,season=season,
                kickoff_utc=ko.isoformat(),observed_at=observed_at.isoformat(),model_version=VERSION,
                team_name=f["home_team" if side=="home" else "away_team"],
                opponent_name=f["away_team" if side=="home" else "home_team"],
                score=r["score"],passes_score=r["passes_score"],samples=r["samples"],components=r["components"],
                elo_gap=round(gap,2),relative_level_proxy=gap>=ELO_GAP,
                home_setback_variant=side=="home" and r["last_match_away_setback"],
                research_status="incomplete",production_selection=False))
    return observations,dict(diagnostics),rejections,bridge
