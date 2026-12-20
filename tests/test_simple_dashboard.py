"""Contract checks for the simplified home, independent of production models."""
import pathlib
import shutil
import subprocess
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
HTML=(ROOT/"app/simple_dashboard.html").read_text(encoding="utf-8")
MAIN=(ROOT/"app/main.py").read_text(encoding="utf-8")

class SimpleDashboardTests(unittest.TestCase):
    def test_two_primary_views_plus_independent_research_tab(self):
        self.assertIn('data-view="selections"',HTML)
        self.assertIn('data-view="history"',HTML)
        self.assertEqual(HTML.count('data-view="'),2)
        self.assertEqual(HTML.count('href="/research/team-goal-a"'),1)
        self.assertIn('href="/research#ldemView"', HTML)
        self.assertIn('location.hash==="#historique"',HTML)
        self.assertIn('with_name("simple_dashboard.html")',MAIN)
        self.assertIn('@app.get("/research"',MAIN)
        self.assertIn('href="/research"', HTML)
        self.assertIn("Laboratoire de recherche", HTML)
        self.assertIn('href="/"' ,(ROOT/"app/dashboard.html").read_text(encoding="utf-8"))
        self.assertIn('with_name("dashboard.html")',MAIN)
        self.assertNotIn(".innerHTML",HTML)
        self.assertNotIn("api/experimental/",HTML)
        self.assertIn('get("/api/scan/results")',HTML)
        self.assertIn('get("/api/scan/performance")',HTML)

    @unittest.skipUnless(shutil.which("node"), "Node unavailable")
    def test_pure_data_functions(self):
        script=HTML.split("<script>",1)[1].split("</script>",1)[0].split("let scan=null",1)[0]
        checks=r'''
const assert=require("node:assert/strict");
const fixture={match_id:"a",kickoff_datetime_utc:"2026-12-19T23:30:00Z",selected_at:"2026-12-18T12:00:00Z",scanners:{BTTS:{selected:true,score:75}, "First Half Goal":{selected:false,score:88},"Late Goal":{selected:true,score:82}}};
const selected=selectionRows({status:"ok",selections:[fixture]});
assert.equal(selected.length,1);
assert.equal(selected[0].scanner,"BTTS");
assert.equal(day(fixture),"2026-12-20");
assert.equal(time(fixture),"00:30");
assert.equal(time({date:"2026-12-19"}),"Horaire inconnu");
assert.equal(day({selected_at:"2026-12-18T12:00:00Z"}),"unknown");
assert.equal(status({status:"won"}),"won");
assert.equal(status({status:"lost"}),"lost");
assert.equal(status({status:"cancelled"}),"pending");
assert.equal(scoreText(null,"percent","BTTS"),"—");
const rates=methodStats([{scanner:"BTTS",status:"won"},{scanner:"BTTS",status:"lost"},{scanner:"BTTS",status:"pending"}]);
assert.equal(rates[0].rate,50);
assert.equal(rates[0].decided,2);
assert.equal(rates[0].pending,1);
assert.equal(rates[1].rate,null);
assert.equal(selectionRows({status:"not_run",selections:[fixture]}).length,0);
const sorted=sortRows([fixture,{match_id:"b",date:"2026-12-18"},{match_id:"c"}]);
assert.deepEqual(sorted.map(r=>r.match_id),["b","a","c"]);
assert.deepEqual(sortRows(sorted,true).map(r=>r.match_id),["a","b","c"]);
'''
        subprocess.run(["node","-e",script+checks],check=True)

