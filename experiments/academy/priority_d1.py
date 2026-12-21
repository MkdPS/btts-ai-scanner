"""Non-selecting structural dossiers for the two priority D1 leagues.

Sporting facts are explicitly evidenced, separate from financial/ambition
corroboration. A candidate is a worklist priority, never protocol.classify's
strict level. Do not copy candidate levels to fixture review registries.
"""
import json
from collections import Counter
from pathlib import Path
from .country_sporting_documentary import load_registry, source_ok, summarize
from .d1_scope import DOCUMENTARY, SEASON

PATH = Path(__file__).with_name("priority_d1_sporting_facts.json")
SCHEMA = "academy-priority-d1-sporting-facts-v1"
LEAGUES = {"l_2L6d1F":"BE", "l_4d6Bwl":"CH"}
CLUB_NAMES = {'l_2L6d1F': {'t_1mTmMO': 'Club Brugge',
              't_3F5Qx8': 'KV Kortrijk',
              't_0xsWjs': 'Standard Liège',
              't_4GqgXb': 'Cercle Brugge',
              't_11R95l': 'Sint-Truiden',
              't_2Ylrj9': 'Lommel SK',
              't_0wF6Y2': 'Westerlo',
              't_3pK6v1': 'Union Saint-Gilloise',
              't_3CeUfH': 'KAA Gent',
              't_3HWU9N': 'KV Mechelen',
              't_0n3xxl': 'Zulte Waregem',
              't_3o2Gex': 'KRC Genk',
              't_3UiOcj': 'Charleroi',
              't_3rAYPk': 'OH Leuven',
              't_2J5yFC': 'Anderlecht',
              't_1vesUg': 'RAAL La Louvière',
              't_0E5vxj': 'Royal Antwerp',
              't_0BmLrB': 'SK Beveren'},
 'l_4d6Bwl': {'t_2wHnOW': 'Servette FC',
              't_0nmcie': 'FC Basel',
              't_2tidjE': 'FC Lausanne-Sport',
              't_4O5rx2': 'Grasshopper Club Zürich',
              't_3EZS3O': 'FC Luzern',
              't_3yN3O4': 'FC Thun',
              't_4BMKXx': 'BSC Young Boys Bern',
              't_1zYSCB': 'FC Sion',
              't_0mQK0a': 'FC Sankt Gallen',
              't_46kWss': 'FC Zürich',
              't_1akMDV': 'FC Lugano',
              't_0EP7Df': 'FC Vaduz'}}
FACTS = {"title_challenge","UCL_ticket","UEL_ticket","UECL_ticket",
         "European_entry_confirmed","maintenance_attested","lower_division","non_title_ucl_group"}
HOSTS = {"BE":{"www.proleague.be"},
         "CH":{"report.sfl.ch","sfl.ch","www.uefa.com","fr.uefa.com","www.gcz.ch"}}

def load():
    return json.loads(PATH.read_text(encoding="utf-8"))

def require(ok, msg):
    if not ok: raise ValueError(msg)

def documentary_checklist(reg, name):
    """Report separate evidence dimensions, never award a structural level.

    A single new accounting result can cover a new year without extending
    any comparable series. A fiscal-year observation is not a sporting-season
    observation. A general or relayed ambition is not a dated season goal.
    """
    window=set(range(2021,2026))
    finance=[f for f in reg["finance"] if f["club"]==name]
    series=[]
    for f in finance:
        fiscal=f.get("period_basis") in ("calendar_year","reported_fiscal_year")
        key="fiscal_year" if fiscal else "season_start"
        years={v[key] for v in f["seasons"]}
        series.append({"metric":f["metric"],"currency":f.get("currency","EUR"),
                       "period_basis":f.get("period_basis","sporting_season"),
                       "documented_years":sorted(years),
                       "missing_years":sorted(window-years),
                       "five_periods_documented":window<=years,
                       "scope":f["scope"]})
    ambitions=[a for a in reg["ambition"] if a.get("club")==name]
    goals={}
    for a in ambitions:
        if a.get("statement_scope")=="season_goal" and a.get("statement_type") in (
                "club_statement","direct_media_statement"):
            goals.setdefault(a["season_start"],set()).add(a["goal_code"])
    historical={y:sorted(codes) for y,codes in sorted(goals.items()) if y in window}
    budgets=[v for v in reg.get("financial_projections",[]) if v["club"]==name and v["kind"]=="budget"]
    return {"actual_finance_series":series,
            "dated_historical_season_goals":historical,
            "missing_explicit_season_goal_years":sorted(window-set(historical)),
            "current_season_goals":sorted(goals.get(2026,[])),
            "budget_projection_seasons":sorted({v["season_start"] for v in budgets}),
            "independently_reviewed_financial_comparability":False,
            "independently_reviewed_ambition_compatibility":False}

def dossier_summary(d=None):
    if d is None: d=load()
    require(d["schema"]==SCHEMA and d["mode"]=="documentary_only"
            and d["season_start"]==2026 and d["review_date"]=="2026-12-21",
            "unexpected research basis")
    require(len(d["leagues"])==2 and {l["league_id"] for l in d["leagues"]}==set(LEAGUES),
            "missing priority league")
    out={}
    for l in d["leagues"]:
        lid=l["league_id"]; country=LEAGUES[lid]; reg=load_registry(country)
        summarize(reg)
        require(l["country"]==country and len(l["clubs"])==len(DOCUMENTARY[lid]["roster"])
                and {c["team_id"] for c in l["clubs"]}==set(DOCUMENTARY[lid]["roster"]),
                "priority roster mismatch")
        clubs={}
        for c in l["clubs"]:
            require(set(c)=={"team_id","club","seasons"}, "no unreviewed TOP overrides")
            name=c["club"]; tid=c["team_id"]; seasons=c["seasons"]
            require(name==CLUB_NAMES[lid][tid], "historical identity crosswalk mismatch")
            require(len(seasons)==5 and {s["season_start"] for s in seasons}==set(range(2021,2026)),
                    "five exact seasons required")
            counts=Counter(); negative=0; rank_rows=0; official_rank_rows=0; fact_count=0
            for s in seasons:
                require(set(s)=={"season_start","rank_record","sporting_facts"}, "unexpected season field")
                y=s["season_start"]; rank=s["rank_record"]; fs=s["sporting_facts"]
                if rank is not None:
                    # Check exact archived row and its precedence; no inference from
                    # the regular phase if a final group table exists.
                    final=[(t,r) for t in reg.get("post_split_tables",[]) if t["season_start"]==y
                           for r in t["rows"] if r["club"]==name]
                    raw=[(t,r) for t in reg["seasons"] if t["season_start"]==y
                         for r in t["rows"] if r["club"]==name]
                    if final:
                        require(len(final)==1,"ambiguous final group membership")
                        t,r=final[0]; g=t["group"]
                        offset=0 if g=="championship" else 6 if g=="europe" or country=="CH" else 12
                        expected=dict(division=1,rank=r["rank"]+offset,stage="final_group",group=g,
                                      source_url=t["source_url"],source_type=t["source_type"])
                    else:
                        require(len(raw)==1,"missing rank source")
                        t,r=raw[0]
                        expected=dict(division=t["division"],rank=r["rank"],stage=t["stage"],
                                      source_url=t["source_url"],source_type=t["source_type"])
                    require(rank==expected,"rank/source mismatch")
                    rank_rows+=1
                    official_rank_rows+=rank["source_type"].startswith("official_")
                else:
                    require(not any(r["club"]==name for t in reg["seasons"] if t["season_start"]==y
                                    for r in t["rows"]), "omitted available rank")
                kinds=set()
                for f in fs:
                    require(set(f)=={"kind","source_url","note"} and f["kind"] in FACTS
                            and f["kind"] not in kinds and f["note"]
                            and source_ok(f["source_url"],HOSTS[country]), "invalid sporting fact")
                    kinds.add(f["kind"]); fact_count+=1
                    if f["kind"]=="non_title_ucl_group":
                        require(rank and rank.get("group") in ("europe","survival")
                                and rank["source_url"]==f["source_url"],"invalid split contradiction")
                    elif f["kind"]=="lower_division":
                        require(rank is None or rank["division"]>1,"lower-tier contradiction")
                    else:
                        require(rank and rank["division"]==1,"positive D1 evidence without D1 season")
                require(len(kinds & {"UCL_ticket","UEL_ticket","UECL_ticket","European_entry_confirmed"})<=1
                        and not (kinds & {"title_challenge","UCL_ticket"} and kinds & {"lower_division","non_title_ucl_group"}),
                        "conflicting sporting facts")
                counts["TOP1"]+= "title_challenge" in kinds
                counts["TOP2"]+=bool(kinds & {"title_challenge","UCL_ticket"})
                counts["TOP3"]+=bool(kinds & {"title_challenge","UCL_ticket","UEL_ticket","UECL_ticket","European_entry_confirmed"})
                counts["TOP4"]+= "maintenance_attested" in kinds
                negative+=bool(kinds & {"lower_division","non_title_ucl_group"})
            # The evidence hierarchy determines research priority only.
            candidate=next((k for k in ("TOP1","TOP2","TOP3","TOP4") if counts[k]>=4),None)
            finance=[f for f in reg["finance"] if f["club"]==name]
            season_finance={v["season_start"] for f in finance for v in f["seasons"] if "season_start" in v}
            fiscal_finance={v["fiscal_year"] for f in finance for v in f["seasons"] if "fiscal_year" in v}
            ambition=[a for a in reg["ambition"] if a.get("club")==name]
            clubs[tid]={"club":name,"sporting_candidate":candidate,"sporting_season_counts":dict(counts),
                "rank_rows":rank_rows,"official_rank_rows":official_rank_rows,"sporting_facts":fact_count,
                "incompatible_top12_seasons":negative,"finance_sporting_periods":len(season_finance),
                "finance_fiscal_periods":len(fiscal_finance),"ambition_notes":len(ambition),
                "strict_level":None,"strict_status":"pending_independent_finance_and_ambition_review",
                "documentary_checklist":documentary_checklist(reg,name)}
        out[lid]={"country":country,"clubs":clubs,"club_count":len(clubs),
                  "sporting_candidates":dict(Counter(c["sporting_candidate"] or "unresolved" for c in clubs.values())),
                  "documentary_non_top12":sum(c["incompatible_top12_seasons"]>=2 for c in clubs.values()),
                  "strict_classifications":0,
                  "methods":{"ldem":{"status":"not_certified","strict_context_reviews":0},
                             "team_goal":{"status":"not_certified","strict_context_reviews":0}},
                  "production_activated":False}
    return out

def fixture_dossier(identity,day,method):
    """Expose the independent method's structural prerequisites without
    changing its admission gate or treating the other method as certified."""
    lid=identity.get("league_id")
    if lid not in LEAGUES or identity.get("season")!=SEASON or method not in ("ldem","team_goal"):
        return None
    d=load()
    if not d["review_date"]<=day<"2027-07-01": return None
    summary=dossier_summary(d)[lid]; h=identity.get("home_team_id"); a=identity.get("away_team_id")
    if h==a or h not in summary["clubs"] or a not in summary["clubs"]:return None
    return {"method":method,"review_date":d["review_date"],"home":summary["clubs"][h],"away":summary["clubs"][a],
            "strict_integration_status":"not_certified","admission_authorized":False}
