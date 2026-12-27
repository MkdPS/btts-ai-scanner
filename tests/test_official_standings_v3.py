import unittest
from datetime import datetime, timezone
from experiments.academy.official_standings_v3 import parse_spfl,enrich,LEAGUE,SOURCE

NOW=datetime(2026,12,27,12,tzinfo=timezone.utc)
# The observed official SPFL sidebar, 26 December 2026 19:39 UK.
ROWS=[
 ("Rangers",19,25,48),("Celtic",19,28,44),("Heart of Midlothian",18,22,35),
 ("Dundee United",19,-3,29),("Falkirk",20,4,27),("Dundee",20,-12,23),
 ("Motherwell",20,-6,21),("St. Johnstone",19,-7,21),("Aberdeen",20,-9,21),
 ("St. Mirren",20,-17,21),("Hibernian",18,-8,18),("Kilmarnock",20,-17,18)]
def html(rows=ROWS,stamp="26/12/2026 at 19:39",path="/league/premiership/table"):
    data = "<table><tr><th>Pos</th><th>Team</th><th>Pld</th><th>Gd</th><th>Pts</th></tr>"
    for rank,(club,played,gd,points) in enumerate(rows,1):
        data += f"<tr><td>{rank}</td><td><strong>{club}</strong></td><td>{played}</td><td>{gd}</td><td>{points}</td></tr>"
    return data+f"</table><p>Updated at {stamp}</p><a href=' {path} '>View full table</a>"

class OfficialStandingsTests(unittest.TestCase):
    def setUp(self):
        self.cache={"leagues":{LEAGUE:{"league_id":LEAGUE,"season":"2026/2027","teams":{str(i):{"team_name":name if name!="Dundee" else "Dundee FC"} for i,(name,*_) in enumerate(ROWS)}}}}

    def test_complete_source_and_exact_alias(self):
        table=parse_spfl(html()+html(path="/league/championship/table"),self.cache,NOW)
        self.assertEqual(table["source"],SOURCE)
        self.assertEqual(table["standings"][1]["points"],44)
        self.assertEqual(table["standings"][5]["team_name"],"Dundee FC")
        self.assertEqual(table["as_of"],"2026-12-26T19:39:00+00:00")

    def test_invalid_or_stale_never_pass(self):
        for value in (html(ROWS[:-1]), html(stamp="25/12/2026 at 19:39"),html()+html(),html(path="/league/championship/table"),html(stamp="28/12/2026 at 19:39")):
            with self.assertRaises(ValueError):parse_spfl(value,self.cache,NOW)
        wrong=ROWS.copy();wrong[0]=("Unknown",19,25,48)
        with self.assertRaises(ValueError):parse_spfl(html(wrong),self.cache,NOW)

    def test_independent_comparison_never_confers_stake(self):
        row={"research_identity":{"league_id":LEAGUE,"season":"2026/2027","home_team_id":"3","away_team_id":"1"},"side":"away","current_points":{"target":{"points":41}},"missing":["stake"]}
        table=parse_spfl(html(),self.cache,NOW)
        local={"season":"2026/2027","standings":[dict(r) for r in table["standings"]]}
        report={"status":"fresh","rows":[row],"current_standings":{"leagues":{LEAGUE:local}}}
        local["standings"][1]["points"]=41
        enrich(report,self.cache,NOW,lambda:html())
        self.assertEqual(row["current_points"]["target"]["points"],41)
        self.assertEqual(row["current_points"]["official_crosscheck"]["target_points"],44)
        self.assertEqual(report["official_table_crosscheck"]["status"],"source_not_reconciled")
        local["standings"][1]["points"]=44
        row["current_points"]["target"]["points"]=44
        enrich(report,self.cache,NOW,lambda:html())
        self.assertEqual(row["current_points"]["target"]["points"],44)
        self.assertEqual(row["current_points"]["archive_target_points_delta"],0)
        self.assertEqual(row["archive_current_points"]["target"]["points"],44)
        self.assertEqual(row["missing"],["stake"])
        self.assertNotIn("official_context_snapshot",row)
        self.assertEqual(report["official_table_crosscheck"]["status"],"verified")
        enrich(report,self.cache,NOW,lambda:"")
        self.assertEqual(report["official_table_crosscheck"]["status"],"unavailable")

    def test_projected_live_points_do_not_replace_completed_table(self):
        table=parse_spfl(html(),self.cache,NOW)
        row={"research_identity":{"league_id":LEAGUE,"season":"2026/2027","home_team_id":"3","away_team_id":"1"},"side":"away","current_points":{"official":False,"target":{"points":44}}}
        report={"status":"fresh","rows":[row],"current_standings":{"leagues":{LEAGUE:table}}}
        live=ROWS.copy()
        live[2]=("Heart of Midlothian",19,22,36)
        live[10]=("Hibernian",19,-8,19)
        enrich(report,self.cache,NOW,lambda:html(live))
        self.assertEqual(report["official_table_crosscheck"]["status"],"source_not_reconciled")
        self.assertEqual(len(report["official_table_crosscheck"]["differences"]),2)
        self.assertFalse(row["current_points"]["official"])
        self.assertEqual(row["current_points"]["target"]["points"],44)
