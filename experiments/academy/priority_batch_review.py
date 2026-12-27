"""One reproducible review of the 29 historical roster dossiers.

This report is evidence and proposed/previously approved categories, not a
production selection or inferred classification of the remaining clubs.
"""
import json
from collections import Counter
from .structural_dossiers_v3 import load, dossier, names, ROOT
from .individual_certification import bound

def build(root=ROOT, cutoff="2026-12-27"):
    ds=load(root)
    cache=json.loads((root/"data/history.json").read_text())
    output=[]
    for country in ("CH","PT","BE"):
        roster=[t for _,stamp,t in ds[0][country,1] if t["season_start"]==2025 and stamp<=cutoff]
        if len(roster)!=1:
            continue
        for row in roster[0]["rows"]:
            d=dossier(country,1,row["club"],"2026/2027",cutoff,ds)
            if not d["final_rank_market_review_ready"]:
                continue
            cert=d.get("individual_certification")
            decision=d.get("recorded_decision")
            q=d["european_qualification_coverage"]
            final=d["official_final_recurrence"] or d["secondary_final_recurrence"]
            ranks=d["official_final_observations"] or d["secondary_final_observations"]
            p=cache.get("leagues",{}).get(cert["provider_league_id"],{}) if cert else {}
            team=p.get("teams",{}).get(cert["provider_team_id"],{}) if cert else {}
            cached_name=team.get("team_name")
            current_binding=bool(cert and p.get("season")=="2026/2027" and
                isinstance(cached_name,str) and cached_name in names(country,1,d["club"]) and
                bound(d,cert["provider_league_id"],cert["provider_team_id"]) and
                sum(t.get("team_name") in names(country,1,d["club"]) for t in p.get("teams",{}).values())==1)
            state=("certified" if current_binding else "identity_review" if cert else
                   "approved_pending" if d["user_approved_level"] else
                   "candidate_awaiting_category_approval" if decision and decision["status"].startswith("candidate") else
                   "unclassified_review")
            output.append(dict(country=country,club=d["club"],state=state,
                certified_level=d["certified_level"] if current_binding else None,
                recorded_category=decision["top"] if decision else None,
                recorded_category_status=decision["status"] if decision else None,
                rank_source="official" if d["official_final_recurrence"] else "secondary",
                five_final_ranks=[r["rank"] for r in ranks if r["season"] in d["expected_seasons"]],
                top_four=final["top_four"],top_two=final["top_two"],titles=final["titles"],
                five_market_ranks=[[r["rank_min"],r["rank_max"]] for r in d["season_market_comparisons"]
                                   if r["effective_date"] is None and r["historical_roster_matches_archive"]],
                qualification_years=len(q),listed_qualified_years=[r["season_start"] for r in q if r["listed_qualified"]],
                uefa_campaign_years=sorted({r["season_start"] for r in d["sporting_context_observations"]
                    if r["competition"] in ("UCL","UEL","UECL") and r["status"]!="not_main_stage"}),
                division_transition_coverage=d["division_transition_coverage_years"],
                production_activation=False))
    # Close the ordinary structural screen without assigning unapproved categories.
    # A failed recurrence is not a permanent exclusion or proof of outsider status.
    for row in output:
        if row["state"] != "unclassified_review":
            row["ordinary_screen"] = "category_reviewed"
        elif row["top_four"] >= 4:
            row["ordinary_screen"] = "category_review_needed"
        elif (row["country"],row["club"]) == ("BE","KRC Genk"):
            row["ordinary_screen"] = "historical_exception_review_only"
        else:
            row["ordinary_screen"] = "not_retained_by_five_year_recurrence"
    return dict(schema="academy-priority-batch-review-v1",cutoff=cutoff,
                cohort="2025/26 D1 archived rosters with five comparable market and final ranks",
                counts=dict(Counter(r["state"] for r in output)),
                ordinary_screen_counts=dict(Counter(r["ordinary_screen"] for r in output)),total=len(output),clubs=output,
                qualification_source="secondary list of entrants (not campaign proof)",production_activation=False)


if __name__=="__main__":
    print(json.dumps(build(),ensure_ascii=False,indent=2))
