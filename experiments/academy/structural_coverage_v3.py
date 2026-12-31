"""Inventory of the current provider club universe, not a certification engine.
A cached league roster is observed membership, not verified complete membership.
Report exact gaps and current-scope decisions without spending API quota.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone

from app.prospective_audit import timestamp
from .structural_dossiers_v3 import dossier, load, names, ROOT, DECISION_DATE, valid_date, expert_bound
from .individual_certification import bound
from .opponent_profiles import bound as opponent_bound
from .d1_scope import DOCUMENTARY, SEASON
from . import d2_promotion_rules, d2_hors_top, external_roster_inventory, uae_top_review, china_continental_review, italy_lower_tier_membership, england_lower_tier_membership, france_lower_tier_membership, spain_lower_tier_membership, germany_lower_tier_membership, china_historical_membership, romania_historical_membership, turkey_historical_membership, south_africa_historical_membership, saudi_lower_tier_membership, d1_remaining_lower_tier_membership, d1_archive_alias_review, documentary_history_audit, structural_review_triage

FINAL_TYPES = {"official_final_table","secondary_final_table"}

# The official league lists were rechecked on 2026-12-28 and match the
# previously documented exact provider-ID/name crosswalk. This is a dated
# roster review only, NOT fresh standings, fixture validation or certification.
PRIORITY_ROSTER_REVIEW = {
    ("BE", 1, "l_2L6d1F"): ("https://www.proleague.be/jpl-clubs", 18),
    ("CH", 1, "l_4d6Bwl"): ("https://play.sfl.ch/fr", 12),
}
PRIORITY_ROSTER_REVIEWED = "2026-12-28"


def priority_roster_comparison(country, division, provider, season, teams, cutoff):
    proof = PRIORITY_ROSTER_REVIEW.get((country, division, provider))
    if not proof or season != SEASON or not valid_date(cutoff) or cutoff < PRIORITY_ROSTER_REVIEWED:
        return None
    source, expected_count = proof
    roster = DOCUMENTARY[provider]["roster"]
    if len(roster) != expected_count or not isinstance(teams, dict):
        return None
    missing = sorted(set(roster) - set(teams))
    extra = sorted(set(teams) - set(roster))
    mismatched = sorted(tid for tid in set(roster) & set(teams)
                        if not isinstance(teams[tid], dict)
                        or teams[tid].get("team_name") != roster[tid][0])
    return dict(status="matched_dated_official_roster" if not (missing or extra or mismatched) else "roster_mismatch",
                source_url=source, reviewed_date=PRIORITY_ROSTER_REVIEWED, season=season,
                expected_teams=expected_count, matched_teams=expected_count-len(missing)-len(mismatched),
                missing_ids=missing, unexpected_ids=extra, mismatched_name_ids=mismatched,
                strict_certification=False)


def recurrence(d):
    # Only consistent, explicitly labelled stages across all five years.
    # This is rank recurrence, not a classification. Split regular stages
    # are not final overall ranks.
    stages = {}
    years = d["expected_seasons"]
    for row in d["sporting_observations"]:
        if row["source_type"] not in FINAL_TYPES or row["stage"] not in ("regular_season","regular_stage","final"):
            continue
        stages.setdefault(row["stage"],[]).append(row)
    result = []
    for stage,rows in sorted(stages.items()):
        counts = Counter(r["season"] for r in rows)
        if set(counts) != set(years) or any(v!=1 for v in counts.values()):
            continue
        result.append(dict(stage=stage,seasons=years,top_two=sum(r["rank"]<=2 for r in rows),
                           top_three=sum(r["rank"]<=3 for r in rows),
                           top_four=sum(r["rank"]<=4 for r in rows)))
    return result


def completed_season_evidence(d):
    """Reuse exact archived facts, with ambiguous observations left unknown."""
    for year in d["expected_seasons"]:
        finals = [r for r in d["official_final_observations"] + d["secondary_final_observations"]
                  if r["season"] == year]
        market = [r for r in d["season_market_comparisons"]
                  if r["season_start"] == year and r["effective_date"] is None
                  and r["historical_roster_matches_archive"] is True]
        path = [r for r in d["historical_division_path"] if r["season_start"] == year]
        final = finals[0] if len(finals) == 1 else None
        valuation = market[0] if len(market) == 1 else None
        membership = path[0] if len(path) == 1 else None
        yield year, final, valuation, membership


def priority_facts(d):
    """Documentary facts for a reviewer; not a category or admission rule."""
    seasons=[]
    for year,final,valuation,membership in completed_season_evidence(d):
        seasons.append(dict(season_start=year,
            division=membership["division"] if membership else (d["division"] if final and valuation else None),
            final_rank=final["rank"] if final else None,
            final_stage=final["stage"] if final else None,
            final_source_url=final["source_url"] if final else None,
            market_rank=[valuation["rank_min"],valuation["rank_max"]] if valuation else None,
            market_eur_m=valuation["eur_m"] if valuation else None,
            market_source_url=valuation["source_url"] if valuation else None))
    return dict(seasons=seasons,admission_use=False,
                european_entry_coverage=d.get("european_qualification_coverage",[]))


def d2_review_evidence(d, rules=None):
    """Expose the exact completed-season evidence for independent D2 review.

    A comparable D2 table is not a reviewed promotion equivalence. Missing
    seasons in another division are routed to cross-tier review, never imputed.
    This is documentary routing only; no strict classifier consumes it.
    """
    rules = rules or {}
    seasons = []
    for year,final,valuation,membership in completed_season_evidence(d):
        other = membership is not None and membership["division"] != 2
        if other:
            status = "cross_tier_equivalence_required"
        elif (final and valuation and (membership is None or membership["division"] == 2)):
            status = "rules_and_equivalence_required"
        else:
            status = "missing_or_ambiguous_evidence"
        historical_division = membership["division"] if membership else (2 if final and valuation else None)
        rule = rules.get((d["country"],year)) if historical_division == 2 else None
        seasons.append(dict(season_start=year, status=status,
            division=historical_division,
            promotion_rule=rule,
            nominal_promotion_zone=d2_promotion_rules.nominal_zone(rule,final["rank"] if final else None),
            division_evidence=membership,
            final_rank=final["rank"] if final else None,
            final_source_url=final["source_url"] if final else None,
            market_rank=[valuation["rank_min"], valuation["rank_max"]] if valuation else None,
            market_eur_m=valuation["eur_m"] if valuation else None,
            market_source_url=valuation["source_url"] if valuation else None))
    counts = Counter(r["status"] for r in seasons)
    if counts["rules_and_equivalence_required"] == len(seasons) == 5:
        status = "five_d2_seasons_ready_for_equivalence_review"
    elif counts["missing_or_ambiguous_evidence"]:
        status = "historical_evidence_incomplete"
    else:
        status = "cross_tier_review_required"
    return dict(status=status, seasons=seasons, strict_classification=False,
                historical_rules_documented_years=[r["season_start"] for r in seasons if r["promotion_rule"]],
                current_promotion_rule=rules.get((d["country"],max(d["expected_seasons"])+1)),
                rules_and_equivalence_review_required=True,
                current_profile_and_eligibility_review_required=True)


def build(scope, cache, now, datasets=None):
    if datasets is None:
        datasets=load()
    stamp=timestamp(cache.get("generated_at"))
    report=dict(schema="academy-v3-structural-coverage-v1",updated_at=now.isoformat(),
                cache_generated_at=cache.get("generated_at"),status="unavailable",leagues=[],
                certified_clubs=0,documented_opponents=0,resolved_profiles=0,
                priority_review_queue=[],certified_leagues=0,production_activation=False,expert_validated_clubs=0)
    if not stamp or stamp>now or stamp.date()!=now.date():
        report["external_roster_inventory"]=external_roster_inventory.summarize(ROOT,scope,[],now.date().isoformat())
        return report
    report["status"]="fresh_cache_observations"
    promotion_rules = d2_promotion_rules.load(ROOT,now.date().isoformat())
    observed_decisions=set()
    review_facts={}
    entries=scope["rows"]
    keys=Counter((r["country"],r["division"]) for r in entries)
    ids=Counter(r.get("provider_id") for r in entries if r.get("provider_id"))
    for entry in entries:
        country,division,provider=entry["country"],entry["division"],entry.get("provider_id")
        if entry["status"]=="excluded_by_user":
            continue
        league=dict(country=country,division=division,provider_id=provider,scope_status=entry["status"],
                    roster_verified=False,certified=False,activation=False,clubs=[],status="scope_hold")
        report["leagues"].append(league)
        if (entry["status"]!="provider_candidate_with_matches" or keys[country,division]!=1
            or ids[provider]!=1):
            continue
        lc=cache.get("leagues",{}).get(provider,{})
        season=lc.get("season")
        teams=lc.get("teams")
        if (lc.get("league_id")!=provider or not isinstance(season,str)
            or not isinstance(teams,dict) or not teams):
            league["status"]="no_current_cache_roster"
            continue
        if not (season[:4].isdigit() and (len(season)==4 or
                (len(season)==9 and season[4]=="/" and season[5:].isdigit() and int(season[5:])==int(season[:4])+1))):
            league["status"]="invalid_season"
            continue
        named=[x.get("team_name") for x in teams.values() if isinstance(x,dict)]
        freq=Counter(n for n in named if isinstance(n,str))
        names_by_id={tid:names(country,division,t.get("team_name")) for tid,t in teams.items()
                     if isinstance(t,dict) and isinstance(t.get("team_name"),str) and t["team_name"].strip()}
        league.update(status="observed_cache_roster",season=season,observed_teams=len(teams))
        comparison = priority_roster_comparison(country, division, provider, season, teams, now.date().isoformat())
        if comparison is not None:
            league["official_roster_comparison"] = comparison
        for tid,t in sorted(teams.items()):
            name=t.get("team_name") if isinstance(t,dict) else None
            if (not isinstance(name,str) or not name.strip() or freq[name]!=1
                or any(other!=tid and aliases & names_by_id.get(tid,set()) for other,aliases in names_by_id.items())):
                league["clubs"].append(dict(team_id=tid,club=name,status="identity_unresolved",certified=False, documentary_history_audit=documentary_history_audit.unresolved_identity()))
                continue
            d=dossier(country,division,name,season,now.date().isoformat(),datasets)
            certified=bound(d,provider,tid)
            opponent=not certified and opponent_bound(d,provider,tid,season)
            resolved=certified or opponent
            pending=[] if resolved else (
                ["provider_identity_binding"] if d.get("certified") or d.get("ordinary_opponent_profile")
                else d["pending"])
            rec=recurrence(d)
            official=d["official_final_recurrence"]
            secondary=d["secondary_final_recurrence"]
            decision=d.get("recorded_decision")
            expert=d.get("user_expert_validation") if expert_bound(d,provider,tid,season) else None
            if d["user_approved_level"] and decision:
                observed_decisions.add((country,division,decision["club"]))
            priority="approved_decision" if d["user_approved_level"] else (
                "sporting_screen" if any(r["top_four"]>=4 for r in ([official] if official else [secondary] if secondary else [] if country=="BE" else rec)) else "standard")
            if not resolved and (priority!="standard" or d["final_rank_market_review_ready"]):
                review_facts[(provider,tid)]=priority_facts(d)
            archived_current = china_historical_membership.archived_d1_membership(d, now.date().isoformat())
            reused_memberships, reviewed_lower = [], []
            for registry in (romania_historical_membership, turkey_historical_membership, south_africa_historical_membership, d1_archive_alias_review):
                reused, lower = registry.review(datasets[0], country, division, name,
                    d["expected_seasons"], now.date().isoformat(), d["historical_division_path"])
                reused_memberships.extend(reused)
                reviewed_lower.extend(lower)
            known_path = d["historical_division_path"] + archived_current + reused_memberships
            lower_tier = [row for registry in (italy_lower_tier_membership, england_lower_tier_membership, france_lower_tier_membership, spain_lower_tier_membership, germany_lower_tier_membership, china_historical_membership, saudi_lower_tier_membership, d1_remaining_lower_tier_membership, documentary_history_audit)
                          for row in registry.evidence(country, division, name, d["expected_seasons"],
                                                      now.date().isoformat(), known_path)]
            lower_tier += reviewed_lower
            documentary_years = sorted({row["season_start"] for row in known_path + lower_tier})
            lower_tier_market_gaps = sorted(set(d["missing_comparable_season_market_years"]) &
                                            {row["season_start"] for row in lower_tier + [r for r in reused_memberships if r["division"] > division]})
            foundation = (china_historical_membership.foundation_notes(country, division, name, d["expected_seasons"], now.date().isoformat())
                + south_africa_historical_membership.foundation_notes(country, division, name, d["expected_seasons"], now.date().isoformat())
                + documentary_history_audit.foundation_notes(country, division, name, d["expected_seasons"], now.date().isoformat()))
            history_audit = documentary_history_audit.disposition(d["expected_seasons"], documentary_years, foundation, now.date().isoformat())
            league["clubs"].append(dict(team_id=tid,club=name,status="certified" if certified else "documented_opponent" if opponent else "review_pending",priority=priority,
                approved_level=d["user_approved_level"],user_expert_validation=expert,rank_observation_years=d["seasons_with_single_rank_observation"],
                missing_rank_years=d["missing_or_ambiguous_rank_seasons"],consistent_stage_recurrence=rec,
                official_final_years=d["official_final_years"],
                official_final_recurrence=official,
                secondary_final_years=d["secondary_final_years"],
                secondary_final_recurrence=secondary,
                final_rank_market_review_ready=d["final_rank_market_review_ready"],
                ten_year_official_final_recurrence=d["ten_year_official_final_recurrence"],
                comparable_market_years=d["comparable_season_market_years"],
                comparable_dated_market_years=d["comparable_dated_market_years"],
                # Optional date coverage, not an admission blocker.
                missing_dated_market_years=sorted(set(d["expected_seasons"])-set(d["comparable_dated_market_years"])),
                missing_market_years=d["missing_comparable_season_market_years"],
                structural_market_requirement=d["structural_market_requirement"],
                structural_pending=pending, documented_opponent=opponent, profile_resolved=resolved,
                documented_opponent_basis=(d["ordinary_opponent_profile"].get("profile_basis","reviewed_register") if opponent else None),
                archived_market_count=len(d["market_observations"]),
                context_observations=d.get("sporting_context_observations",[]),
                european_qualification_coverage=d.get("european_qualification_coverage",[]),
                archived_afc_entry_evidence=uae_top_review.observed_entry_evidence(
                    datasets[6].get("uae_top_review",{}),country,division,provider,tid,name,season,now.date().isoformat()) if (country,division)==("AE",1) else (
                    china_continental_review.observed_entry_evidence(datasets[6].get("china_continental_review",{}),
                        country,division,provider,tid,name,season,now.date().isoformat()) if (country,division)==("CN",1) else None),
                historical_division_path=d["historical_division_path"],
                documentary_lower_tier_membership=lower_tier,
                documentary_archived_current_division_membership=archived_current,
                documentary_reused_division_membership=reused_memberships,
                documentary_foundation_notes=foundation,
                documentary_history_audit=history_audit,
                documentary_division_years_including_lower_tiers=documentary_years,
                documentary_market_gaps_in_lower_tiers=lower_tier_market_gaps,
                documented_other_division_years=d["documented_other_division_years"],
                missing_market_years_explained_by_other_division=d["missing_market_years_explained_by_other_division"],
                missing_market_years_unexplained=d["missing_market_years_unexplained"],
                division_transition_coverage_years=d["division_transition_coverage_years"],
                division_transition_observations=d["division_transition_observations"],
                d2_review_evidence=d2_review_evidence(d,promotion_rules) if division==2 else None,
                certification_basis=(d["individual_certification"].get("review_basis","reviewed_register") if certified else None),
                decision_authority=(d["individual_certification"].get("decision_authority","explicit_user_approval") if certified else None),
                certified_level=d["certified_level"] if certified else None,certified=certified))
        clubs=league["clubs"]
        league["coverage"]=dict(identities_resolved=sum(c["status"] in ("review_pending","certified","documented_opponent") for c in clubs),
            documented_opponents=sum(bool(c.get("documented_opponent")) for c in clubs),
            automatic_hors_top=sum(c.get("documented_opponent_basis") in ("user_approved_automatic_hors_top_2026-12-28",d2_hors_top.REF) for c in clubs),
            resolved_profiles=sum(bool(c.get("profile_resolved")) for c in clubs),
            delegated_top=sum(c.get("decision_authority")=="delegated_review_not_explicit_user_approval" for c in clubs),
            five_single_rank_years=sum(len(c.get("rank_observation_years",[]))==5 for c in clubs),
            five_consistent_stage_years=sum(bool(c.get("consistent_stage_recurrence")) for c in clubs),
            five_official_final_years=sum(len(c.get("official_final_years",[]))==5 for c in clubs),
            five_secondary_final_years=sum(len(c.get("secondary_final_years",[]))==5 for c in clubs),
            final_rank_market_review_ready=sum(bool(c.get("final_rank_market_review_ready")) for c in clubs),
            ten_official_final_years=sum(bool(c.get("ten_year_official_final_recurrence")) for c in clubs),
            sporting_screen=sum(c.get("priority")=="sporting_screen" for c in clubs),
            approved_decisions=sum(bool(c.get("approved_level")) for c in clubs),
            market_evidence=sum(bool(c.get("archived_market_count") or c.get("comparable_market_years")) for c in clubs),
            five_comparable_market_years=sum(len(c.get("comparable_market_years",[]))==5 for c in clubs),
            market_requirement_documented=sum(c.get("structural_market_requirement",{}).get("status")=="documented" for c in clubs),
            sporting_context=sum(bool(c.get("context_observations")) for c in clubs),
            five_european_qualification_years=sum(len(c.get("european_qualification_coverage",[]))==5 for c in clubs),
            division_transition_evidence=sum(bool(c.get("division_transition_observations")) for c in clubs),
            five_documented_division_years_including_lower_tiers=sum(len(c.get("documentary_division_years_including_lower_tiers",[]))==5 for c in clubs),
            clubs_with_documentary_lower_tier_membership=sum(bool(c.get("documentary_lower_tier_membership")) for c in clubs),
            lower_tier_membership_club_seasons=sum(len(c.get("documentary_lower_tier_membership",[])) for c in clubs),
            clubs_with_documentary_market_gaps_in_lower_tiers=sum(bool(c.get("documentary_market_gaps_in_lower_tiers")) for c in clubs),
            five_documented_division_years=sum(len(c.get("historical_division_path",[]))==5 for c in clubs),
            clubs_with_documented_other_division_years=sum(bool(c.get("documented_other_division_years")) for c in clubs),
            clubs_with_market_gaps_explained_by_other_division=sum(bool(c.get("missing_market_years_explained_by_other_division")) for c in clubs),
            dated_comparable_market_evidence=sum(bool(c.get("comparable_dated_market_years")) for c in clubs))
    report["external_roster_inventory"]=external_roster_inventory.summarize(ROOT,scope,report["leagues"],now.date().isoformat())
    all_clubs=[c for l in report["leagues"] for c in l["clubs"]]
    report["documentary_history_audit"]=documentary_history_audit.summarize(report["leagues"])
    report["certified_clubs"]=sum(bool(c.get("certified")) for c in all_clubs)
    report["documented_opponents"]=sum(bool(c.get("documented_opponent")) for c in all_clubs)
    report["resolved_profiles"]=sum(bool(c.get("profile_resolved")) for c in all_clubs)
    report["d2_documentary_review_statuses"]=dict(Counter(
        c["d2_review_evidence"]["status"] for l in report["leagues"] if l["division"]==2
        for c in l["clubs"] if c.get("d2_review_evidence") and not c.get("profile_resolved")))
    report["d2_promotion_rules_coverage"]={
        "league_season_records":len(promotion_rules),
        "clubs_with_all_five_historical_rules":sum(
            len(c["d2_review_evidence"]["historical_rules_documented_years"])==5
            for c in all_clubs if c.get("d2_review_evidence")),
        "clubs_with_current_rule":sum(
            bool(c["d2_review_evidence"]["current_promotion_rule"])
            for c in all_clubs if c.get("d2_review_evidence")),
        "strict_classification":False,
    }
    report["expert_validated_clubs"]=sum(bool(c.get("user_expert_validation")) for c in all_clubs)
    # Only genuinely unresolved candidates enter the priority work queue.
    # An ordinary profile is not a TOP certification or a match admission.
    queue=[]
    for league in report["leagues"]:
        for c in league["clubs"]:
            if c.get("profile_resolved") or c.get("status")!="review_pending":
                continue
            if (c.get("user_expert_validation") or {}).get("expert_classification") == "HORS_TOP":
                continue  # Not a TOP target; documentary opponent work remains pending.
            priority=c.get("priority")
            if priority=="approved_decision":
                tier=1
            elif c.get("final_rank_market_review_ready"):
                tier=2
            elif priority=="sporting_screen":
                tier=3
            else:
                continue
            queue.append(dict(country=league["country"],division=league["division"],
                league_id=league["provider_id"],team_id=c["team_id"],club=c["club"],
                tier=tier,approved_level=c.get("approved_level"),pending=c["structural_pending"],
                missing_market_years=c["missing_market_years"],
                archived_afc_entry_evidence=c.get("archived_afc_entry_evidence"),
                archived_review_facts=review_facts.get((league["provider_id"],c["team_id"])),
                available_final_years=sorted(set(c["official_final_years"])|set(c["secondary_final_years"]))))
            queue[-1]["review_triage"]=structural_review_triage.triage(queue[-1],c.get("d2_review_evidence"),now.date().isoformat())
    report["priority_review_queue"]=sorted(queue,key=lambda r:(r["tier"],r["country"],r["division"],r["club"]))
    report["summary"]=dict(scope_leagues=len(report["leagues"]),
        observed_leagues=sum(l["status"]=="observed_cache_roster" for l in report["leagues"]),
        observed_clubs=len(all_clubs),league_statuses=dict(Counter(l["status"] for l in report["leagues"])),
        coverage=dict(sum((Counter(l.get("coverage",{})) for l in report["leagues"]),Counter())))
    report["approved_decisions_not_in_observed_roster"]=[
        {k:r[k] for k in ("country","division","club","top")} for r in datasets[1]
        if r["status"]=="user_approved" and valid_date(r.get("decision_date",DECISION_DATE))
        and r.get("decision_date",DECISION_DATE)<=now.date().isoformat()
        and (r["country"],r["division"],r["club"]) not in observed_decisions]
    return report


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--scope",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--archive-commit",required=True)
    a=p.parse_args()
    from experiments.model_validation.shadow import valid_source_commit
    if not valid_source_commit(a.archive_commit):
        raise ValueError("Invalid archive revision")
    r=build(json.loads(a.scope.read_text()),json.loads(a.cache.read_text()),datetime.now(timezone.utc))
    r["archive_commit"]=a.archive_commit
    a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(r.get("summary",{})))


if __name__=="__main__":
    main()
