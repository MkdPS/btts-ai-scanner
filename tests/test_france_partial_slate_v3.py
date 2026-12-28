import copy
import unittest
from datetime import datetime,timezone
import test_france_slate_v3 as test_full
from experiments.academy.france_slate_v3 import assemble, LEAGUE
from experiments.academy.france_partial_slate_v3 import assemble_partial,retained_checkpoint
from experiments.academy.context_v3 import official_context

class PartialSlateTests(unittest.TestCase):
    def setUp(self):
        full=test_full.FranceSlateTests();full.setUp()
        self.now=datetime(2027,1,3,10,tzinfo=timezone.utc)
        self.stamp=datetime(2027,1,3,3,tzinfo=timezone.utc)
        initial=datetime(2026,12,28,10,tzinfo=timezone.utc)
        snapshot,why=assemble(full.table,full.cards,full.local,initial,initial,full.scan,full.registry)
        self.assertEqual(why,"verified")
        self.checkpoint=dict(schema="lfp-full-slate-v1",observed_at=initial.isoformat(),snapshot=copy.deepcopy(snapshot))
        self.table=copy.deepcopy(full.table);self.cards=copy.deepcopy(full.cards)
        self.local=full.local;self.registry=full.registry
        self.scan=full.scan[5:];self.archive=[]
        byid={r["team_id"]:r for r in self.table}
        for i,c in enumerate(self.cards[:5]):
            c.pop("displayed_time");c["displayed_score"]=[1,0]
            self.archive.append(dict(id=f"m{i}",status="finished",source_catalogue="PitchAPI /leagues",
                date="2027-01-02",league_id=LEAGUE,season=self.local["season"],home_team_id=c["home_team_id"],
                away_team_id=c["away_team_id"],score_home=1,score_away=0))
            h,a=byid[c["home_team_id"]],byid[c["away_team_id"]]
            h["played"]+=1;a["played"]+=1;h["wins"]+=1;a["losses"]+=1;h["points"]+=3
        self.table.sort(key=lambda t:-t["points"])
        for i,t in enumerate(self.table,1):t["rank"]=i

    def run_assembly(self):
        return assemble_partial(self.table,self.cards,self.local,self.stamp,self.now,self.scan,self.registry,self.archive,self.checkpoint)

    def test_partial_round_next_day_verified(self):
        snap,why=self.run_assembly()
        self.assertEqual(why,"verified_partial_round")
        self.assertTrue(snap["completed_match_reconciled"])
        self.assertEqual(sum(f["status"]=="finished" for f in snap["fixtures"]),5)
        row=dict(self.scan[0],method="team_goal",side="away",division=1,context_roster_ids=[t["team_id"] for t in self.table])
        self.assertTrue(official_context(row,snap,self.now)["fixture"])

    def test_fail_closed_missing_archive_false_score_and_wrong_table(self):
        for corruption in ("checkpoint","score","archive","date","rank_delta","provider","day"):
            self.setUp()
            if corruption=="checkpoint":self.checkpoint=None
            if corruption=="score":self.cards[0]["displayed_score"]=[2,0]
            if corruption=="archive":self.archive[0]["status"]="not_started"
            if corruption=="date":self.archive[0]["date"]="2027-01-03"
            if corruption=="rank_delta":self.table[0]["points"]+=1
            if corruption=="provider":self.scan[0]["status"]="finished"
            if corruption=="day":self.cards[0]["displayed_day"]="dimanche 3 jan."
            self.assertIsNone(self.run_assembly()[0],corruption)

    def test_same_day_archive_cutoff_does_not_invent_final(self):
        self.stamp=datetime(2027,1,2,23,tzinfo=timezone.utc)
        self.now=datetime(2027,1,2,23,30,tzinfo=timezone.utc)
        self.assertEqual(self.run_assembly()[1],"completed_result_not_in_archive_cutoff")

    def test_checkpoint_retained_but_not_for_next_round(self):
        self.assertIsNotNone(retained_checkpoint({"france_full_slate_evidence":self.checkpoint},self.now))
        self.assertIsNone(retained_checkpoint({"france_full_slate_evidence":self.checkpoint},datetime(2027,1,10,tzinfo=timezone.utc)))
