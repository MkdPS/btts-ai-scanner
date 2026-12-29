"""Regression checks for the reviewed split-stage archive."""
import unittest
import json
from pathlib import Path
from experiments.academy import split_final_evidence, official_final_evidence

ROOT=Path(__file__).resolve().parents[1]
COUNTRIES={"DK":"denmark","GR":"greece","IL":"israel","RO":"romania"}

def history(country):
    for p in (ROOT/"experiments/academy").glob("*sporting_history.json"):
        d=json.loads(p.read_text())
        if d.get("country")==country:
            return [(p.name,d["review_date"],t) for t in d["seasons"] if t["division"]==1]
    raise AssertionError(country)

def test_all_split_tables_reconcile_to_regular_rosters():
    data=split_final_evidence.load(ROOT)
    for group in data["countries"]:
        country=group["country"]
        h=history(country)
        reviewed=group.get("review_date","2026-12-28")
        for t in group["seasons"]:
            for row in t["rows"]:
                evidence=split_final_evidence.for_club(data,country,1,{row["club"]},2026,reviewed,h)
                assert [v["rank"] for v in evidence if v["season"]==t["season_start"]]==[row["rank"]]
        assert split_final_evidence.for_club(data,country,1,{group["seasons"][0]["rows"][0]["club"]},2026,("2026-12-28" if country=="AT" else "2026-12-27"),h)==[]

def test_split_group_and_missing_rank_fail_closed():
    data=split_final_evidence.load(ROOT)
    h=history("DK")
    t=data["countries"][0]["seasons"][0]
    t["rows"][0]["rank"],t["rows"][6]["rank"]=t["rows"][6]["rank"],t["rows"][0]["rank"]
    records=split_final_evidence.for_club(data,"DK",1,{t["rows"][0]["club"]},2026,"2026-12-28",h)
    assert 2021 not in {r["season"] for r in records}
    t["rows"].pop()
    assert 2021 not in {r["season"] for r in split_final_evidence.for_club(data,"DK",1,{t["rows"][0]["club"]},2026,"2026-12-28",h)}

def test_previous_priority_evidence_unchanged():
    data=official_final_evidence.load(ROOT)
    for country,club in [("DK","FC Midtjylland"),("GR","PAOK Thessaloniki"),("IL","Maccabi Haifa"),("RO","FCSB")]:
        rows=official_final_evidence.secondary_for_club(data,country,1,{club},2026,"2026-12-28",history(country))
        assert len(rows)==5 and all(r["reviewed_date"]=="2026-12-27" for r in rows)


class SplitFinalEvidenceTests(unittest.TestCase):
    def test_complete_reconciled_tables(self):
        test_all_split_tables_reconcile_to_regular_rosters()

    def test_malformed_split_fails_closed(self):
        test_split_group_and_missing_rank_fail_closed()

    def test_prior_certifications_unchanged(self):
        test_previous_priority_evidence_unchanged()
