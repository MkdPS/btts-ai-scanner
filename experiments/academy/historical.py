"""Chronological experimental audit on real OpenFootball full-time scores.
Proxy tier and stake are explicitly NOT the Academy's documented criteria.
No dates/teams/outcomes invented. No retrospective enrollment into live ledgers.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
from experiments.team_goal_a.backtest import (DIVISIONS,read_season,table,proxy_history,proxy_stakes)
from experiments.team_goal_a.context_audit import measurement
from .protocol import VERSION, status, top_facts, ldem_facts, top_evaluation, ldem_evaluation


def report(folder, first=2016, last=2024):
    schedules={}; coverage=[]; windows=[]; top=[]; ldem=[]; counts=Counter()
    for div in DIVISIONS:
        for league in (div,div.replace(".1",".2")):
            for y in range(first,last+1):
                g,meta=read_season(folder,y,league)
                schedules[league,y]=g;coverage.append(meta)
    for d in DIVISIONS:
        for year in range(first+5,last+1):
            games=schedules[d,year]
            if not games or any(not schedules[d,p] for p in range(year-5,year)) or any(
                schedules[d,p][-1].day>=games[0].day for p in range(year-5,year)):
                windows.append(dict(league=d,season=year,status="excluded_incomplete_or_nonchronological"))
                continue
            clubs=sorted(table(games)[0]); n=len(clubs)
            levels={team:proxy_history(team,d,year,schedules)[0] for team in clubs}
            past=defaultdict(list); pts=Counter({t:0 for t in clubs}); played=Counter({t:0 for t in clubs})
            days=defaultdict(list)
            for m in games:days[m.day].append(m)
            for day,batch in sorted(days.items()):
                for m in batch:
                    counts["matches"]+=1
                    h,a=m.home,m.away
                    # All results are evaluated AFTER determining flags from prior dates.
                    lf,_=ldem_facts(m,past[h],past[a])
                    lstate=status(lf)
                    oldflags=dict(lf)
                    if past[a]:
                        oldflags["favorite_home_setback"]=past[a][-1].points(a)<3
                    lold=status(oldflags)
                    tier_ok=levels[a] in (1,2) and levels[h] is not None and levels[h]>levels[a]
                    stakes=proxy_stakes(pts,played,a,n,levels[a]) if tier_ok else []
                    strict=ldem_evaluation(m,d,past[h],past[a],{},[])
                    ldem.append(dict(league=d,season=year,won=m.ft[0]>0 and m.ft[1]>0,
                        factual=lstate,old=lold,complete=all(v is not None for v in lf.values()),proxy_structure=tier_ok,
                        proxy_stakes=bool(stakes),strict=strict["status"]))
                    for t,o in ((h,a),(a,h)):
                        counts["team_matches"]+=1
                        lvl,opp=levels[t],levels[o]
                        proxy_label=None if lvl is None else "OTHER" if lvl==4 else f"TOP{lvl}"
                        tf=top_facts(m,t,past[t],proxy_label)
                        strict=top_evaluation(m,d,t,past[t],{},[])
                        disparity=lvl in (1,2,3) and opp is not None and opp>lvl
                        stakes=proxy_stakes(pts,played,t,n,lvl) if disparity else []
                        cohort=tf["eligible_top_venue"] is True and tf["previous_opposite_venue"] is True and disparity and bool(stakes)
                        series=0
                        for r in reversed(past[t]):
                            if r.points(t)==3:break
                            series+=1
                        top.append(dict(league=d,season=year,won=m.goals(t)>0,first_half=m.first_half(t),
                            venue=m.side(t),tier=lvl,proxy=cohort,setback=tf["previous_setback"] is True,
                            streak=series,strict=strict["status"]))
                for m in batch:
                    for t in (m.home,m.away):
                        past[t].append(m);pts[t]+=m.points(t);played[t]+=1
            windows.append(dict(league=d,season=year,status="audited",matches=len(games),
                known_proxy_teams=sum(v is not None for v in levels.values()),teams=n))
    def lm(rows):
        known=[r for r in rows if r["complete"]]
        return dict(all_matches=measurement(rows),complete_factual_window=measurement(known),
            corrected_facts=measurement([r for r in known if r["factual"]=="passed"]),
            previous_v1_facts=measurement([r for r in known if r["old"]=="passed"]),
            removed_away_setback=measurement([r for r in known if r["old"]=="passed" and r["factual"]!="passed"]),
            corrected_plus_proxy_structure=measurement([r for r in known if r["factual"]=="passed" and r["proxy_structure"]]),
            corrected_plus_proxy_stakes=measurement([r for r in known if r["factual"]=="passed" and r["proxy_structure"] and r["proxy_stakes"]]),
            strict=measurement([r for r in rows if r["strict"]=="passed"]),
            strict_unknown=sum(r["strict"]=="unknown" for r in rows))
    def tm(rows):
        cohort=[r for r in rows if r["proxy"] and r["setback"]]
        return dict(proxy=measurement(cohort),control_previous_win=measurement([r for r in rows if r["proxy"] and not r["setback"]]),
            streak={k:measurement([r for r in cohort if min(r["streak"],3)==int(k[0])]) for k in ("1","2","3+")},
            groups={f"TOP{t}_{v}":measurement([r for r in cohort if r["tier"]==t and r["venue"]==v]) for t,v in ((1,"home"),(2,"home"),(3,"home"),(1,"away"),(2,"away"))},
            strict=measurement([r for r in rows if r["strict"]=="passed"]),
            strict_unknown=sum(r["strict"]=="unknown" for r in rows))
    return dict(schema=VERSION,mode="historical_proxy_only",production_selections=0,
        coverage=coverage,windows=windows,counts=dict(counts),
        ldem=lm(ldem),team_goal=tm(top),
        by_season={str(y):{"ldem":lm([r for r in ldem if r["season"]==y]),
            "team_goal":tm([r for r in top if r["season"]==y])} for y in range(first+5,last+1)},
        by_league={d:{"ldem":lm([r for r in ldem if r["league"]==d]),
            "team_goal":tm([r for r in top if r["league"]==d])} for d in DIVISIONS},
        limitations=["Rangs proxy, pas qualifications officielles ni budgets/ambitions documentés.",
            "TOP4 explicitement non assimilé à un statut non européen ; aucune preuve historique de maintien récurrent fournie.",
            "Enjeux proxy, cinq saisons complètes antérieures ; pas de données de jeu ni de cotes.",
            "La checklist factuelle LDEM n'est pas la méthode complète : pas de comportement ou d'enjeu vérifié.",
            "Les données événementielles, réactions et tirs ne sont pas disponibles ; aucun seuil inventé.",
            "Les intervalles Wilson sont descriptifs, ne corrigent pas les répétitions de clubs.",
            "Aucune mise, aucune prédiction prospective, aucune validation de rentabilité."])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--sources",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    a.output.write_text(json.dumps(report(a.sources),ensure_ascii=False,indent=2)+"\n")
