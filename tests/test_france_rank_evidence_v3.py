import copy
import unittest
from datetime import timedelta
from test_france_calendar_v3 import fixture,NOW
from experiments.academy import france_calendar_v3 as calendar
from experiments.academy.france_rank_evidence_v3 import verify
from experiments.academy.qualitative_context_v3 import official_opponent_rank

class TestFrenchRank(unittest.TestCase):
    def row(self):
        html,local,r=fixture()
        row=r["rows"][0]
        rows=local["standings"]
        row.update(method="team_goal",division=1,match_id="m",structural_admission=True,
                   context_roster_ids=[t["team_id"] for t in rows],
                   current_points=dict(official=False,as_of=NOW.isoformat(),target=rows[4],opponent=rows[10]))
        calendar.enrich(r,NOW,lambda:html)
        return row

    def test_exact_fresh_rank_only(self):
        row=self.row()
        x=official_opponent_rank(row,"away",NOW,False)
        self.assertEqual((x["rank_min"],x["rank_max"],x["league_size"]),(11,11,18))
        self.assertIsNone(x["source_updated_at"])
        self.assertFalse(row["france_calendar_diagnostic"]["admission_use"])
        self.assertNotIn("official_context_snapshot",row)

    def test_tampering_and_staleness_fail_closed(self):
        r=self.row()
        e=r["france_opponent_rank_evidence"]
        self.assertIsNone(verify(r,"away",NOW+timedelta(days=1)))
        for key,value in (("source","https://example.org"),("scope","stake"),("match_id","other"),
                          ("observed_at",(NOW+timedelta(minutes=1)).isoformat())):
            x=copy.deepcopy(r);x["france_opponent_rank_evidence"][key]=value
            self.assertIsNone(verify(x,"away",NOW))
        for key in ("standings","archive_standings"):
            x=copy.deepcopy(r);x["france_opponent_rank_evidence"][key][0]["points"]-=1
            self.assertIsNone(verify(x,"away",NOW))
        x=copy.deepcopy(r); x["context_roster_ids"].pop()
        self.assertIsNone(verify(x,"away",NOW))
        x=copy.deepcopy(r); x["current_points"]["opponent"]["rank_min"]=9
        self.assertIsNone(verify(x,"away",NOW))
        x=copy.deepcopy(r); x["history_refresh_required"]=True
        self.assertIsNone(verify(x,"away",NOW))

    def test_tie_interval_remains_conservative(self):
        r=self.row()
        # Independently calculated tie interval is retained rather than
        # pretending the observed order proves an unambiguous half.
        tid=r["research_identity"]["away_team_id"]
        for x in r["france_opponent_rank_evidence"]["archive_standings"]:
            if x["team_id"]==tid:x["rank_min"]=10
        r["current_points"]["opponent"]["rank_min"]=10
        self.assertEqual(verify(r,"away",NOW)["rank_min"],10)
