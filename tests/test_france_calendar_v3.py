import copy
import json
import unittest
from datetime import datetime, timezone, timedelta
from experiments.academy import france_calendar_v3 as mod
from experiments.academy.france_standings_crosscheck import REFERENCE

NAMES = ["PSG","OM","Paris FC","OL","AS Monaco","Rennes","LOSC","FC Lorient","Brest",
         "RC Lens","OGC Nice","Toulouse FC","Le Mans FC","Troyes","Strasbourg",
         "AJ Auxerre","Angers SCO","Havre AC"]
PAIRS = [(8,1),(7,15),(4,10),(11,16),(13,5),(12,3),(6,14),(2,17),(9,0)]
NOW = datetime(2026,12,28,10,tzinfo=timezone.utc)

def fixture():
    doc=json.loads(REFERENCE.read_text())
    rows=[dict(r,team_name=("Paris Saint-Germain" if r["source_name"]=="PSG" else r["source_name"]),rank_min=r["rank"],rank_max=r["rank"]) for r in doc["rows"]]
    local=dict(season=doc["season"],standings=rows)
    table="".join(f'<a href="/fr/club-sheet/l1_championship_club_2026_{i}/info">'
                  f'<div>{i+1}</div><div>{name}</div><div>{r["points"]}</div><div>{r["played"]}</div>'
                  f'<div>{r["wins"]}-{r["draws"]}-{r["losses"]}</div></a>'
                  for i,(name,r) in enumerate(zip(NAMES,rows)))
    cards="".join(f'<a href="/fr/match-sheet/l1_championship_match_{i+100}" '
                  f'aria-label="{NAMES[h]} contre {NAMES[a]}, à 21H sur Ligue 1+ 3"></a>'
                  for i,(h,a) in enumerate(PAIRS))
    row=dict(side="home",research_identity=dict(league_id=mod.LEAGUE,season=local["season"],
             home_team_id=rows[4]["team_id"],away_team_id=rows[10]["team_id"]),
             missing=["sporting_stake"],strict_candidate=False)
    report=dict(status="fresh",rows=[row],current_standings=dict(as_of=NOW.isoformat(),
                leagues={mod.LEAGUE:local}))
    return table+cards, local, report

def current_format(html, *, dated=False):
    import re
    html=re.sub(r'/fr/club-sheet/l1_championship_club_2026_(\d+)/info',
                lambda m:f'/fr/club/{m[1]}/club-{m[1]}/info',html)
    html=re.sub(r'/fr/match-sheet/l1_championship_match_(\d+)',
                lambda m:f'/fr/match/{m[1]}/home-away',html)
    if dated:
        html=html.replace(' aria-label=', ' data-academy-day="samedi 2 jan." data-academy-round="Journée 15" aria-label=')
    return "<title>Calendrier des matchs officiels 2026/2027 de la Ligue 1 McDonald's</title>"+html


class TestCalendar(unittest.TestCase):
    def test_current_public_routes_require_actual_season_title(self):
        html,local,_=fixture()
        modern=current_format(html,dated=True)
        table,cards,diff=mod.parse(modern,local)
        self.assertEqual(len(table),18)
        self.assertEqual(len(cards),9)
        self.assertEqual(diff,[])
        self.assertEqual(cards[0]["official_fixture_id"],"100")
        self.assertEqual(cards[0]["source_url"],"https://ligue1.com/fr/match/100/home-away")
        self.assertEqual(cards[0]["displayed_day"],"samedi 2 jan.")
        from experiments.academy.france_slate_v3 import card_kickoff
        self.assertEqual(card_kickoff(cards[0],local["season"],NOW),datetime(2027,1,2,20,tzinfo=timezone.utc))
        for bad in (modern.split("</title>",1)[1], modern.replace("2026/2027","2025/2026"),
                    modern.replace("/fr/club/1/club-1/","/fr/club/0/club-1/"),
                    modern.replace("/fr/match/101/","/fr/match/100/")):
            with self.assertRaises(ValueError):
                mod.parse(bad,local)

    def test_current_renderer_preserves_title_and_rejects_conflicting_copies(self):
        import re
        html,local,r=fixture()
        modern=current_format(html,dated=True)
        title=re.search(r'<title>(.*?)</title>',modern)[1]
        anchors=re.findall(r'<a .*?</a>',modern)
        clubs,cards=anchors[:18],anchors[18:]
        normalized=mod.normalize_rendered_links(clubs+clubs[:1],cards+cards[:1],title=title)
        self.assertEqual(mod.parse(normalized,local),mod.parse(modern,local))
        with self.assertRaises(ValueError):
            mod.normalize_rendered_links(clubs,cards)
        with self.assertRaisesRegex(ValueError,"browser_conflicting_visible_links"):
            mod.normalize_rendered_links(clubs,cards+[cards[0].replace("21H","20H")],title=title)
        mod.enrich(r,NOW,lambda:current_format(html),lambda:normalized)
        self.assertEqual(r["france_official_calendar"]["collection_mode"],"rendered_public_page")
        self.assertFalse(r["france_official_calendar"]["admission_use"])

    def test_current_dated_full_round_reconciles_and_retains_checkpoint(self):
        from experiments.academy.france_slate_v3 import card_kickoff
        from experiments.academy.france_partial_slate_v3 import retained_checkpoint
        html,local,r=fixture()
        modern=current_format(html,dated=True)
        _,cards,_=mod.parse(modern,local)
        scan=[dict(match_id=f"m_{i}",research_identity={
                    "league_id":mod.LEAGUE,"season":local["season"],
                    "home_team_id":c["home_team_id"],"away_team_id":c["away_team_id"]},
                   kickoff_datetime_utc=card_kickoff(c,local["season"],NOW).isoformat(),
                   status="not_started",date_missing_from_provider=False)
              for i,c in enumerate(cards)]
        registry={"snapshots":[]}
        mod.enrich(r,NOW,lambda:current_format(html),lambda:modern,scan_matches=scan,registry=registry)
        self.assertTrue(r["france_official_calendar"]["admission_use"])
        self.assertEqual(len(registry["snapshots"][0]["fixtures"]),9)
        self.assertIsNotNone(retained_checkpoint(r,NOW+timedelta(minutes=30)))
        changed=copy.deepcopy(r)
        changed["france_full_slate_evidence"]["snapshot"]["fixtures"][0]["source_url"]=(
            "https://ligue1.com/fr/match/999/home-away")
        self.assertIsNone(retained_checkpoint(changed,NOW+timedelta(minutes=30)))

    def test_checkpoint_accepts_only_exact_current_or_legacy_source_identity(self):
        from experiments.academy.france_partial_slate_v3 import verified_source_url
        for ident,url,expected in (
                ("100","https://ligue1.com/fr/match/100/home-away",True),
                ("100","https://ligue1.com/fr/match/101/home-away",False),
                ("100","https://ligue1.com/fr/match/100/home-away/stats",False),
                ("100","https://other.invalid/fr/match/100/home-away",False),
                ("l1_championship_match_100","https://ligue1.com/fr/match-sheet/l1_championship_match_100",True)):
            self.assertEqual(verified_source_url(dict(official_fixture_id=ident,source_url=url)),expected)

    def test_partial_calendar_preserves_only_independently_reconciled_rank(self):
        from experiments.academy.france_rank_evidence_v3 import verify
        html,local,r=fixture()
        table_only=html[:html.index('<a href="/fr/match-sheet/')]
        def candidate(report):
            row=report["rows"][0]
            row.update(match_id="m_demo",method="team_goal",division=1,structural_admission=True,
                       kickoff_datetime_utc=(NOW+timedelta(days=2)).isoformat(),
                       context_roster_ids=[x["team_id"] for x in local["standings"]])
            row["current_points"]={"as_of":NOW.isoformat(),
                "target":local["standings"][4],"opponent":local["standings"][10]}
            return row
        row=candidate(r)
        check={"match_id":row["match_id"],"research_identity":row["research_identity"],
               "kickoff_datetime_utc":row["kickoff_datetime_utc"],"reviewed_at":NOW.isoformat(),
               "source_url":mod.SOURCE,"confirmed":True,"competition_type":"league","division":1}
        registry={"snapshots":[],"fixture_checks":[check]}
        mod.enrich(r,NOW,lambda:"<title>Ligue 1</title>",lambda:table_only,registry=registry)
        self.assertEqual(r["france_official_calendar"]["status"],"unavailable")
        self.assertFalse(r["france_official_calendar"]["admission_use"])
        self.assertEqual(registry["snapshots"],[])
        self.assertEqual(r["france_rank_only_research"]["verified_rows"],1)
        self.assertFalse(r["france_rank_only_research"]["stake_verified"])
        rank=verify(row,"away",NOW)
        self.assertIsNotNone(rank)
        self.assertEqual(rank["rank_min"],11)
        _,_,later=fixture()
        late_row=candidate(later)
        mod.enrich(later,NOW+timedelta(minutes=30),lambda:self.fail("duplicate fetch"),
                   registry=registry,previous=r)
        self.assertTrue(later["france_rank_only_research"]["cache_hit"])
        self.assertEqual(verify(late_row,"away",NOW+timedelta(minutes=30))["as_of"],NOW.isoformat())
        _,_,conflict=fixture()
        conflict_row=candidate(conflict)
        conflict_html=table_only.replace("<div>35</div>","<div>34</div>",1)
        mod.enrich(conflict,NOW,lambda:"<title>Ligue 1</title>",lambda:conflict_html,registry=registry)
        self.assertNotIn("france_opponent_rank_evidence",conflict_row)
        _,_,unchecked=fixture()
        unchecked_row=candidate(unchecked)
        mod.enrich(unchecked,NOW,lambda:"<title>Ligue 1</title>",lambda:table_only,registry={"snapshots":[]})
        self.assertNotIn("france_opponent_rank_evidence",unchecked_row)

    def test_exact_reconciliation_and_diagnostic_only(self):
        html,local,r=fixture()
        original=copy.deepcopy(r["rows"][0])
        mod.enrich(r,NOW,lambda:html)
        self.assertEqual(r["france_official_calendar"]["status"],"table_agrees")
        self.assertEqual(r["france_official_calendar"]["matching_clubs"],18)
        d=r["rows"][0].pop("france_calendar_diagnostic")
        self.assertFalse(d["admission_use"])
        self.assertFalse(d["kickoff_verified"])
        self.assertEqual(d["target_points"],23)
        self.assertEqual(r["rows"][0],original)
        self.assertGreater(len(d["nearby_cards"]),1)

    def test_wrong_season_missing_duplicate_and_finished_cards(self):
        html,local,_=fixture()
        for bad in (html.replace("club_2026_","club_2025_"),
                    html.replace("match_108","match_107"),
                    html.replace("Brest contre OM","Brest contre OGC Nice"),
                    html.replace("à 21H sur","2-1 sur")):
            with self.assertRaises(ValueError):
                mod.parse(bad,local)

    def test_point_disagreement_never_produces_diagnostic(self):
        html,_,r=fixture()
        mod.enrich(r,NOW,lambda:html.replace("<div>35</div>","<div>34</div>",1))
        self.assertEqual(r["france_official_calendar"]["status"],"table_disagrees")
        self.assertNotIn("france_calendar_diagnostic",r["rows"][0])

    def test_unavailable_stays_unavailable(self):
        _,_,r=fixture()
        mod.enrich(r,NOW,lambda:"<html>no cards</html>")
        self.assertEqual(r["france_official_calendar"]["status"],"unavailable")
        self.assertEqual(r["france_official_calendar"]["reason"],"incomplete_or_duplicate_table")
        self.assertEqual(r["france_official_calendar"]["failure_stage"],"parse")

    def test_no_fetch_for_unrelated_report(self):
        r=dict(status="fresh",rows=[])
        mod.enrich(r,NOW,lambda:self.fail("unexpected fetch"))
        self.assertNotIn("france_official_calendar",r)

    def test_http_status_only_never_raw_error(self):
        from urllib.error import HTTPError
        _,_,r=fixture()
        def fail():
            raise HTTPError(mod.SOURCE,403,"private remote detail",{},None)
        mod.enrich(r,NOW,fail)
        d=r["france_official_calendar"]
        self.assertEqual((d["failure_stage"],d["reason"],d["http_status"]),("fetch","http_error",403))
        self.assertNotIn("private remote detail",str(d))

    def test_rendered_fallback_only_for_expected_page_with_missing_dom(self):
        html,_,r=fixture()
        mod.enrich(r,NOW,lambda:"<title>Calendrier Ligue 1</title>",lambda:html)
        d=r["france_official_calendar"]
        self.assertEqual(d["status"],"table_agrees")
        self.assertEqual(d["collection_mode"],"rendered_public_page")
        self.assertFalse(d["admission_use"])
        self.assertFalse(d["kickoff_verified"])

    def test_no_render_for_denial_or_disagreement(self):
        html,_,r=fixture()
        mod.enrich(r,NOW,lambda:"<title>Access denied - Ligue 1</title>",lambda:self.fail("rendered denied page"))
        self.assertEqual(r["france_official_calendar"]["status"],"unavailable")
        _,_,r=fixture()
        mod.enrich(r,NOW,lambda:html.replace("<div>35</div>","<div>34</div>",1),
                   lambda:self.fail("rendered disagreement"))
        self.assertEqual(r["france_official_calendar"]["status"],"table_disagrees")

    def test_render_failure_stays_diagnostic(self):
        _,_,r=fixture()
        def missing():
            raise ValueError("browser_render_unavailable")
        mod.enrich(r,NOW,lambda:"<title>Ligue 1</title>",missing)
        self.assertEqual(r["france_official_calendar"]["failure_stage"],"render")
        self.assertEqual(r["france_official_calendar"]["reason"],"browser_render_unavailable")

    def test_score_card_is_not_assumed_finished(self):
        html,local,r=fixture()
        html=html.replace("Brest contre OM, à 21H sur Ligue 1+ 3","Brest contre OM, 1 - 0")
        _,cards,_=mod.parse(html,local)
        self.assertEqual(cards[0]["displayed_score"],[1,0])
        self.assertNotIn("status",cards[0])
        mod.enrich(r,NOW,lambda:html)
        self.assertFalse(r["france_official_calendar"]["kickoff_verified"])


    def test_renderer_stage_diagnostics_do_not_admit_or_leak_details(self):
        import sys
        from types import ModuleType, SimpleNamespace
        from unittest.mock import patch, MagicMock

        class FakeTimeout(Exception):
            pass

        for fault, expected in (
                ("import","browser_driver_missing"),
                ("driver","browser_driver_unavailable"),
                ("launch","browser_launch_unavailable"),
                ("sandbox","browser_sandbox_unavailable"),
                ("executable","browser_executable_missing"),
                ("launch_timeout","browser_launch_timeout"),
                ("navigation","browser_navigation_timeout"),
                ("visible_content","browser_visible_content_timeout"),
                ("extract","browser_extract_unavailable")):
            with self.subTest(fault=fault):
                _,_,report=fixture()
                registry={"snapshots":[]}
                module=ModuleType("playwright.sync_api")
                module.TimeoutError=FakeTimeout
                context=MagicMock()
                module.sync_playwright=MagicMock(return_value=context)
                driver=context.__enter__.return_value
                browser=driver.chromium.launch.return_value
                page=browser.new_page.return_value
                page.goto.return_value=SimpleNamespace(status=200)
                page.url=mod.SOURCE
                page.title.return_value="Ligue 1"
                secret="private upstream detail"
                if fault=="driver": context.__enter__.side_effect=RuntimeError(secret)
                if fault=="launch": driver.chromium.launch.side_effect=RuntimeError(secret)
                if fault=="sandbox": driver.chromium.launch.side_effect=RuntimeError("No usable sandbox! "+secret)
                if fault=="executable": driver.chromium.launch.side_effect=RuntimeError("Executable doesn\x27t exist "+secret)
                if fault=="launch_timeout": driver.chromium.launch.side_effect=FakeTimeout(secret)
                if fault=="navigation": page.goto.side_effect=FakeTimeout(secret)
                if fault=="visible_content": page.wait_for_function.side_effect=FakeTimeout(secret)
                if fault=="extract": page.locator.side_effect=RuntimeError(secret)
                with patch.dict(sys.modules,{"playwright":ModuleType("playwright"),
                                            "playwright.sync_api":None if fault=="import" else module}):
                    mod.enrich(report,NOW,lambda:"<title>Ligue 1</title>",mod.render_public_calendar,
                               registry=registry)
                d=report["france_official_calendar"]
                self.assertEqual(d["reason"],expected)
                self.assertEqual(d["failure_stage"],"render")
                self.assertFalse(d["admission_use"])
                self.assertEqual(registry["snapshots"],[])
                self.assertNotIn(secret,str(d))
                if fault=="visible_content":
                    self.assertIn("getBoundingClientRect",page.wait_for_function.call_args.args[0])
                    self.assertIn("=== 18",page.wait_for_function.call_args.args[0])
                    self.assertIn("=== 9",page.wait_for_function.call_args.args[0])

    def test_failed_calendar_attempt_reused_until_prematch_and_next_paris_day(self):
        def report_at(now, kickoff):
            _,_,r=fixture()
            r["current_standings"]["as_of"]=now.isoformat()
            r["rows"][0].update(match_id="m_demo",kickoff_datetime_utc=kickoff.isoformat(),structural_admission=True)
            return r
        calls=[]
        def fetch():
            calls.append("fetch")
            return "<title>Calendrier Ligue 1</title>"
        def render():
            calls.append("render")
            raise ValueError("browser_launch_unavailable")
        kickoff=NOW+timedelta(hours=6)
        first=report_at(NOW,kickoff)
        mod.enrich(first,NOW,fetch,render,registry={"snapshots":[]})
        self.assertEqual(calls,["fetch","render"])
        self.assertEqual(first["france_official_calendar"]["failure_attempt"]["prematch_match_ids"],[])
        prev=first
        for hours,count in ((1,2),(4,2),(5,4),(5.5,4)):
            now=NOW+timedelta(hours=hours)
            current=report_at(now,kickoff)
            registry={"snapshots":[]}
            mod.enrich(current,now,fetch,render,registry=registry,previous=prev)
            self.assertEqual(len(calls),count)
            d=current["france_official_calendar"]
            self.assertFalse(d["admission_use"])
            self.assertFalse(d["kickoff_verified"])
            self.assertEqual(registry["snapshots"],[])
            self.assertNotIn("france_opponent_rank_evidence",current["rows"][0])
            self.assertEqual(current["rows"][0]["missing"],["sporting_stake"])
            if hours in (1,4,5.5):
                self.assertEqual(d["reason"],"daily_failure_attempt_consumed")
                self.assertEqual(d["previous_failure_reason"],"browser_launch_unavailable")
            if hours in (5,5.5):
                self.assertEqual(d["failure_attempt"]["prematch_match_ids"],["m_demo"])
            prev=current
        # 23:00 UTC is midnight in Paris in December.
        now=NOW.replace(hour=23)
        current=report_at(now,now+timedelta(days=1))
        mod.enrich(current,now,fetch,render,previous=prev)
        self.assertEqual(len(calls),6)
        self.assertEqual(current["france_official_calendar"]["failure_attempt"]["day"],"2026-12-29")

    def test_failed_attempt_does_not_reuse_wrong_season_or_future_observation(self):
        _,_,r=fixture()
        mod.enrich(r,NOW,lambda:"<html>no cards</html>")
        for invalid in ("season","observed_at","policy"):
            prev=copy.deepcopy(r)
            prior=prev["france_official_calendar"]["failure_attempt"]
            prior[invalid]="2028/2029" if invalid=="season" else (
                (NOW+timedelta(hours=1)).isoformat() if invalid=="observed_at" else "other")
            _,_,current=fixture()
            calls=[]
            def collect():
                calls.append(True)
                return "<html>no cards</html>"
            mod.enrich(current,NOW,collect,previous=prev)
            self.assertEqual(calls,[True])
            self.assertEqual(current["france_official_calendar"]["reason"],"incomplete_or_duplicate_table")

    def test_exact_visible_presentation_copies_only(self):
        import re
        html,local,_=fixture()
        anchors=re.findall(r'<a .*?</a>',html)
        clubs,cards=anchors[:18],anchors[18:]
        normalized=mod.normalize_rendered_links(clubs+clubs[:1],cards+cards[:1])
        self.assertEqual(mod.parse(normalized,local),mod.parse(html,local))
        with self.assertRaisesRegex(ValueError,"browser_conflicting_visible_links"):
            mod.normalize_rendered_links(clubs+clubs[:1],cards+[cards[0].replace("21H","20H")])
        with self.assertRaisesRegex(ValueError,"browser_conflicting_visible_links"):
            mod.normalize_rendered_links(clubs+[clubs[0].replace("<div>35</div>","<div>34</div>")],cards)
        with self.assertRaises(ValueError):
            mod.normalize_rendered_links(clubs[:-1]+clubs[:1],cards)

    def test_failed_calendar_final_hour_only_for_eligible_fixture(self):
        _,local,r=fixture()
        row=r["rows"][0]
        row.update(match_id="m_demo",kickoff_datetime_utc=(NOW+timedelta(minutes=50)).isoformat(),
                   structural_admission=False)
        previous={"france_official_calendar":{"status":"unavailable","admission_use":False,
            "source":mod.SOURCE,"failure_stage":"render","failure_attempt":{
                "policy":mod.FAILURE_CACHE_POLICY,"day":"2026-12-28","season":local["season"],
                "observed_at":(NOW-timedelta(hours=1)).isoformat(),"prematch_match_ids":[]}}}
        self.assertTrue(mod.failure_attempt(previous,NOW,local["season"],[row])[1])
        row["structural_admission"]=True
        attempt,skip=mod.failure_attempt(previous,NOW,local["season"],[row,copy.deepcopy(row)])
        self.assertFalse(skip)
        self.assertEqual(attempt["prematch_match_ids"],["m_demo"])
        row["fixture_hold"]="conflict"
        self.assertTrue(mod.failure_attempt(previous,NOW,local["season"],[row])[1])

