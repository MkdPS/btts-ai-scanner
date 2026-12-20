"""Frozen descriptive comparison of contextual filters using OpenFootball FT/HT.

A-1 proxy cases are re-used exactly (not official TOP/stakes). BTTS comparison
is a separate comparable-level sample, NOT the LDEM or production BTTS test.
No event order exists in these sources. Never tune on these outcomes.
"""
from collections import defaultdict, Counter
from datetime import date
import argparse
import json
import math
from pathlib import Path
from .backtest import DIVISIONS, read_season, proxy_history, table
from .context_features import Observation, profile, four_directions, combined_state

SCHEMA="context-audit-v1"
MIN_SAMPLE=3
RATE=70
WINDOW=10


def measurement(rows, outcome="won"):
    n=len(rows)
    wins=sum(r[outcome] is True for r in rows)
    ci=None
    if n:
        p=wins/n
        z=1.96
        d=1+z*z/n
        c=(p+z*z/(2*n))/d
        h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
        ci=[round(max(0,c-h)*100,2),round(min(1,c+h)*100,2)]
    ht_known=[r["first_half"] for r in rows if type(r.get("first_half")) is bool]
    return dict(n=n,won=wins,lost=n-wins,rate_pct=round(100*wins/n,2) if n else None,
                wilson95_pct=ci,first_half_known=len(ht_known),first_half_yes=sum(ht_known),
                first_half_rate_pct=round(100*sum(ht_known)/len(ht_known),2) if ht_known else None)


def summarize(rows, variants):
    return dict(baseline=measurement(rows),
                variants={k:{s:measurement([r for r in rows if r[k]==s])
                             for s in ("confirmed","not_confirmed","insufficient")}
                          for k in variants})


def audit(folder,frozen):
    schedules={}
    for d in DIVISIONS:
        for div in (d,d.replace(".1",".2")):
            for y in range(2016,2025):
                schedules[div,y]=read_season(folder,y,div)[0]
    proxy_keys={(r["league"],r["season"],r["day"],r["home"],r["away"],r["target"])
                for r in frozen["proxy_records"] if r["setback"]}
    a_rows=[]; btts_rows=[]; coverage=[]
    for d in DIVISIONS:
        for year in range(2021,2025):
            games=schedules[d,year]
            if not games or any(not schedules[d,p] for p in range(year-5,year)):
                continue
            if any(schedules[d,p][-1].day>=games[0].day for p in range(year-5,year)):
                continue
            levels={team:proxy_history(team,d,year,schedules)[0] for team in table(games)[0]}
            past=defaultdict(list)
            days=defaultdict(list)
            for m in games:days[m.day].append(m)
            for day,batch in sorted(days.items()):
                cutoff=date.fromisoformat(day)
                for m in batch:
                    h,a=m.home,m.away
                    hl,al=levels[h],levels[a]
                    if hl is None or al is None:
                        continue
                    hp=profile(past[h],cutoff,al,WINDOW,"home")
                    ap=profile(past[a],cutoff,hl,WINDOW,"away")
                    # Four independent evidential branches, not four probabilities multiplied.
                    directions=four_directions(hp,ap)
                    if hl!=al:
                        btts_rows.append(dict(won=m.ft[0]>0 and m.ft[1]>0,
                            first_half=None, league=d,season=year,
                            phase="early" if min(len(past[h]),len(past[a]))<5 else "later",
                            four=combined_state(directions.values(),MIN_SAMPLE,RATE)))
                    for target,opp,tp,op in ((h,a,hp,ap),(a,h,ap,hp)):
                        if (d,year,day,h,a,target) not in proxy_keys:
                            continue
                        ref=tp["metrics"]["reference"]
                        defence=op["metrics"]["conceded_comparable_or_weaker"]
                        normal=tp["metrics"]["scored"]
                        a_rows.append(dict(won=m.goals(target)>0,first_half=m.first_half(target),league=d,season=year,
                            reference=combined_state([ref],MIN_SAMPLE,RATE),
                            defence=combined_state([defence],MIN_SAMPLE,RATE),
                            combined=combined_state([ref,defence],MIN_SAMPLE,RATE),
                            simple_scoring=combined_state([normal],MIN_SAMPLE,RATE)))
                # All same-date outcomes withheld until every fixture assessed.
                for m in batch:
                    for side,t,o,i in (("home",m.home,m.away,0),("away",m.away,m.home,1)):
                        past[t].append(Observation(f"{d}:{year}:{m.day}:{m.home}:{m.away}",cutoff,side,o,levels[o],
                            m.ft[i],m.ft[1-i],m.ht[i] if m.ht else None,m.ht[1-i] if m.ht else None))
            coverage.append(dict(league=d,season=year,matches=len(games)))
    if len(a_rows)!=len(proxy_keys):
        raise ValueError(f"frozen proxy cohort mismatch {len(a_rows)} vs {len(proxy_keys)}")
    av=("reference","defence","combined","simple_scoring"); bv=("four",)
    return dict(schema=SCHEMA,mode="descriptive_proxy",production_selections=0,
        protocol=dict(window=WINDOW,minimum_sample_per_branch=MIN_SAMPLE,rate_threshold_pct=RATE,
                      same_venue=True,day_cutoff="strictly_before",fit="none",event_sequence="unavailable"),
        coverage=coverage,
        team_goal=summarize(a_rows,av),
        btts=summarize(btts_rows,bv),
        btts_by_phase={p:summarize([r for r in btts_rows if r["phase"]==p],bv) for p in ("early","later")},
        btts_by_league={d:summarize([r for r in btts_rows if r["league"]==d],bv) for d in DIVISIONS},
        btts_by_season={str(y):summarize([r for r in btts_rows if r["season"]==y],bv) for y in range(2021,2025)},
        limits=["Rangs proxy, pas TOP officiels; niveau historique et enjeux officiels non prouvés.",
                "BTTS : confrontations de niveaux proxy différents, pas LDEM ni scanner BTTS actuel.",
                "Fenêtre de saison uniquement; début de saison souvent insuffisant.",
                "Événements ordonnés absents; réaction, type de but et late goal non mesurés.",
                "Seuil expérimental fixé pour décrire, non optimisé; résultats non indépendants et non prospectifs.",
                "Intervalles Wilson descriptifs, sans correction de dépendance entre clubs.",
                "Aucune mise ni cote : aucune rentabilité mesurable."])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--sources",type=Path,required=True)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=audit(a.sources,json.loads(a.baseline.read_text()))
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
