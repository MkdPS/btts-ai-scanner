"""Initial source-backed England register and outcome-free historical review queue.

The queue is for evidence gathering only. Qualification is not an official TOP
classification, title contention is positively documented (absence is not
evidence of absence), and no sporting-stakes proof is inferred from points.
No target-match score, half-time score, result, odds or prediction is exported.
"""
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

from experiments.team_goal_a.backtest import read_season

# Explicit cross-season spellings from the actual OpenFootball English files.
CANONICAL = {
    "AFC Bournemouth": ("AFC Bournemouth",),
    "Arsenal": ("Arsenal", "Arsenal FC"),
    "Aston Villa": ("Aston Villa", "Aston Villa FC"),
    "Brighton & Hove Albion": ("Brighton & Hove Albion", "Brighton & Hove Albion FC"),
    "Brentford": ("Brentford", "Brentford FC"),
    "Burnley": ("Burnley", "Burnley FC"),
    "Cardiff City": ("Cardiff City", "Cardiff City FC"),
    "Chelsea": ("Chelsea", "Chelsea FC"),
    "Crystal Palace": ("Crystal Palace", "Crystal Palace FC"),
    "Everton": ("Everton", "Everton FC"),
    "Fulham": ("Fulham", "Fulham FC"),
    "Huddersfield Town": ("Huddersfield Town", "Huddersfield Town AFC"),
    "Ipswich Town": ("Ipswich Town", "Ipswich Town FC"),
    "Leeds United": ("Leeds United", "Leeds United FC"),
    "Leicester City": ("Leicester City", "Leicester City FC"),
    "Liverpool": ("Liverpool", "Liverpool FC"),
    "Luton Town": ("Luton Town", "Luton Town FC"),
    "Manchester City": ("Manchester City", "Manchester City FC"),
    "Manchester United": ("Manchester United", "Manchester United FC"),
    "Newcastle United": ("Newcastle United", "Newcastle United FC"),
    "Norwich City": ("Norwich City", "Norwich City FC"),
    "Nottingham Forest": ("Nottingham Forest", "Nottingham Forest FC"),
    "Sheffield United": ("Sheffield United", "Sheffield United FC"),
    "Southampton": ("Southampton", "Southampton FC"),
    "Sunderland": ("Sunderland", "Sunderland AFC"),
    "Tottenham Hotspur": ("Tottenham Hotspur", "Tottenham Hotspur FC"),
    "Watford": ("Watford", "Watford FC"),
    "West Bromwich Albion": ("West Bromwich Albion", "West Bromwich Albion FC"),
    "West Ham United": ("West Ham United", "West Ham United FC"),
    "Wolverhampton Wanderers": ("Wolverhampton Wanderers", "Wolverhampton Wanderers FC"),
}
ALIASES = {alias: name for name, aliases in CANONICAL.items() for alias in aliases}
COMPETITIONS = ("ucl", "uel", "uecl")


def canonical(name):
    return ALIASES.get(name)


def source_ok(url):
    try:
        split = urlparse(url)
        return split.scheme == "https" and split.hostname in {
            "www.premierleague.com", "editorial.uefa.com", "www.uefa.com"
        } and not split.username
    except (ValueError,TypeError):
        return False


def validate_registry(registry):
    if registry.get("league") != "en.1" or registry.get("schema") != "team-goal-a-qualifications-v1":
        raise ValueError("unexpected registry")
    seasons={}
    for s in registry["seasons"]:
        year=s["season"]
        pub=date.fromisoformat(s["published_date"])
        if type(year) is not int or year in seasons or pub.year!=year+1:
            raise ValueError("duplicate or misdated season")
        teams=[t for c in COMPETITIONS for t in s[c]]
        if not teams or len(set(teams))!=len(teams) or any(t not in CANONICAL for t in teams):
            raise ValueError("duplicate or unknown club")
        if not set(s["title_attested"]).issubset(s["ucl"]):
            raise ValueError("title confirmation must also have UCL right in this registry")
        if not s["sources"] or not all(source_ok(u) for u in s["sources"]):
            raise ValueError("unapproved official source")
        if any(o["team"] in teams for o in s["other_route"]):
            raise ValueError("cup-only route mixed with league rights")
        seasons[year]=s
    return seasons


def membership(games):
    if games is None:
        return set()
    seen=defaultdict(set)
    for m in games:
        for name in (m.home,m.away):
            c=canonical(name)
            if c is not None:seen[c].add(name)
    # Ambiguous aliases in the same division/season stay unresolved.
    return {c for c,names in seen.items() if len(names)==1}


def dossier(team, year, cutoff, seasons, members):
    records=[]
    for y in range(year-5,year):
        s=seasons.get(y)
        if not s or date.fromisoformat(s["published_date"])>=date.fromisoformat(cutoff):
            return None
        first,second=members.get((y,1),set()),members.get((y,2),set())
        if team in first and team not in second:
            competition=next((c for c in COMPETITIONS if team in s[c]),None)
            records.append(dict(season=y,league="en.1",right=competition or "none",
                                title_attested=team in s["title_attested"]))
        elif team in second and team not in first and not any(team in s[c] for c in COMPETITIONS):
            records.append(dict(season=y,league="en.2",right="none",title_attested=False))
        else:
            return None
    n_title=sum(r["title_attested"] for r in records)
    n_ucl=sum(r["right"]=="ucl" for r in records)
    n_europe=sum(r["right"]!="none" for r in records)
    # A *documentary level* is not a final structural class. Positive title
    # attestations alone may prove >=4. Lower levels are conservative evidence,
    # not assertions that no other title contention ever occurred.
    label=1 if n_title>=4 else 2 if n_ucl>=4 else 3 if n_europe>=4 else 4 if n_europe<=1 else None
    return dict(documentary_level=label,title_attested=n_title,ucl_rights=n_ucl,
                european_rights=n_europe,seasons=records)


def candidate_queue(source_folder, registry):
    seasons=validate_registry(registry)
    schedules={};members={}
    for y in range(2018,2025):
        for level in (1,2):
            games,_=read_season(source_folder,y,f"en.{level}")
            schedules[y,level]=games
            members[y,level]=membership(games)
    records=[];coverage=[]
    for y in (2023,2024):
        games=schedules[y,1]
        if games is None:continue
        dossiers={t:dossier(t,y,games[0].day,seasons,members) for t in members[y,1]}
        coverage.append(dict(season=y,clubs=len(members[y,1]),
                            complete_dossiers=sum(d is not None for d in dossiers.values()),
                            documentary_levels=dict(Counter(str(d["documentary_level"]) for d in dossiers.values() if d))))
        grouped=defaultdict(list)
        for match in games:grouped[match.day].append(match)
        previous={}
        for day,matches in sorted(grouped.items()):
            for m in matches:
                home,away=canonical(m.home),canonical(m.away)
                if not home or not away:continue
                for target,opponent,side in ((home,away,"home"),(away,home,"away")):
                    t,o=dossiers.get(target),dossiers.get(opponent)
                    last=previous.get(target)
                    if not t or not o or not last:continue
                    lvl,opp=t["documentary_level"],o["documentary_level"]
                    if lvl not in (1,2,3) or opp is None or opp<=lvl:continue
                    # Provisional ordering by documentary evidence only. A lower
                    # level is not yet a proven structural disparity; manual
                    # review is required, especially for TOP1 vs TOP2.
                    if side=="away" and lvl==3:continue
                    prev_day,prev_side,prev_points=last
                    if prev_side==side or prev_points==3:continue
                    row=dict(league="en.1",season=y,day=day,home=home,away=away,target=target,
                             opponent=opponent,side=side,previous_day=prev_day,
                             previous_result="draw" if prev_points==1 else "loss",
                             target_evidence=t,opponent_evidence=o,
                             review_status="awaiting_pre_match_stakes",
                             eligible_for_production=False)
                    row["id"]=hashlib.sha256(json.dumps([row[k] for k in ("league","season","day","home","away","target")],separators=(",",":")).encode()).hexdigest()[:20]
                    records.append(row)
            # Update previous results only AFTER all targets of this date were
            # emitted; future/target match outcomes cannot enter the queue.
            for m in matches:
                for name,side in ((m.home,"home"),(m.away,"away")):
                    c=canonical(name)
                    if c:previous[c]=(m.day,side,m.points(name))
    return dict(schema="team-goal-a-review-queue-v1",mode="documentary_only",
                production_selections=0,coverage=coverage,records=records)


def summary(registry,queue,stakes):
    seasons=validate_registry(registry)
    ids={r["id"]:r for r in queue["records"]}
    valid=[]
    for e in stakes:
        r=ids.get(e.get("id"))
        if not r or e.get("review_status")!="context_documented_not_independently_reviewed":
            raise ValueError("unmatched or improperly marked context evidence")
        if date.fromisoformat(e["published_date"])>=date.fromisoformat(r["day"]):
            raise ValueError("pre-match date required")
        p=urlparse(e["source_url"])
        if p.scheme!="https" or not p.hostname or p.username or not e.get("reason"):
            raise ValueError("invalid contextual evidence")
        if e.get("kind") not in {"title","champions_league","europa","conference","survival"}:
            raise ValueError("invalid stake")
        if e["id"] in {x["id"] for x in valid}:
            raise ValueError("duplicate contextual evidence")
        # Never asserts a blind-review flag or adds to strict report.
        valid.append(dict(e,day=r["day"],home=r["home"],away=r["away"],target=r["target"]))
    return dict(schema="team-goal-a-documentary-report-v1",mode="documentary_only",
                production_selections=0,strict_added=0,season_count=len(seasons),
                league_rights_count=sum(len(s[c]) for s in seasons.values() for c in COMPETITIONS),
                source_count=len({u for s in seasons.values() for u in s["sources"]}),
                seasons=[dict(season=s["season"],published_date=s["published_date"],ucl=len(s["ucl"]),
                              uel=len(s["uel"]),uecl=len(s["uecl"]),sources=s["sources"],note=s["note"])
                         for s in seasons.values()],
                review_queue_count=len(ids),context_documented_count=len(valid),
                context_pending_count=len(ids)-len(valid),contexts=valid,
                coverage=queue["coverage"],scope=registry["scope"],
                limitations=["Droits de championnat, pas statut TOP définitif; preuve positive de titre seulement.",
                             "Archives de championnat ouvertes pour identité et précédent match; ne remplacent pas une source officielle.",
                             "File historique 2023/24 et 2024/25 sans résultat du match cible; aucun dossier validé en aveugle.",
                             "Le classement actuel et l'enjeu doivent être vérifiés individuellement; aucune sélection ni probabilité."])


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--sources",type=Path,required=True)
    parser.add_argument("--registry",type=Path,required=True)
    parser.add_argument("--stakes",type=Path)
    parser.add_argument("--queue",type=Path,required=True)
    parser.add_argument("--summary",type=Path,required=True)
    args=parser.parse_args()
    reg=json.loads(args.registry.read_text(encoding="utf-8"))
    queue=candidate_queue(args.sources,reg)
    stakes=json.loads(args.stakes.read_text(encoding="utf-8")) if args.stakes else []
    doc=summary(reg,queue,stakes)
    for path,obj in ((args.queue,queue),(args.summary,doc)):
        path.write_text(json.dumps(obj,ensure_ascii=False,indent=None if path==args.queue else 2,separators=(",",":") if path==args.queue else None)+"\n",encoding="utf-8")
