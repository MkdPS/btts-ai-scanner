"""Version A: independent retrospective research; never publishes selections.

The proxy audit is deliberately NOT a validation of the training rules. Official
historical club status and actual pre-match stakes require separately sourced
evidence. All chronological features exclude the target day.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse

DIVISIONS = ("en.1", "de.1", "es.1", "it.1", "fr.1")
SOURCE = "https://raw.githubusercontent.com/openfootball/football.json/master/"
VERSION = "team-goal-A-1"
STAKE_KINDS = {"title", "champions_league", "europa", "conference", "survival"}
REGULAR = re.compile(r"(?:Regular, )?Matchday [0-9]+")
GROUPS = ("TOP1_home","TOP2_home","TOP3_home","TOP1_away","TOP2_away")


@dataclass(frozen=True)
class Match:
    day: str
    home: str
    away: str
    ft: tuple
    ht: tuple | None

    def side(self, team):
        return "home" if team == self.home else "away"

    def goals(self, team):
        return self.ft[0 if team == self.home else 1]

    def points(self, team):
        g, a = self.ft if team == self.home else self.ft[::-1]
        return 3 if g > a else 1 if g == a else 0

    def first_half(self, team):
        if self.goals(team) == 0:
            return False
        return None if self.ht is None else self.ht[0 if team == self.home else 1] > 0


def score(value):
    return isinstance(value, list) and len(value) == 2 and all(type(x) is int and x >= 0 for x in value)


def period(year):
    return f"{year}-{str(year+1)[-2:]}"


def key_for(year, division):
    return f"{period(year)}_{division}.json"


def source_link(year, division):
    return SOURCE + f"{period(year)}/{division}.json"


def read_season(folder, year, division):
    path = folder / key_for(year, division)
    meta = {"season":year,"division":division,"source":source_link(year,division)}
    if not path.exists():
        return None, dict(meta, status="unavailable")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        meta["sha256_canonical"] = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",",":")).encode()).hexdigest()
        rows = [r for r in payload["matches"] if REGULAR.fullmatch(str(r.get("round","")))]
        meta["excluded_non_regular"] = len(payload["matches"])-len(rows)
        games, pairs, appearances, clubs = [], set(), set(), set()
        for r in rows:
            h, a, d = r["team1"], r["team2"], r["date"]
            if not (isinstance(h,str) and isinstance(a,str) and h and a and h!=a and date.fromisoformat(d).isoformat()==d):
                raise ValueError("invalid identity/date")
            if not year <= date.fromisoformat(d).year <= year+1:
                raise ValueError("date outside season")
            if (h,a) in pairs or (d,h) in appearances or (d,a) in appearances:
                raise ValueError("duplicate match or same-day team")
            pairs.add((h,a)); appearances.update(((d,h),(d,a))); clubs.update((h,a))
            sc=r.get("score") or {}
            if not score(sc.get("ft")):
                raise ValueError("incomplete final scores")
            ht=sc.get("ht")
            if ht is not None and (not score(ht) or any(x>y for x,y in zip(ht,sc["ft"]))):
                ht=None
            games.append(Match(d,h,a,tuple(sc["ft"]),tuple(ht) if ht is not None else None))
        n=len(clubs)
        if n<4 or len(pairs)!=n*(n-1):
            raise ValueError("not a complete double round robin")
        if division.endswith(".1"):
            expected = 18 if division=="de.1" or (division=="fr.1" and year>=2023) else 20
            if n!=expected:
                raise ValueError("unexpected league size")
        games.sort(key=lambda m:(m.day,m.home,m.away))
        return games,dict(meta,status="complete_reconstructed",matches=len(games),teams=n,
                          ht_missing=sum(m.ht is None for m in games),latest=games[-1].day)
    except (ValueError,TypeError,KeyError,AttributeError,IndexError) as exc:
        return None,dict(meta,status="excluded",reason=str(exc))


def table(games):
    pts, played=Counter(),Counter()
    for m in games:
        for t in (m.home,m.away):
            pts[t]+=m.points(t);played[t]+=1
    return pts,played


def ranges(pts, team):
    p=pts[team]
    return (1+sum(v>p for v in pts.values()),sum(v>=p for v in pts.values()))


def proxy_band(ranks):
    """Fixed rank bands for source coverage; NOT official UEFA qualifications."""
    a,b=ranks
    def band(x):
        return 1 if x<=2 else 2 if x<=4 else 3 if x<=6 else 4
    return band(a) if band(a)==band(b) else None


def classify(bands):
    """Require five known seasons; strongest cumulative 4/5 status.
    Four documented non-European/lower seasons establish inferior status;
    mixed histories are not guessed.
    """
    if len(bands)!=5 or any(type(x) is not int or x not in (1,2,3,4) for x in bands):
        return None
    for level in (1,2,3):
        if sum(b<=level for b in bands)>=4:
            return level
    return 4 if bands.count(4)>=4 else None


def proxy_history(team, division, year, schedules):
    bands, details=[],[]
    for y in range(year-5,year):
        first=schedules.get((division,y))
        second=schedules.get((division.replace(".1",".2"),y))
        if first is None:
            return None,[]
        pts,_=table(first)
        if team in pts:
            r=ranges(pts,team); b=proxy_band(r)
            details.append({"season":y,"rank_range":r,"band":b,"division":division})
        elif second is not None and second[-1].day < schedules[(division,year)][0].day and team in table(second)[0]:
            b=4;details.append({"season":y,"band":4,"division":division.replace(".1",".2")})
        else:
            return None,[]
        bands.append(b)
    return classify(bands),details


def valid_evidence(e, day):
    if not isinstance(e,dict) or not isinstance(e.get("reason"),str) or not e["reason"].strip():
        return False
    try:
        url=urlparse(e["source_url"])
        as_of=date.fromisoformat(e["published_date"])
        return url.scheme=="https" and bool(url.hostname) and not url.username and as_of<date.fromisoformat(day) 
    except (ValueError,KeyError,TypeError,AttributeError):
        return False


def official_history(team, year, division, day, evidence):
    """Explicit, manually reviewed seasonal evidence only.
    An authoritative source must substantiate title contender / UCL / EL/ECL /
    non-European or lower-division status for each completed season.
    The code checks structure and chronology, not the truth of a URL.
    """
    bands=[]
    for y in range(year-5,year):
        rows=[e for e in evidence if isinstance(e,dict) and e.get("team")==team and e.get("league")==division and e.get("season")==y]
        if len(rows)!=1 or not valid_evidence(rows[0],day) or not rows[0].get("reviewer"):
            return None
        e=rows[0]
        if date.fromisoformat(e["published_date"])<date(y+1,1,1):
            return None
        bands.append(e.get("band"))
    return classify(bands)


def proxy_stakes(pts,played,team,teams,level):
    """Pre-audit approximation: 3-point proximity to a hypothetical boundary
    in the second half of a season. Not official qualification or proof of stakes.
    All points are reconstructed with no sanctions or tie-break assumption.
    """
    if not played[team] or played[team] < teams-1 or len(pts)!=teams:
        return []
    p=pts[team]
    order=sorted(pts.values(),reverse=True)
    lo,hi=ranges(pts,team)
    out=[]
    # Only relevant structural and survival boundaries, not all neighbors.
    boundaries=[("title",1)] if level==1 else []
    if level in (1,2):boundaries.append(("champions_league",4))
    if level in (1,2,3):boundaries.append(("europe",6))
    # Three relegation places used only as a screen, not official regulations.
    boundaries.append(("survival",teams-3))
    remaining=2*(teams-1)-played[team]
    if remaining<=0:return []
    for kind,k in boundaries:
        # target is at most one win away from crossing the boundary; not
        # mathematically secure/remote under this simplified points screen.
        if hi<=k:
            gap=p-order[k]
            if 0<=gap<=3 and any(played[t]<2*(teams-1) for t in pts if t!=team and pts[t]>=p-gap):
                out.append(kind)
        elif lo>k:
            gap=order[k-1]-p
            if 0<=gap<=3 and gap<=3*remaining:out.append(kind)
        elif lo<=k<hi:
            out.append(kind)
    return out


def strict_stakes(match,division,team,evidence):
    rows=[e for e in evidence if isinstance(e,dict) and e.get("league")==division and e.get("day")==match.day
          and e.get("home")==match.home and e.get("away")==match.away and e.get("team")==team]
    if len(rows)!=1:return None
    e=rows[0]
    if (valid_evidence(e,match.day) and e.get("reviewer") and e.get("kind") in STAKE_KINDS
        and e.get("direction") in ("defend","gain") and e.get("concrete_consequence") is True
        and e.get("outcome_blinded") is True):
        return e["kind"]
    return None


def evaluate(games,division,year,schedules,evidence):
    clubs=sorted(table(games)[0]); n=len(clubs)
    known={t:proxy_history(t,division,year,schedules) for t in clubs}
    strict={}
    for t in clubs:
        strict[t]=official_history(t,year,division,games[0].day,evidence.get("seasonal",[]))
    past=defaultdict(list); pts=Counter({t:0 for t in clubs});played=Counter({t:0 for t in clubs})
    counters=Counter(); records=[]; strict_rows=[]
    days=defaultdict(list)
    for m in games:days[m.day].append(m)
    for day,batch in sorted(days.items()):
        for m in batch:
            for t,o in ((m.home,m.away),(m.away,m.home)):
                counters["team_matches"]+=1
                side=m.side(t); previous=past[t][-1] if past[t] else None
                if not previous or previous.side(t)==side:continue
                counters["opposite_venue_previous"]+=1
                setback=previous.points(t)<3
                base=dict(league=division,season=year,day=day,home=m.home,away=m.away,
                          target=t,opponent=o,side=side,setback=setback,previous_day=previous.day,
                          previous_points=previous.points(t),won=m.goals(t)>0,first_half=m.first_half(t))
                lvl=known[t][0];opp=known[o][0]
                if lvl in (1,2,3) and (side=="home" or lvl<=2) and opp is not None and opp>lvl:
                    counters["proxy_structural_eligible"]+=1
                    stakes=proxy_stakes(pts,played,t,n,lvl)
                    if stakes:
                        current_rank=ranges(pts,t); opponent_rank=ranges(pts,o)
                        profile="target_low_current" if current_rank[0]>n-4 else "opponent_high_current" if opponent_rank[1]<=6 else "other"
                        records.append(dict(base,tier=lvl,opponent_tier=opp,stakes_proxy=stakes,
                                            profile=profile,rank_range=current_rank,opponent_rank_range=opponent_rank))
                sl,so=strict[t],strict[o]
                if sl in (1,2,3) and (side=="home" or sl<=2) and so is not None and so>sl:
                    counters["documented_structure"]+=1
                    stake=strict_stakes(m,division,t,evidence.get("stakes",[]))
                    if stake:
                        strict_rows.append(dict(base,tier=sl,opponent_tier=so,stake=stake))
        # Never update standings or previous results before all same-day targets.
        for m in batch:
            for t in (m.home,m.away):
                past[t].append(m);pts[t]+=m.points(t);played[t]+=1
    return dict(counters),records,strict_rows,dict(proxy_known_teams=sum(v[0] is not None for v in known.values()),
                                                   official_known_teams=sum(v is not None for v in strict.values()),teams=n)


def metrics(rows):
    n=len(rows); wins=sum(r["won"] for r in rows); ht_known=sum(r["first_half"] is not None for r in rows)
    ht=sum(r["first_half"] is True for r in rows)
    return dict(n=n,won=wins,lost=n-wins,rate_pct=round(100*wins/n,2) if n else None,
                first_half_known=ht_known,first_half_yes=ht,first_half_unknown=n-ht_known,
                first_half_rate_known_pct=round(100*ht/ht_known,2) if ht_known else None,
                first_half_lower_pct=round(100*ht/n,2) if n else None,
                first_half_upper_pct=round(100*(ht+n-ht_known)/n,2) if n else None)


def summarize(rows):
    picks=[r for r in rows if r["setback"]]
    return dict(cohort=metrics(picks),controls_previous_win=metrics([r for r in rows if not r["setback"]]),
                groups={g:metrics([r for r in picks if f"TOP{r['tier']}_{r['side']}"==g]) for g in GROUPS},
                profiles={g:metrics([r for r in picks if r.get("profile")==g]) for g in
                          ("target_low_current","opponent_high_current","other")})


def report(folder, first=2016, last=2024, evidence=None):
    evidence=evidence or {}
    schedules={}; coverage=[]; evals=[]; proxy=[]; strict=[]; counts=Counter()
    for d in DIVISIONS:
        for div in (d,d.replace(".1",".2")):
            for y in range(first,last+1):
                g,meta=read_season(folder,y,div);coverage.append(meta)
                schedules[(div,y)]=g
    for d in DIVISIONS:
        for y in range(first+5,last+1):
            games=schedules[(d,y)]
            if games is None or any(schedules.get((d,p)) is None for p in range(y-5,y)):
                evals.append(dict(league=d,season=y,status="excluded_incomplete_five_season_window"));continue
            if any(schedules[d,p][-1].day>=games[0].day for p in range(y-5,y)):
                evals.append(dict(league=d,season=y,status="excluded_nonchronological_window"));continue
            c,p,s,info=evaluate(games,d,y,schedules,evidence)
            counts.update(c);proxy.extend(p);strict.extend(s)
            evals.append(dict(league=d,season=y,status="audited",matches=len(games),**info))
    return dict(version=VERSION,mode="experimental",production_selections=0,
                validation_status="unvalidated" if not any(r["setback"] for r in strict) else "documented_retrospective_only",
                coverage=coverage,evaluation_windows=evals,counters=dict(counts),
                strict=summarize(strict),proxy_audit=summarize(proxy),
                strict_records=strict,proxy_records=proxy,
                roi=None,limitations=["Proxy ranks, not actual UEFA qualification or title contention.",
                  "Points reconstructed: deductions and official tie-breaks not inferred.",
                  "Proxy stakes are not documented real sporting stakes.",
                  "Exact names only; lower divisions must be documented. Missing identity remains unknown.",
                  "No actual historical odds, no calibrated probability, no profit claim.",
                  "First-half result only; goal minute is unavailable in this source.",
                  "Retrospective results are not independent forecasts. No production selections."])


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--sources",type=Path,required=True)
    parser.add_argument("--evidence",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    evidence=json.loads(args.evidence.read_text()) if args.evidence else {}
    result=report(args.sources,evidence=evidence)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
