import unittest
from copy import deepcopy
from collections import Counter
from datetime import datetime, timezone

from experiments.academy.current_standings import build, fixture_context
from experiments.academy.standings_repair import LEAGUE, SEASON, RESULTS

NOW = datetime(2026, 12, 27, 6, tzinfo=timezone.utc)
SCOPE = {"rows": [{"provider_id": LEAGUE, "status": "provider_candidate_with_matches", "division": 1}]}


def match(i, day, h, a, g, b):
    return dict(id=str(i), league_id=LEAGUE, season=SEASON, country="POR",
                source_catalogue="PitchAPI /leagues", status="finished", date=day,
                home_team_id=h, away_team_id=a, score_home=g, score_away=b)


def sample():
    names = {t: n for _, h, hn, a, an, _, _ in RESULTS for t, n in ((h, hn), (a, an))}
    names.update({"s": "Santa Clara", "n": "Nacional"})
    ids = list(names)
    games = [match(i, "2026-12-26", ids[i+1], ids[i], 0, 0) for i in range(0, len(ids), 2)]
    return games, names


def cache(games, names, season=SEASON, now=NOW):
    counts = Counter(t for g in games for t in (g["home_team_id"], g["away_team_id"]))
    return {"generated_at": now.isoformat(), "leagues": {LEAGUE: dict(
        league_id=LEAGUE, season=season, teams_count=len(names), matches_processed=len(games),
        league_name="Liga Portugal", teams={t: dict(team_name=n, matches=counts[t]) for t, n in names.items()})}}


class StandingsRepairTests(unittest.TestCase):
    def test_supplement_and_provenance(self):
        games, names = sample()
        original = deepcopy(games)
        report = build(games, cache(games, names), SCOPE, NOW)
        league = report["leagues"][LEAGUE]
        self.assertEqual((league["provider_matches"], league["matches"]), (9,17))
        self.assertEqual(league["repair"]["supplemented_matches"], 8)
        self.assertEqual(games, original)
        rows = {r["team_name"]: r for r in league["standings"]}
        self.assertEqual((rows["FC Porto"]["played"], rows["FC Porto"]["points"]), (2,4))
        self.assertEqual((rows["Benfica"]["played"], rows["Benfica"]["points"]), (2,2))
        context = fixture_context(report, {"side":"home","research_identity":{
            "league_id":LEAGUE,"season":SEASON,"home_team_id":"t_0dVrhE","away_team_id":"t_30Ofp1"}})
        self.assertFalse(context["official"])
        self.assertEqual(context["repair"]["supplemented_matches"], 8)

    def test_backfill_idempotent_and_next_day_refresh(self):
        games, names = sample()
        added = [match(100+i, day,h,a,g,b) for i,(day,h,_,a,_,g,b) in enumerate(RESULTS)]
        for n in (1, 8):
            combined = games + added[:n]
            r = build(combined, cache(combined,names), SCOPE,NOW)["leagues"][LEAGUE]
            self.assertEqual(r["matches"],17)
            self.assertEqual(r["repair"]["supplemented_matches"],8-n)
            self.assertEqual(r["repair"]["provider_confirmed_matches"],n)
        tomorrow = datetime(2026,12,28,6,tzinfo=timezone.utc)
        combined = games + [match(200,"2026-12-27","s","t_0dVrhE",1,2)]
        r = build(combined,cache(combined,names,now=tomorrow),SCOPE,tomorrow)["leagues"][LEAGUE]
        self.assertEqual(r["matches"],18)
        self.assertEqual(r["repair"]["supplemented_matches"],8)
        self.assertEqual(r["latest_match_date"],"2026-12-27")

    def test_conflicts_and_wrong_mapping_fail_closed(self):
        games,names=sample()
        day,h,_,a,_,g,b=RESULTS[0]
        for conflict in (match(100,day,h,a,g+1,b),match(100,"2026-08-08",h,a,g,b),
                         match(100,day,h,"s",0,0)):
            combined=games+[conflict]
            self.assertNotIn(LEAGUE,build(combined,cache(combined,names),SCOPE,NOW)["leagues"])
        wrong=dict(names); wrong[h]="Wrong"
        self.assertNotIn(LEAGUE,build(games,cache(games,wrong),SCOPE,NOW)["leagues"])

    def test_season_isolation(self):
        games,names=sample()
        season="2027/2028"
        games=[dict(g,season=season) for g in games]
        r=build(games,cache(games,names,season),SCOPE,NOW)["leagues"][LEAGUE]
        self.assertEqual(r["matches"],9)
        self.assertIsNone(r["repair"])

    def test_scotland_missing_result_and_repeat_pairing(self):
        from experiments.academy.standings_repair import reconcile, SC_LEAGUE, SC_RESULTS, SC_VERIFIED_AT
        day,h,hn,a,an,g,b=SC_RESULTS[0]
        teams={h:{"team_name":hn},a:{"team_name":an}}
        later={"date":"2026-12-01","home_team_id":h,"away_team_id":a,"score_home":3,"score_away":0}
        args=(SC_LEAGUE,SEASON,teams)
        additions,proof=reconcile(*args,[later],SC_VERIFIED_AT,"2026-12-26")
        self.assertEqual(len(additions),1)
        self.assertEqual(additions[0]["score_home"],1)
        self.assertEqual(proof["scope"],"standings_only")
        self.assertEqual(reconcile(*args,[later,*additions],SC_VERIFIED_AT,"2026-12-26")[0],[])
        wrong=dict(additions[0],score_home=2)
        with self.assertRaises(ValueError):reconcile(*args,[wrong],SC_VERIFIED_AT,"2026-12-26")
