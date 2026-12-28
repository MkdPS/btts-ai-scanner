"""Read-only inventory of documentary and technical scope across the 41 requested leagues.

The league inventory is not an eligibility engine. The validators check
existing documentary inputs, not authenticity or a club's TOP level.
The exact ID mapping comes from the current provider configuration and
is never inferred from matching league names.
"""
from collections import Counter
from pathlib import Path
import json

from app.team_goal_evidence import DIVISIONS
from .d2_scope import DOCUMENTARY_D2, DOCUMENTARY, SEASON, REVIEWED
from .d1_scope import DOCUMENTARY_D1, DOCUMENTARY as D1_DOCUMENTARY
ALL_DOCUMENTARY = DOCUMENTARY | D1_DOCUMENTARY
from .priority_d1 import dossier_summary
from .research_priorities import research_status, unmapped_roster_review, DECISION_DATE
from . import (country_sporting_documentary as country,
               calendar_d1_documentary as calendar,
               regional_d1_documentary as regional,
               germany_documentary as germany)

EXCLUDED = {("TR", 2)}  # user scope decision, retain source registry
COUNTRIES = {"EN": "England", "FR": "France", "ES": "Spain", "DE": "Germany",
             "IT": "Italy", "PT": "Portugal", "BE": "Belgium", "NL": "Netherlands",
             "AT": "Austria", "CH": "Switzerland", "SC": "Scotland", "DK": "Denmark",
             "TR": "Turkey", "GR": "Greece", "CN": "China", "JP": "Japan",
             "BR": "Brazil", "AR": "Argentina", "CY": "Cyprus", "NO": "Norway",
             "SA": "Saudi Arabia", "RO": "Romania", "IL": "Israel", "WA": "Wales",
             "ZA": "South Africa", "MA": "Morocco", "AE": "UAE", "DZ": "Algeria"}


def registries():
    for validator in (country, calendar, regional):
        for code in validator.FILES:
            r = validator.load_registry(code)
            validator.summarize(r)
            yield code, r
    r = json.loads(germany.REGISTRY.read_text(encoding="utf-8"))
    germany.summarize(r)
    yield "DE", r


def provider_snapshot(leagues):
    """Fixed dated cache intake, not a live check or authority to activate."""
    p=Path(__file__).with_name("provider_catalogue_audit_2026-12-21.json")
    snapshot=json.loads(p.read_text(encoding="utf-8"))
    if (snapshot["schema"]!="academy-provider-catalogue-audit-v1"
        or snapshot["mode"]!="read_only_candidate_mapping"
        or snapshot["generated_at"]!="2026-12-21T02:57:44.890478+00:00"):
        raise ValueError("Invalid snapshot provenance")
    by_key={(e["country"],e["division"]):e for e in snapshot["entries"]}
    if len(snapshot["entries"])!=41 or set(by_key)!={(l["country"],l["division"]) for l in leagues}:
        raise ValueError("Invalid candidate scope")
    ids=set()
    counts=Counter()
    for league in leagues:
        row=by_key[league["country"],league["division"]]
        provider=row["provider"]
        if row["status"]=="catalogue_candidate":
            if (not provider or provider["id"] in ids
                or type(provider["matches"]) is not int or provider["matches"]<0
                or type(provider["events_complete"]) is not bool
                or (league["provider_id"] and league["provider_id"]!=provider["id"])):
                raise ValueError("Invalid or conflicting provider ID")
            ids.add(provider["id"])
            counts["catalogue_candidates"]+=1
            counts["candidates_with_matches"]+=provider["matches"]>0
            counts["candidates_flagged_complete_events"]+=provider["events_complete"]
        else:
            if provider is not None or league["provider_id"] is not None or row["status"]!="not_identified_in_cache":
                raise ValueError("Unsupported provider scope")
            counts[row["status"]]+=1
        league["dated_provider_intake"]=row
    return dict(generated_at=snapshot["generated_at"],source_url=snapshot["source_url"],
                counts=dict(counts),status="candidate_only")


def build():
    leagues, countries = [], []
    priority_dossiers=dossier_summary()
    for code, r in registries():
        seasons = r["seasons"]
        finance = r.get("finance", [])
        ambitions = r.get("ambition", [])
        observations = sum(len(f["seasons"]) for f in finance)
        countries.append(dict(country=code, name=COUNTRIES[code],
                              finance_observations=observations,
                              financial_projection_observations=len(r.get("financial_projections", [])),
                              clubs_with_financial_observations=len({f["club"] for f in finance}),
                              ambition_notes=len(ambitions),
                              evidence_complete_for_strict_top=False))
        for division in sorted({s["division"] for s in seasons}):
            if (code, division) in EXCLUDED:
                continue
            tables = [s for s in seasons if s["division"] == division]
            official = sum(s["source_type"] == "official_final_table" for s in tables)
            official_rank = sum(s["source_type"] == "secondary_final_table" and
                               bool(s.get("official_rank_source")) for s in tables)
            # Provider mapping is an independently maintained exact catalogue.
            # Scope alone does not establish access, current history or fixture evidence.
            ids = [lid for lid, value in (DIVISIONS | DOCUMENTARY_D1 | DOCUMENTARY_D2).items()
                   if value == f"{code.lower()}.{division}"]
            if len(ids) > 1:
                raise ValueError(f"Ambiguous explicit mapping: {code}.{division}")
            if division == 2:
                technical = ("mapped_d2_documentary_review_only" if ids and ids[0] in DOCUMENTARY_D2
                             else "mapped_d2_review_queue" if ids else "d2_not_mapped")
            else:
                technical = ("mapped_d1_documentary_review_only" if ids and ids[0] in DOCUMENTARY_D1
                             else "mapped_d1_review_queue" if ids else "requires_official_d1_verification")
            post_split=[t for t in r.get("post_split_tables", []) if t["division"]==division]
            leagues.append(dict(country=code, division=division,
                                official_post_split_tables=len(post_split),
                                post_split_rows=sum(len(t["rows"]) for t in post_split),
                                seasons=len({s["season_start"] for s in tables}),
                                table_count=len(tables),
                                club_seasons=sum(len(s["rows"]) for s in tables),
                                official_full_tables=official,
                                official_club_season_facts_corroborated=sum(e["division"]==division for e in r.get("official_club_season_facts", [])),
                                published_media_kit_rows_corroborated=sum(e["division"]==division for e in r.get("published_media_kit_rows", [])),
                                secondary_rank_points_corroborated=official_rank,
                                secondary_without_full_official_rank_points=len(tables)-official-official_rank,
                                provider_id=ids[0] if ids else None,
                                technical_scope=technical,
                                research_status=research_status(code, division),
                                current_roster_review=(dict(season=SEASON, reviewed=REVIEWED, teams=len(ALL_DOCUMENTARY[ids[0]]["roster"]),
                                     source=ALL_DOCUMENTARY[ids[0]]["roster_source"],
                                     rules_sources=ALL_DOCUMENTARY[ids[0]]["rules_sources"],
                                     rules_note=ALL_DOCUMENTARY[ids[0]]["rules_note"],
                                     reserve_teams=len(ALL_DOCUMENTARY[ids[0]].get("reserve_ids", [])),
                                     aggregate_validation_status=(ALL_DOCUMENTARY[ids[0]].get("aggregate_validation_status", "aggregate_matched" if ALL_DOCUMENTARY[ids[0]].get("aggregate_goals_checked") else "not_checked")),
                                     aggregate_discrepancies=ALL_DOCUMENTARY[ids[0]].get("aggregate_discrepancies", []),
                                     aggregate_source=ALL_DOCUMENTARY[ids[0]].get("aggregate_source"),
                                     aggregate_crosscheck_source=ALL_DOCUMENTARY[ids[0]].get("aggregate_crosscheck_source"),
                                     aggregate_review_note=ALL_DOCUMENTARY[ids[0]].get("aggregate_review_note"),
                                     event_review=ALL_DOCUMENTARY[ids[0]].get("event_review"))
                                     if ids and ids[0] in ALL_DOCUMENTARY else unmapped_roster_review(code, division)),
                                documentary_strict_classifications=0,
                                strict_integration_status="not_certified_in_register",
                                strict_method_validation={"ldem":"not_certified_in_register","team_goal":"not_certified_in_register"},
                                production_activated_by_documentary_register=False))
    for l in leagues:
        dossier=priority_dossiers.get(l["provider_id"])
        if dossier is not None:
            l["priority_structural_dossier"]={k:v for k,v in dossier.items() if k!="clubs"}
    if len(countries) != len(COUNTRIES) or {c["country"] for c in countries} != set(COUNTRIES):
        raise ValueError("Incomplete country inventory")
    if len(leagues) != 41 or len({(l["country"], l["division"]) for l in leagues}) != 41:
        raise ValueError("Incomplete league inventory")
    leagues.sort(key=lambda l: (l["country"], l["division"]))
    countries.sort(key=lambda c: c["country"])
    intake=provider_snapshot(leagues)
    return dict(schema="academy-league-coverage-audit-v1",
                countries=countries, leagues=leagues, provider_intake=intake,
                research_worklist={"decision_date":DECISION_DATE,
                    "counts":dict(Counter(l["research_status"] for l in leagues)),
                    "note":"41 retained historical inventory rows: priority research only Switzerland D1 and Belgium D1; eight excluded D2 rows (Turkey D2 outside the inventory); other rows queued but paused in this priority research worklist. Portugal D2 excluded after the previously reported unsuccessful coverage check; archived evidence retained. No production scope change."},
                excluded_from_scope=[{"country":"TR","division":2,"reason":"user scope; historical rows retained"}],
                totals=dict(countries=len(countries), leagues=len(leagues),
                            research_mapped_leagues=sum(l["technical_scope"].startswith("mapped") for l in leagues),
                            strict_integrated_leagues=sum(l["strict_integration_status"]=="certified_both_methods" for l in leagues),
                            **{k:sum(l[k] for l in leagues) for k in
                               ("table_count","club_seasons","official_full_tables","official_club_season_facts_corroborated","published_media_kit_rows_corroborated","official_post_split_tables","post_split_rows",
                                "secondary_rank_points_corroborated",
                                "secondary_without_full_official_rank_points")},
                            divisions={str(k):v for k,v in sorted(Counter(l["division"] for l in leagues).items())},
                            technical_scope=dict(Counter(l["technical_scope"] for l in leagues)),
                            finance_observations=sum(c["finance_observations"] for c in countries),
                            financial_projection_observations=sum(c["financial_projection_observations"] for c in countries),
                            ambition_notes=sum(c["ambition_notes"] for c in countries)),
                limitations=[
                    "Existing validated registry provenance counts; no new external authenticity claim.",
                    "Official rank/points corroboration is not a full independently verified table.",
                    "League-hosted third-party media-kit club rows are separate corroborations, not full official tables.",
                    "Official full tables are complete for their documented stage; supplemental final split tables count separately and do not duplicate club-season totals.",
                    "Financial observations include company turnover and staff costs, not necessarily comparable first-team budgets.",
                    "Financial projections are separately counted, not realized financial observations or first-team budgets.",
                    "Historical table coverage is not provider match-event coverage or a completed TOP dossier.",
                    "Technical review-queue scope is not selection admission or production activation.",
                    "User decision 2026-12-21: only leagues certified strictly for both new methods count as integrated. This documentary register certifies none; separately audited method/league evidence is required. Last completed calendar-year season may be audited before next roster is official; no future fixtures approved from that alone.",
                    "Current prospective results are maintained separately, never inferred from these registers."])


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
