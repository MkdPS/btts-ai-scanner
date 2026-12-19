"""Chronological replay of pre-match team-specific goals in the first half or from minute 75 onward."""
import argparse
from collections import Counter, defaultdict
from datetime import date
from itertools import groupby
import json
from pathlib import Path

from app.directional_recurrence import MARKETS, RULES, WINDOWS, directional_profile, window_profile
from experiments.model_validation.chronological import TRAIN_END, TEST_END, clean_archive
from experiments.model_validation.first_half_research import verified_flags


def collect(archive, events, market):
    if market not in MARKETS:
        raise ValueError("Invalid market")
    def in_period(g):
        return g["minute"] <= 45 if market == "first_half" else g["minute"] >= 75
    groups, exclusions = clean_archive(archive, TEST_END)
    rows = {w: [] for w in WINDOWS}
    domestic = verified_count = 0
    for (league, season), games in sorted(groups.items()):
        days = Counter((r["date"], t) for r in games for t in (r["home_team_id"], r["away_team_id"]))
        if max(days.values()) > 1:
            exclusions["ambiguous_team_date_rows"] += len(games)
            continue
        domestic += len(games)
        verified, _, _ = verified_flags(games, events)
        verified_count += len(verified)
        prior = defaultdict(list)
        for day, batch in groupby(sorted(games, key=lambda g: (g["date"], g["id"])), key=lambda g: g["date"]):
            batch = list(batch)
            if TRAIN_END < day <= TEST_END:
                for game in batch:
                    if game["id"] not in verified:
                        exclusions["missing_target_events"] += 1
                        continue
                    hid, aid = game["home_team_id"], game["away_team_id"]
                    goals = {g["team_id"] for g in verified[game["id"]] if in_period(g)}
                    for w in WINDOWS:
                        hp = window_profile(prior[hid][-20:], w, date.fromisoformat(day), "home", market)
                        ap = window_profile(prior[aid][-20:], w, date.fromisoformat(day), "away", market)
                        if hp is None or ap is None:
                            exclusions[f"window_{w}_insufficient_or_incomplete"] += 1
                            continue
                        for team, tp, op in ((hid, hp, ap), (aid, ap, hp)):
                            rows[w].append({"match_id":game["id"], "date":day,"league":league,
                                "team_id":team,"team_goal":team in goals,"any_goal":bool(goals),
                                **directional_profile(tp, op)})
            # No target or same-day results can enter its own features.
            for game in batch:
                known = game["id"] in verified
                goals = {g["team_id"] for g in verified.get(game["id"], []) if in_period(g)}
                h,a = game["home_team_id"],game["away_team_id"]
                for team, opponent, venue in ((h,a,"home"),(a,h,"away")):
                    prior[team].append({"date":day, "venue":venue, "event_available":known,
                        f"{market}_scored":team in goals if known else None,
                        f"{market}_conceded":opponent in goals if known else None})
    return rows, {"archive_rows":len(archive),"eligible_domestic_rows":domestic,
                  "verified_goal_event_rows":verified_count,"exclusions":dict(exclusions)}


def summary(rows):
    def stats(r):
        games = {x["match_id"]:x["any_goal"] for x in r}
        n=len(r); hits=sum(x["team_goal"] for x in r)
        # Directional outcomes and deduplicated match outcomes are different targets.
        return {"team_observations":n,"team_wins":hits,"team_hit_rate":round(100*hits/n,2) if n else None,
                "unique_matches":len(games),"match_wins":sum(games.values()),
                "match_hit_rate":round(100*sum(games.values())/len(games),2) if games else None,
                "leagues":len({x["league"] for x in r})}
    return {"baseline":stats(rows), **{rule:stats([r for r in rows if r["rules"][rule]]) for rule in RULES}}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path);parser.add_argument("events",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    archive=json.loads(args.archive.read_text());events=json.loads(args.events.read_text())
    archive=list(archive.values()) if isinstance(archive,dict) else archive
    report={"protocol":"directional-prematch-recurrence-v1","historical_from":"2026-11-01",
            "historical_through":TEST_END,"threshold":75,"markets":{},
            "notes":["Team goal in the chosen period (45+ included in first half, 90+ included in 75+) and any match goal are separate outcomes.",
                     "Complete previous 10 or 20 league matches, no skipping missing events, strict prior dates.",
                     "Both attack and opponent concession must reach 75% for concordance; no averaging away a weak side.",
                     "Venue confirmation requires five verified matches at the relevant venue from the chosen window and both venue rates >=75%.",
                     "Fixed descriptive rules; no calibrated probabilities, odds or profit claims.",
                     "Provider archive date only, not a reconstruction of actual pre-match predictions."]}
    for market in MARKETS:
        rows,quality=collect(archive,events,market)
        report["markets"][market]={"quality":quality,"windows":{str(w):{"full":summary(rows[w]),
                "december":summary([r for r in rows[w] if r["date"]>="2026-12-01"])} for w in WINDOWS}}
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    for market, data in report["markets"].items():
        print(market, json.dumps({w: d["full"] for w,d in data["windows"].items()}, indent=2))

if __name__=="__main__":
    main()
