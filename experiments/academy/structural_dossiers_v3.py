"""Join existing structural evidence to fresh V3 candidates, not certifications.

All joins are within the exact approved competition and use exact names or a
small explicit alias crosswalk. No inferred level, valuation rank or season
membership. A user-approved level is a decision, not a match approval.
"""
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse
from .market_evidence_import import collect
from .structural_evidence import load_registry, negative_top_evidence, fixture_hold
from .protocol import LEVELS
from . import season_market_evidence, sporting_context_v3, official_final_evidence, division_transition_evidence, individual_certification, qualification_coverage, opponent_profiles

ROOT = Path(__file__).resolve().parents[2]
MARKET_CODES = {
    ("EN", 1): "GB1", ("FR", 1): "FR1", ("ES", 1): "ES1",
    ("DE", 1): "L1", ("IT", 1): "IT1", ("PT", 1): "Portugal",
    ("CH", 1): "Switzerland", ("BE", 1): "Belgium", ("AT", 1): "A1",
    ("NO", 1): "NO1", ("DK", 1): "DK1", ("IL", 1): "ISR1",
    ("GR", 1): "GR1", ("SC", 1): "SC1", ("TR", 1): "TR1", ("NL", 1): "NL1",
}
# Exact provider names, not heuristic/substring joins. These are supported by
# the prior documentary crosswalk and the national-level structural register.
ALIASES = {
    ("SA", 1, "Neom SC"): ("NEOM SC",),
    # Identity-only Asian crosswalk, reviewed 2026-12-29; not market or category evidence.
    ("SA", 1, "Al Ahli"): ("Al-Ahly",),
    ("SA", 1, "Al Kholood"): ("Al-Khlood",),
    ("SA", 1, "Al Diriyah"): ("Al-Draih",),
    ("SA", 1, "Al Fateh FC"): ("Al-Fat'h",),
    ("SA", 1, "Al Riyadh"): ("Al-Riyadh SC",),
    ("SA", 1, "Al-Faisaly"): ("Al-Faysali",),
    ("SA", 1, "Al-Fayha"): ("Faiha'a",),
    ("SA", 1, "Al Shabab"): ("Al-Shabab",),
    ("SA", 1, "Al Hilal"): ("Al-Hilal",),
    ("SA", 1, "Al Qadsiah"): ("Al-Qadisiya",),
    ("SA", 1, "Al Khaleej"): ("Al-Khaleej",),
    ("SA", 1, "Al-Ettifaq"): ("Al-Ittifaq",),
    ("SA", 1, "Al Nassr FC"): ("Al-Nasr",),
    ("SA", 1, "Al Hazem"): ("Al-Hazm",),
    ("SA", 1, "Al Ittihad"): ("Al-Ittihad",),
    ("SA", 1, "Al-Taawoun"): ("Al-Taawun",),
    ("AE", 1, "Al Nasr"): ("Al-Nasr (Dubai)",),
    ("AE", 1, "Al Jazira"): ("Al-Jazeera",),
    ("AE", 1, "Al Ain"): ("Al-Ain",),
    ("AE", 1, "Shabab Al Ahli"): ("Shabab Al-Ahli Dubai",),
    ("AE", 1, "Al Dhafra"): ("Dhafra",),
    ("AE", 1, "Kalba"): ("Al-Ittihad (Kalba)",),
    ("AE", 1, "Al Wahda"): ("Al-Wahda",),
    ("AE", 1, "Al Wasl"): ("Al-Wasl",),
    ("AE", 1, "Khorfakkan"): ("Khor Fakkan",),
    ("CN", 1, "Henan"): ("Henan FC",),
    ("CN", 1, "Zhejiang"): ("Zhejiang FC",),
    # Dated identity-only crosswalk, reviewed 2026-12-29 (see docs/club-alias-review-2026-12-29.json).
    ("AT", 1, "Sturm Graz"): ("SK Sturm Graz",),
    ("AT", 1, "Austria Wien"): ("FK Austria Wien",),
    ("AT", 1, "LASK"): ("LASK Linz",),
    ("AT", 1, "Salzburg"): ("RB Salzburg",),
    ("AT", 1, "Rapid Wien"): ("SK Rapid Wien",),
    ("AT", 1, "Ried"): ("SV Ried",),
    ("AT", 1, "Altach"): ("SC Rheindorf Altach",),
    ("AT", 1, "Austria Lustenau"): ("SC Austria Lustenau",),
    ("AT", 1, "Hartberg"): ("TSV Hartberg",),
    ("AT", 1, "WSG Tirol"): ("Wattener SG Tirol",),
    ("AT", 1, "Grazer AK"): ("GAK 1902",),
    ("GR", 1, "Atromitos"): ("Atromitos Athinon",),
    ("GR", 1, "NFC Volos"): ("Volos NFC",),
    ("RO", 1, "Botoșani"): ("FC Botoșani",),
    ("RO", 1, "Rapid Bucureşti"): ("Fotbal Club Rapid",),
    ("IL", 1, "Bnei Sakhnin"): ("Bnei-Sakhnin",),
    ("ZA", 1, "TS Galaxy"): ("TS Galaxy FC",),
    # Exact current provider names matched to historical league roster names.
    ("GR", 1, "OFI Crete"): ("OFI Heraklion",),
    ("GR", 1, "Panetolikos"): ("Panaitolikos Agriniou",),
    ("GR", 1, "AEK Athens"): ("AEK (Athinai)",),
    ("GR", 1, "Panathinaikos"): ("Panathinaïkos",),
    ("RO", 1, "CFR Cluj"): ("CFR 1907 Cluj",),
    ("RO", 1, "Universitatea Craiova"): ("CS Universitatea Craiova",),
    ("RO", 1, "UTA Arad"): ("AFC UTA Arad",),
    ("NL", 1, "NEC Nijmegen"): ("NEC",),
    ("NL", 1, "SC Heerenveen"): ("Heerenveen",),
    ("TR", 1, "Gaziantep FK"): ("Gaziantep Futbol Kulübü",),
    ("ZA", 1, "AmaZulu FC"): ("AmaZulu",),
    ("ZA", 1, "Mamelodi Sundowns FC"): ("Mamelodi Sundowns",),
    # Exact current provider names reconciled with archived country tables.
    ("IT", 1, "Inter"): ("Inter Milan",),
    ("IT", 1, "Milan"): ("AC Milan",),
    ("IT", 1, "Atalanta"): ("Atalanta BC",),
    # Official club and Serie B names; simultaneous provider IDs remain unresolved.
    # See docs/italy-d2-roster-crosscheck-2026-12-30.json.
    ("IT", 2, "Vicenza"): ("LR Vicenza", "L.R. Vicenza"),
    ("DK", 1, "FC København"): ("F.C. København",),
    ("DK", 1, "Silkeborg"): ("Silkeborg IF",),
    ("DK", 1, "Nordsjælland"): ("FC Nordsjælland",),
    ("GR", 1, "Olympiacos"): ("Olympiakos Piraeus",),
    ("IL", 1, "Maccabi Tel Aviv"): ("Maccabi Tel-Aviv",),
    ("IL", 1, "Hapoel Beer Sheva"): ("Hapoel Be'er-Sheva", "Hapoel Beer-Sheva",),
    ("IL", 1, "Maccabi Petah Tikva"): ("Maccabi Petah-Tikva",),
    # Reviewed club identities, not interchangeable with Maccabi/reserve teams.
    # Federation club directory and exact names in the existing RSSSF D1/D2 rosters.
    ("IL", 1, "Hapoel Petah Tikva"): ("Hapoel Petah-Tikva",),
    ("IL", 1, "Hapoel Tel Aviv"): ("Hapoel Tel-Aviv",),
    ("IL", 1, "Hapoel Ramat Gan"): ("Hapoel Ramat-Gan",),
    ("IL", 1, "Ironi Kiryat Shmona"): ("Ironi Kiriat-Shmona",),
    ("RO", 1, "Farul Constanţa"): ("Farul Constanța", "Farul Constanta",),
    ("RO", 1, "Sepsi"): ("Sepsi OSK Sfântu Gheorghe", "Sepsi OSK",),
    ("CH", 1, "Young Boys"): ("BSC Young Boys Bern", "BSC Young Boys", "Young Boys Bern"),
    ("CH", 1, "Basel"): ("FC Basel", "FC Basel 1893"),
    ("CH", 1, "St. Gallen"): ("FC Sankt Gallen", "FC St. Gallen"),
    ("CH", 1, "Lugano"): ("FC Lugano",),
    ("CH", 1, "Sion"): ("FC Sion",),
    ("CH", 1, "Lausanne"): ("FC Lausanne-Sport",),
    ("CH", 1, "Servette"): ("Servette FC",),
    ("CH", 1, "Luzern"): ("FC Luzern",),
    ("CH", 1, "Thun"): ("FC Thun",),
    ("CH", 1, "Grasshopper"): ("Grasshopper Club Zürich",),
    ("CH", 1, "Winterthur"): ("FC Winterthur",),
    ("BE", 1, "Anderlecht"): ("RSC Anderlecht",),
    ("BE", 1, "Club Brugge"): ("Club Brugge KV",),
    ("BE", 1, "Kortrijk"): ("KV Kortrijk",),
    ("BE", 1, "St.Truiden"): ("Sint-Truiden", "Sint-Truidense VV"),
    ("BE", 1, "Union St.Gilloise"): ("Union Saint-Gilloise",),
    ("BE", 1, "Gent"): ("KAA Gent",),
    ("BE", 1, "Genk"): ("KRC Genk",),
    ("BE", 1, "Sporting Charleroi"): ("Charleroi", "Royal Charleroi SC"),
    ("BE", 1, "Royal Antwerp"): ("Royal Antwerp FC",),
    ("BE", 1, "Westerlo"): ("KVC Westerlo",),
    # Official Pro League 2026/27 roster and promotion report; archive calls it Lommel SK.
    ("BE", 1, "Lommel"): ("Lommel SK",),
    ("BE", 1, "OH Leuven"): ("Oud-Heverlee Leuven",),
    ("PT", 1, "Porto"): ("FC Porto",),
    ("PT", 1, "Arouca"): ("FC Arouca",),
    ("PT", 1, "Benfica"): ("SL Benfica",),
    ("PT", 1, "Estoril"): ("Estoril Praia",),
    ("PT", 1, "Gil Vicente"): ("Gil Vicente FC",),
    ("PT", 1, "Moreirense"): ("Moreirense FC",),
    ("PT", 1, "Rio Ave"): ("Rio Ave FC",),
    ("PT", 1, "Nacional"): ("CD Nacional",),
    ("PT", 1, "Vitória de Guimarães"): ("Vitória SC",),
    ("PT", 1, "Braga"): ("SC Braga",),
    ("PT", 1, "Alverca"): ("FC Alverca",),
    ("PT", 1, "Famalicão"): ("FC Famalicão",),
    ("PT", 1, "Estrela da Amadora"): ("Estrela Amadora",),
    ("SC", 1, "St. Mirren"): ("Saint Mirren",),
    ("SC", 1, "St. Johnstone"): ("Saint Johnstone",),
    ("SC", 1, "Dundee FC"): ("Dundee",),
    ("IT", 1, "Juventus"): ("Juventus FC",),
    ("EN", 1, "Manchester United"): ("Manchester United FC",),
    ("ES", 1, "Real Madrid"): ("Real Madrid CF",),
    ("ES", 1, "Barcelona"): ("FC Barcelona",),
    ("DE", 1, "Bayern Munich"): ("FC Bayern München", "Bayern München"),
    ("FR", 1, "Paris Saint Germain"): ("Paris-SG", "Paris Saint-Germain"),
    # Reviewed exact short/full names in the archived FR/DE/ES D1/D2 tables.
    ('FR', 2, 'Annecy FC'): ('Annecy',),
    ('FR', 2, 'Boulogne'): ('Boulogne-sur-Mer',),
    ('FR', 2, 'Clermont Foot'): ('Clermont',),
    ('DE', 1, 'Augsburg'): ('FC Augsburg',),
    ('DE', 1, 'Elversberg'): ('SV Elversberg',),
    ('DE', 1, 'Freiburg'): ('SC Freiburg',),
    ('DE', 1, 'Hoffenheim'): ('TSG Hoffenheim',),
    ('DE', 1, 'Mainz 05'): ('1. FSV Mainz 05',),
    ('DE', 1, 'Paderborn'): ('SC Paderborn 07',),
    ('DE', 1, 'Schalke 04'): ('FC Schalke 04',),
    ('DE', 1, 'Union Berlin'): ('1. FC Union Berlin',),
    ('DE', 2, 'Bochum'): ('VfL Bochum',),
    ('DE', 2, 'Darmstadt'): ('SV Darmstadt 98',),
    ('DE', 2, 'FC Heidenheim'): ('1. FC Heidenheim',),
    ('DE', 2, 'Greuther Fürth'): ('SpVgg Greuther Fürth',),
    ('DE', 2, 'Kaiserslautern'): ('1. FC Kaiserslautern',),
    ('DE', 2, 'Magdeburg'): ('1. FC Magdeburg',),
    ('DE', 2, 'St. Pauli'): ('FC St. Pauli',),
    ('DE', 2, 'Wolfsburg'): ('VfL Wolfsburg',),
    ('ES', 1, 'Atlético Madrid'): ('Club Atlético de Madrid',),
    ('ES', 1, 'Celta Vigo'): ('RC Celta de Vigo',),
    ('ES', 1, 'Deportivo A Coruña'): ('RC Deportivo',),
    ('ES', 1, 'Elche'): ('Elche CF',),
    ('ES', 1, 'Espanyol'): ('RCD Espanyol de Barcelona',),
    ('ES', 1, 'Getafe'): ('Getafe CF',),
    ('ES', 1, 'Levante'): ('Levante UD',),
    ('ES', 1, 'Málaga'): ('Málaga CF',),
    ('ES', 1, 'Osasuna'): ('Club Atlético Osasuna',),
    ('ES', 1, 'Racing Santander'): ('Real Racing Club de Santander',),
    ('ES', 1, 'Rayo Vallecano'): ('Rayo Vallecano de Madrid',),
    ('ES', 1, 'Real Betis'): ('Real Betis Balompié',),
    ('ES', 1, 'Real Sociedad'): ('Real Sociedad de Fútbol',),
    ('ES', 1, 'Sevilla'): ('Sevilla FC',),
    ('ES', 1, 'Valencia'): ('Valencia CF',),
    ('ES', 1, 'Villarreal'): ('Villarreal CF',),
    ('ES', 2, 'Albacete'): ('Albacete Balompié',),
    ('ES', 2, 'Almería'): ('UD Almería',),
    ('ES', 2, 'Castellón'): ('CD Castellón',),
    ('ES', 2, 'Cádiz'): ('Cádiz CF',),
    ('ES', 2, 'Córdoba'): ('Córdoba CF',),
    ('ES', 2, 'Eibar'): ('SD Eibar',),
    ('ES', 2, 'Eldense'): ('CD Eldense',),
    ('ES', 2, 'Girona'): ('Girona FC',),
    ('ES', 2, 'Granada'): ('Granada CF',),
    ('ES', 2, 'Las Palmas'): ('UD Las Palmas',),
    ('ES', 2, 'Leganés'): ('CD Leganés',),
    ('ES', 2, 'Mallorca'): ('RCD Mallorca',),
    ('ES', 2, 'Real Sociedad B'): ('Real Sociedad de Fútbol B',),
    ('ES', 2, 'Real Valladolid'): ('Real Valladolid CF',),
    ('ES', 2, 'Sporting Gijón'): ('Real Sporting de Gijón',),
    ('ES', 2, 'Tenerife'): ('CD Tenerife',),
}
DECISION_DATE = "2026-12-22"


def names(country, division, name):
    groups = [{provider, *aliases} for (c, d, provider), aliases in ALIASES.items()
              if (c, d) == (country, division) and name in {provider, *aliases}]
    return groups[0] if len(groups) == 1 else {name}


def history_country(path, data):
    if (path.name == "germany_sporting_history.json"
        and data.get("schema") == "academy-germany-sporting-history-v1"
        and data.get("country") is None):
        return "DE"
    return data.get("country")


def valid_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def source_ok(url):
    try:
        p = urlparse(url)
        return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password
    except (ValueError, TypeError, AttributeError):
        return False


def load(root=ROOT):
    histories = defaultdict(list)
    for path in sorted((root / "experiments/academy").glob("*sporting_history.json")):
        d = json.loads(path.read_text())
        for s in d.get("seasons", []):
            histories[(history_country(path, d), s.get("division"))].append(
                (path.name, d.get("review_date"), s))
    # Documentary D2 membership tables, not league activation or selection data.
    for filename, countries in (("priority-d2-rosters-2026-12-27.json", ("IL","RO","ZA")),
                                ("uae-d2-membership-2026-12-29.json", ("AE",)),
                                ("saudi-d2-membership-2026-12-29.json", ("SA",))):
        d2path = root / "docs" / filename
        if d2path.exists():
            evidence = json.loads(d2path.read_text())
            if evidence.get("schema") != "academy-priority-d2-rosters-v1" or evidence.get("production_activation") is not False:
                raise ValueError("Invalid D2 membership archive")
            for t in evidence["tables"]:
                if t.get("country") not in countries or t.get("division") != 2:
                    raise ValueError("Invalid D2 scope")
                histories[(t["country"],2)].append((d2path.name,evidence["review_date"],t))
    register = json.loads((root / "docs/structural-consolidated-register-2026-12-22.json").read_text())
    return histories, register["clubs"], collect(root)["blocks"], season_market_evidence.load(root), sporting_context_v3.load(root), official_final_evidence.load(root), individual_certification.load(root), qualification_coverage.load(root), opponent_profiles.load(root)


def expert_classification(decision, season):
    """Explicit human approval, not independent sporting/market evidence."""
    if not decision or decision.get("validation_basis") != "user_expert" or decision.get("season") != season:
        return None
    top = decision.get("top")
    classification = decision.get("expert_classification")
    if (decision.get("status") == "user_approved_non_top" and top is None and classification == "HORS_TOP") or (
        decision.get("status") == "user_approved" and type(top) is int and 1 <= top <= 4 and classification == f"TOP{top}"):
        return {k: decision.get(k) for k in ("expert_classification", "decision_date", "decision_reference", "league_id", "team_id", "season")}
    return None


def expert_bound(d, league, team, season):
    e = d.get("user_expert_validation")
    return bool(e and (e["league_id"], e["team_id"], e["season"]) == (league, team, season))


def five_same_division_d2_years(d):
    """Strict D2 equivalence path: five actual seasons in this division.

    Relegation/promotion histories remain documented but cannot silently
    substitute D1 or D3 ranks/market values for a D2 comparison.
    """
    try:
        years = d["expected_seasons"]
        cutoff = int(d["season"].split("/")[0])
        if (d["division"] != 2 or d["season"] != f"{cutoff}/{cutoff+1}"
                or years != list(range(cutoff-5, cutoff))
                or d["final_rank_market_review_ready"] is not True
                or d["comparable_season_market_years"] != years
                or d["documented_other_division_years"]):
            return False
        path = d["historical_division_path"]
        if ([p["season_start"] for p in path] != years or any(
                p["division"] != 2 or p["club"] not in names(d["country"], 2, d["club"])
                or p["evidence"]["source_type"] not in ("official_final_table", "secondary_final_table")
                or not source_ok(p["evidence"]["source_url"]) for p in path)):
            return False
        finals = sorted((f for f in d["official_final_observations"] + d["secondary_final_observations"]
                         if f["season"] in years), key=lambda f: f["season"])
        market = sorted((m for m in d["season_market_comparisons"] if m["effective_date"] is None
                         and m["historical_roster_matches_archive"] is True), key=lambda m: m["season_start"])
        return ([f["season"] for f in finals] == years and [m["season_start"] for m in market] == years
                and all(f["stage"] == "overall_final" and type(f["rank"]) is int and f["rank"] > 0
                        and f["club"] in names(d["country"], 2, d["club"]) and source_ok(f["source_url"])
                        for f in finals)
                and all(type(m["rank_min"]) is int and type(m["rank_max"]) is int
                        and 0 < m["rank_min"] <= m["rank_max"] <= m["comparison_clubs"]
                        and f["rank"] <= m["comparison_clubs"] and source_ok(m["source_url"])
                        for f, m in zip(finals, market)))
    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def expert_documented_level(d, ident, side):
    """Use a specifically approved expert category only with five actual comparative seasons.
    Never mark the category as independently DATA-certified.
    """
    if not isinstance(d,dict) or not isinstance(ident,dict) or side not in ("home","away"):
        return None
    league,team,season=ident.get("league_id"),ident.get(side+"_team_id"),ident.get("season")
    e=d.get("user_expert_validation") or {}
    if (not expert_bound(d,league,team,season)
        or (d.get("league_id"),d.get("team_id"),d.get("season"))!=(league,team,season)
        or d.get("division") not in (1,2) or d.get("final_rank_market_review_ready") is not True
        or (d["division"]==2 and not five_same_division_d2_years(d))):
        return None
    years=d.get("expected_seasons")
    if (not isinstance(years,list) or len(years)!=5 or any(type(y) is not int for y in years)
        or years!=list(range(years[0],years[0]+5)) or season!=f"{years[-1]+1}/{years[-1]+2}"
        or d.get("comparable_season_market_years")!=years):
        return None
    finals=[r for r in d.get("official_final_observations",[])+d.get("secondary_final_observations",[])
            if r.get("season") in years]
    if sorted(r["season"] for r in finals)!=years:
        return None
    level=e.get("expert_classification")
    if level in LEVELS[:4] and d.get("user_approved_level")==level:
        return level
    if level=="HORS_TOP" and d.get("user_approved_level") is None:
        return level
    return None


def expert_d2_opponent_year(d, ident, side):
    """+0.5 TOP exception approved 27 December: four D1 years plus proven D2.
    Only an explicitly approved HORS_TOP opponent; never a TOP certificate.
    """
    try:
        league,team,season=ident["league_id"],ident[side+"_team_id"],ident["season"]
        e=d.get("user_expert_validation") or {}
        years=d["expected_seasons"]
        year=int(season.split("/")[0])
        if (d.get("division")!=1 or not expert_bound(d,league,team,season)
            or (d.get("league_id"),d.get("team_id"),d.get("season"))!=(league,team,season)
            or e.get("expert_classification")!="HORS_TOP" or d.get("user_approved_level") is not None
            or years!=list(range(year-5,year)) or season!=f"{year}/{year+1}"):
            return None
        path=d["historical_division_path"]
        if [r["season_start"] for r in path]!=years or any(
            r.get("division") not in (1,2) or r.get("club") not in names(d["country"],1,d["club"])
            or not source_ok(r.get("evidence",{}).get("source_url"))
            or r.get("evidence",{}).get("source_type") not in ("official_final_table","secondary_final_table")
            for r in path):
            return None
        excluded=[r["season_start"] for r in path if r["division"]==2]
        if len(excluded)!=1:return None
        y=excluded[0]; common=[v for v in years if v!=y]
        finals=d.get("official_final_observations",[])+d.get("secondary_final_observations",[])
        if (d.get("comparable_season_market_years")!=common
            or d.get("verified_d1_membership_years")!=common
            or d.get("documented_other_division_years")!=[y]
            or d.get("missing_market_years_unexplained")!=[]
            or sorted(r["season"] for r in finals)!=common
            or any(not source_ok(r.get("source_url")) for r in finals)):
            return None
        return y
    except (KeyError,TypeError,AttributeError,ValueError):
        return None


def expert_match_levels(row):
    """An explicit expert decision plus full comparative records is an alternate
    category source, not a bypass of match-specific disparity or eligibility.
    """
    try:
        ident=row["research_identity"]; side=row["side"]
        other="away" if side=="home" else "home"
        division=row.get("division")
        if division not in (1,2) or side not in ("home","away") or (
            row.get("method")=="ldem" and side!="away"):
            return None
        a,b=row["structural_dossiers"][side],row["structural_dossiers"][other]
        if (a.get("country"),a.get("division"),a.get("expected_seasons"))!=(
            b.get("country"),b.get("division"),b.get("expected_seasons")) or a.get("division")!=division:
            return None
        mixed = None
        if division==2:
            if row.get("method") not in ("team_goal","ldem"):
                return None
            if not all(five_same_division_d2_years(d) for d in (a,b)):
                from .d2_relegation_disparity import evidence
                mixed=evidence(row)
                if not mixed:return None
        def profile(d,role):
            league,team,season=ident["league_id"],ident[role+"_team_id"],ident["season"]
            if (d.get("league_id"),d.get("team_id"),d.get("season"))!=(league,team,season):
                return None,None
            if individual_certification.bound(d,league,team):
                return d.get("certified_level"),"data"
            if opponent_profiles.bound(d,league,team,season):
                return "HORS_TOP","data"
            level=expert_documented_level(d,ident,role)
            return level,"expert" if level else None
        tl,tb=profile(a,side); ol,ob=profile(b,other)
        if mixed:
            tl,tb=mixed["target_level"],"expert"
            # A user-approved ordinary opponent with all five positive
            # memberships below D2 has no five D2 market comparisons to
            # provide. Reuse the already validated mixed-division proof,
            # only inside this fixture and only with the explicit category.
            # No category is inferred from absent data or tier alone.
            e=b.get("user_expert_validation") or {}
            if (ol is None and b.get("certified") is not True
                    and b.get("user_approved_level") is None
                    and expert_bound(b,ident["league_id"],ident[other+"_team_id"],ident["season"])
                    and e.get("expert_classification")=="HORS_TOP"
                    and isinstance(e.get("decision_reference"),str) and e["decision_reference"]
                    and valid_date(e.get("decision_date"))
                    and e["decision_date"]<=row["d2_current_market"]["checked_on"]
                    and len(mixed["comparisons"])==5
                    and all(c["opponent_division"]>2 for c in mixed["comparisons"])):
                ol,ob="HORS_TOP","expert"
        d2_year=None
        if ol is None and row.get("method")=="team_goal":
            d2_year=expert_d2_opponent_year(b,ident,other)
            if d2_year is not None:ol,ob="HORS_TOP","expert"
        eligible=LEVELS[:2] if side=="away" else LEVELS[:3]
        if ("expert" not in (tb,ob) or tl not in eligible
            or not (ol=="HORS_TOP" or (ol in LEVELS[:4] and LEVELS.index(tl)<LEVELS.index(ol)))):
            return None
        result=dict(target_level=tl,opponent_level=ol,target_basis=tb,opponent_basis=ob)
        if d2_year is not None:result["opponent_d2_season"]=d2_year
        if mixed:result["d2_relegation_evidence"]=mixed
        return result
    except (TypeError,KeyError,AttributeError,ValueError):
        return None


def dossier(country, division, name, season, cutoff, datasets):
    history, decisions, market = datasets[:3]
    seasonal_tables = datasets[3] if len(datasets) > 3 else []
    try:
        year = int(season.split("/")[0])
    except (AttributeError, ValueError):
        raise ValueError("Invalid season")
    years = set(range(year - 5, year))
    exact = names(country, division, name)
    observations = []
    for archive, reviewed, table in history.get((country, division), []):
        if (table.get("season_start") not in years or not valid_date(reviewed)
            or reviewed > cutoff or not source_ok(table.get("source_url"))):
            continue
        rows = [r for r in table.get("rows", []) if r.get("club") in exact]
        if len(rows) == 1 and type(rows[0].get("rank")) is int and rows[0]["rank"] > 0:
            observations.append({"season": table["season_start"], "stage": table.get("stage", "unspecified"),
                "rank": rows[0]["rank"], "club": rows[0]["club"], "source_url": table["source_url"],
                "source_type": table.get("source_type"), "reviewed_date": reviewed, "archive": archive})
    # Conflicting or mixed stages are visible, never collapsed into a final rank.
    counts = Counter(r["season"] for r in observations)
    rank_years = {y for y,n in counts.items() if n == 1}
    matches = [r for r in decisions if (r.get("country"), r.get("division")) == (country, division)
               and r.get("season") in (None, season)
               and r.get("club") in exact and valid_date(r.get("decision_date",DECISION_DATE))
               and cutoff >= r.get("decision_date",DECISION_DATE)]
    decision = matches[0] if len(matches) == 1 else None
    approved = None
    if decision and decision.get("status") == "user_approved" and type(decision.get("top")) is int and 1 <= decision["top"] <= 4:
        approved = f"TOP{decision['top']}"
    market_rows = []
    for block in market:
        if block.get("league") != MARKET_CODES.get((country, division)) or (country, division) not in MARKET_CODES:
            continue
        rows = [r for r in block.get("observations", []) if r.get("club") in exact]
        if len(rows) != 1 or not block.get("source_domain_valid"):
            continue
        stamp = block.get("date")
        if valid_date(stamp) and stamp > cutoff:
            continue
        # An archived reference date is not a verified effective date or proof
        # of historical membership. Do not rank incomplete comparison tables.
        market_rows.append({"club": rows[0]["club"], "eur_m": rows[0]["eur_m"], "reference_date": stamp,
            "source_url": block["url"], "archive": block["archive"], "membership_verified": False,
            "relative_rank_verified": False, "source_verified": False})
    seasonal = season_market_evidence.for_club(seasonal_tables,country,division,exact,years,cutoff)
    comparable = {r["season_start"] for r in seasonal if r["historical_roster_matches_archive"] and r["effective_date"] is None}
    dated_comparable = {r["season_start"] for r in seasonal if r["historical_roster_matches_archive"] and r["effective_date"] is not None}
    # User decision 27 December: comparable seasonal squad totals suffice.
    # No exact valuation date is required. Keep dated evidence separately;
    # neither a partial dated roster nor an unverified legacy row fills a gap.
    market_missing = years - comparable
    market_status = "documented" if not market_missing else "incomplete"
    pending = ["stable_historical_identity_and_final_stages", "titles_qualifications_and_transitions"]
    if market_missing:
        pending.append("five_seasons_relative_transfermarkt")
    pending.append("independent_structural_certification")
    context = sporting_context_v3.for_club(datasets[4] if len(datasets)>4 else [],
        country, division, exact, years, cutoff)
    official = official_final_evidence.for_club(datasets[5] if len(datasets)>5 else {},
        country, division, exact, year, cutoff, history.get((country,division),[]))
    official_years = {r["season"] for r in official}
    secondary = official_final_evidence.secondary_for_club(datasets[5] if len(datasets)>5 else {},
        country, division, exact, year, cutoff, history.get((country,division),[]))
    secondary_years = {r["season"] for r in secondary}
    review_ready = years <= (official_years | secondary_years) and not market_missing
    transition_years, transitions = division_transition_evidence.for_club(history, country, division, exact, years, cutoff)
    division_path = division_transition_evidence.membership_path(history, country, exact, years, cutoff) if division in (1, 2) else []
    other_division_years = {r["season_start"] for r in division_path if r["division"] != division}
    result = {"club": name, "country": country, "division": division, "expected_seasons": sorted(years),
            "official_final_observations": official,
            "secondary_final_observations": secondary,
            "secondary_final_years": sorted(secondary_years & years),
            "secondary_final_recurrence": official_final_evidence.recurrence(secondary,years),
            "final_rank_market_review_ready": review_ready,
            "official_final_years": sorted(official_years & years),
            "missing_official_final_years": sorted(years-official_years),
            "official_final_recurrence": official_final_evidence.recurrence(official,years),
            "ten_year_official_final_recurrence": official_final_evidence.recurrence(official,range(year-10,year)),
            "sporting_context_observations": context,
            # Positive D1 membership from both the final-rank archive and the
            # independently reconciled full seasonal market roster. This is
            # NOT D2 coverage or an administrative promotion/relégation audit.
            "verified_d1_membership_years": sorted(comparable & (official_years | secondary_years) & years) if division == 1 else [],
            "continuous_d1_five_seasons": division == 1 and years <= comparable & (official_years | secondary_years),
            "historical_division_path": division_path,
            "documented_other_division_years": sorted(other_division_years),
            "missing_market_years_explained_by_other_division": sorted(market_missing & other_division_years),
            "missing_market_years_unexplained": sorted(market_missing - other_division_years),
            "division_transition_coverage_years": transition_years,
            "division_transition_observations": transitions,
            "season_market_comparisons": seasonal,
            "comparable_season_market_years": sorted(comparable),
            "comparable_dated_market_years": sorted(dated_comparable),
            "missing_comparable_season_market_years": sorted(market_missing),
            "structural_market_requirement": {
                "policy": "seasonal_comparisons_v1",
                "status": market_status,
                "exact_valuation_date_required": False,
                "documented_seasons": sorted(comparable),
                "missing_seasons": sorted(market_missing),
                "source_independent_certification": False,
            },
            "sporting_observations": sorted(observations, key=lambda x:(x["season"],x["stage"])),
            "seasons_with_single_rank_observation": sorted(rank_years),
            "missing_or_ambiguous_rank_seasons": sorted(years-rank_years),
            "market_observations": market_rows, "verified_relative_market_seasons": [],
            "missing_verified_relative_market_seasons": sorted(years),
            "recorded_decision": decision, "user_approved_level": approved,
            # Any contrary/ambiguous recorded decision prevents automatic HORS TOP,
            # including proposals, duplicate decisions and historical exceptions.
            "automatic_opponent_decision_hold": any(r.get("country")==country and r.get("club") in exact for r in decisions),
            "user_expert_validation": expert_classification(decision, season),
            "certified_level": None, "certified": False,
            "pending": pending}
    if division == 2:
        from .d2_division_history import review
        result["d2_division_history_review"] = review(country,name,sorted(years),cutoff,
            division_path,market_missing)
    result["european_qualification_coverage"] = qualification_coverage.for_club(
        datasets[7] if len(datasets)>7 else {},country,division,exact,years,cutoff)
    cert = individual_certification.verify(result, datasets[6] if len(datasets)>6 else {}, cutoff)
    result["individual_certification"] = cert
    if cert:
        result.update(certified=True, certified_level=cert["level"], pending=[])
    result["ordinary_opponent_profile"] = opponent_profiles.verify(result, datasets[8] if len(datasets)>8 else {}, cutoff)
    return result


def enrich(report, cache, scope, now, datasets=None, registry=None):
    if report["status"] != "fresh":
        return report
    if datasets is None:
        datasets = load()
    if registry is None:
        registry = load_registry()
    scoped = {r["provider_id"]:r for r in scope["rows"] if r.get("provider_id") and
              r.get("status") == "provider_candidate_with_matches"}
    unique = {}
    counts = Counter()
    def resolve(league, season, tid, expected):
        entry = scoped[league]
        country, division = entry["country"], entry["division"]
        teams = cache.get("leagues", {}).get(league, {}).get("teams", {})
        cached = teams.get(tid, {})
        name = cached.get("team_name")
        # Never populate the shared cache using a contradictory scan label.
        if not isinstance(name, str) or not name.strip() or name != expected:
            return {"club": expected, "status": "identity_unresolved", "certified": False,
                    "user_approved_level": None, "market_observations": [],
                    "seasons_with_single_rank_observation": []}
        k = (league, season, tid)
        if k not in unique:
            item = dossier(country, division, name, season, now.date().isoformat(), datasets)
            item.update(team_id=tid, league_id=league, season=season)
            if (item.get("certified") or item.get("ordinary_opponent_profile")) and (
                    (item.get("certified") and not individual_certification.bound(item, league, tid))
                    or (item.get("ordinary_opponent_profile") and not opponent_profiles.bound(item, league, tid, season))
                    or sum(e.get("provider_id")==league for e in scope["rows"]) != 1
                    or sum((e.get("country"),e.get("division"))==(country,division) for e in scope["rows"]) != 1
                    or any(other!=tid and isinstance(t,dict) and
                           names(country,division,t.get("team_name")) & names(country,division,name)
                           for other,t in teams.items())):
                item.update(certified=False, certified_level=None, ordinary_opponent_profile=None,
                            pending=["provider_identity_binding"])
            if item.get("user_expert_validation") and (
                    not expert_bound(item, league, tid, season)
                    or sum(e.get("provider_id")==league for e in scope["rows"]) != 1
                    or sum((e.get("country"),e.get("division"))==(country,division) for e in scope["rows"]) != 1
                    or any(other!=tid and isinstance(t,dict) and
                           names(country,division,t.get("team_name")) & names(country,division,name)
                           for other,t in teams.items())):
                item.update(user_expert_validation=None, user_approved_level=None)
            unique[k] = item
        return unique[k]

    candidate_clubs = {}
    from .d2_relegation_disparity import load as load_d2_market, market_pair, evidence as d2_relegation_evidence
    current_d2_markets=load_d2_market() if any(r.get("division")==2 for r in report["rows"]) else []
    for r in report["rows"]:
        ident = r["research_identity"]
        league = ident["league_id"]
        entry = scoped[league]
        country, division = entry["country"], entry["division"]
        club_info = {}
        for role in ("home", "away"):
            club_info[role] = resolve(league, ident["season"], ident[f"{role}_team_id"], r[f"{role}_team"])
        # Prevent reusing a cached dossier under a conflicting scan label.
        for role in ("home", "away"):
            if club_info[role].get("club") != r[f"{role}_team"] and (club_info[role].get("certified") or club_info[role].get("ordinary_opponent_profile")):
                club_info[role] = dict(club_info[role],certified=False,certified_level=None,
                                       ordinary_opponent_profile=None, pending=["provider_identity_binding"])
        for role in ("home", "away"):
            candidate_clubs[(league, ident["season"], ident[f"{role}_team_id"])] = club_info[role]
        target = club_info[r["side"]]
        approved = target["user_approved_level"]
        eligible = LEVELS[:2] if r["side"] == "away" else LEVELS[:4]
        hold = fixture_hold(r, registry, now)
        contradiction = negative_top_evidence(ident, registry, now.date().isoformat()) if division == 1 and r["side"] == "away" else None
        opponent = club_info["away" if r["side"] == "home" else "home"]
        if division==2:
            r.pop("d2_current_market",None)
            r.pop("d2_relegation_review",None)
            market=market_pair(r,cache,now,current_d2_markets)
            if market:
                r["d2_current_market"]=market
                proof=d2_relegation_evidence(dict(r,structural_dossiers=club_info))
                if proof:r["d2_relegation_review"]={**proof,"match_admission":False}
        data_pass = bool(target.get("certified") and (opponent.get("certified") or opponent.get("ordinary_opponent_profile")) and
                               target.get("certified_level") in eligible and not hold and not contradiction)
        expert_pass = bool(not hold and not contradiction and expert_match_levels(dict(r,structural_dossiers=club_info)))
        structural_pass = data_pass or expert_pass
        if hold:
            state = "official_fixture_hold"
        elif (target.get("user_expert_validation") or {}).get("expert_classification") == "HORS_TOP":
            state = "user_approved_level_ineligible"
        elif approved is not None and approved not in eligible:
            state = "user_approved_level_ineligible"
        elif contradiction and approved:
            state = "structural_evidence_conflict"
        elif contradiction:
            state = "documented_non_top12"
        elif data_pass:
            state = "structural_certified"
        elif expert_pass:
            state = "structural_expert_documented"
        else:
            state = "structural_review_pending"
        r.update(structural_status=state, structural_dossiers=club_info,
                 fixture_hold=hold, negative_top_evidence=contradiction,
                 structural_admission=structural_pass,
                 structural_admission_basis="data" if data_pass else "expert_with_five_season_evidence" if expert_pass else None)
        if structural_pass and isinstance(r.get("missing"),list):
            r["missing"] = [v for v in r["missing"] if v != "approved_structural_levels"]
        counts[state] += 1
    clubs = list(candidate_clubs.values())
    # Qualitative review support only: these are present-day structural
    # certifications, not historic TOP labels at the date of each match.
    # An unknown opponent remains unknown; nothing here changes admission.
    coverage = Counter()
    seen = set()
    for r in report["rows"]:
        ident = r["research_identity"]
        league, season = ident["league_id"], ident["season"]
        for role in ("home", "away"):
            for window in ("last_five", "venue_last_five"):
                for g in (r.get("history_evidence", {}).get(role, {}).get(window, {}).get("matches") or []):
                    tid, name = g.get("opponent_id"), g.get("opponent_name")
                    d = resolve(league, season, tid, name)
                    level = d.get("certified_level") if d.get("certified") is True else None
                    status = "certified_top" if level in LEVELS else (
                        "documented_ordinary" if d.get("ordinary_opponent_profile") else "unknown")
                    proof = None
                    if status == "unknown":
                        # Only the same identity-bound, independently documented
                        # five-season expert category already accepted for fixtures.
                        expert = expert_documented_level(d,dict(league_id=league,season=season,home_team_id=tid),"home")
                        if expert:
                            status = "expert_documented_ordinary" if expert=="HORS_TOP" else "expert_documented_top"
                            level = None if expert=="HORS_TOP" else expert
                            e=d["user_expert_validation"]
                            proof=dict(team_id=tid,league_id=league,season=season,classification=expert,
                                       decision_date=e["decision_date"],decision_reference=e["decision_reference"],
                                       comparative_seasons=d["expected_seasons"])
                    if status == "unknown":
                        from .recent_opponent_exceptions import evidence as recent_exception
                        exception=recent_exception(d,league,season,tid,name,now.date().isoformat(),
                                                    market_tables=datasets[3] if len(datasets)>3 else None,
                                                    game=g,subject_team_id=ident[role+"_team_id"])
                        if exception:
                            status="expert_recent_only_ordinary"
                            proof=exception
                    g["opponent_structure"] = {"status": status, "level": level if status in ("certified_top","expert_documented_top") else None,
                                               "as_of": now.date().isoformat(),
                                               "basis": "current_structural_registry_not_historical_rank"}
                    if proof is not None:
                        g["opponent_structure"]["expert_evidence"]=proof
                    key = (league, season, ident[role+"_team_id"], g.get("match_id"))
                    if key not in seen:
                        seen.add(key)
                        coverage[status] += 1
    report["recent_opposition_coverage"] = dict(coverage)
    report["structural_review"] = {"status_counts": dict(counts), "unique_clubs": len(clubs),
        "clubs_with_approved_level": sum(c["user_approved_level"] is not None for c in clubs),
        "clubs_validated_by_user_expert": sum(bool(c.get("user_expert_validation")) for c in clubs),
        "clubs_with_five_single_rank_observations": sum(len(c["seasons_with_single_rank_observation"]) == 5 for c in clubs),
        "clubs_with_five_official_final_years": sum(len(c.get("official_final_years",[]))==5 for c in clubs),
        "clubs_with_market_observations": sum(bool(c["market_observations"]) for c in clubs),
        "clubs_with_season_market_comparisons": sum(bool(c.get("season_market_comparisons")) for c in clubs),
        "clubs_with_five_comparable_season_market_years": sum(len(c.get("comparable_season_market_years", [])) == 5 for c in clubs),
        "clubs_with_division_transition_observations": sum(bool(c.get("division_transition_observations")) for c in clubs),
        "clubs_with_documented_market_requirement": sum(c.get("structural_market_requirement",{}).get("status")=="documented" for c in clubs),
        "clubs_with_final_rank_market_review_ready": sum(bool(c.get("final_rank_market_review_ready")) for c in clubs),
        "certified_clubs": sum(bool(c.get("certified")) for c in clubs)}
    return report
