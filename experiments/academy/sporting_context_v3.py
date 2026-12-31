"""Conservative structured import of the archived UEFA evidence, not a TOP decision."""
import json
from urllib.parse import urlparse

# Crosswalk scoped to the competition of origin; no substring matching.
CLUBS = {
    "Salzburg": ("AT", {"Salzburg", "RB Salzburg", "FC Salzburg"}),
    "Sturm Graz": ("AT", {"Sturm Graz", "SK Sturm Graz"}),
    "Austria Wien": ("AT", {"Austria Wien", "FK Austria Wien"}),
    "Rapid Wien": ("AT", {"Rapid Wien", "SK Rapid Wien"}),
    "LASK": ("AT", {"LASK", "LASK Linz"}),
    "Aris Thessaloniki": ("GR", {"Aris Thessaloniki"}),
    "Beitar Jerusalem": ("IL", {"Beitar Jerusalem"}),
    "Beşiktaş": ("TR", {"Beşiktaş"}),
    "Başakşehir": ("TR", {"Başakşehir"}),
    "Trabzonspor": ("TR", {"Trabzonspor"}),
    "AGF": ("DK", {"AGF", "AGF Aarhus"}),
    "Nordsjælland": ("DK", {"Nordsjælland", "FC Nordsjælland"}),
    "Brøndby IF": ("DK", {"Brøndby IF"}),
    "AEK Athens": ("GR", {"AEK Athens", "AEK (Athinai)"}),
    "Panathinaikos": ("GR", {"Panathinaikos", "Panathinaïkos"}),
    "Universitatea Craiova": ("RO", {"Universitatea Craiova", "CS Universitatea Craiova"}),
    "CFR Cluj": ("RO", {"CFR Cluj", "CFR 1907 Cluj"}),
    "Hapoel Beer Sheva": ("IL", {"Hapoel Beer Sheva", "Hapoel Be'er-Sheva", "Hapoel Beer-Sheva"}),
    "FC København": ("DK", {"FC København", "F.C. København"}),
    "Olympiacos": ("GR", {"Olympiacos", "Olympiakos Piraeus"}),
    "Maccabi Tel Aviv": ("IL", {"Maccabi Tel Aviv", "Maccabi Tel-Aviv"}),
    "Paris Saint-Germain": ("FR", {"Paris Saint-Germain", "Paris-SG", "Paris Saint Germain"}),
    "Lille": ("FR", {"Lille"}),
    "Lyon": ("FR", {"Lyon"}),
    "Marseille": ("FR", {"Marseille"}),
    "Lens": ("FR", {"Lens"}),
    "Rennes": ("FR", {"Rennes"}),
    "Napoli": ("IT", {"Napoli"}),
    "Lazio": ("IT", {"Lazio"}),
    "Roma": ("IT", {"Roma"}),
    "Fiorentina": ("IT", {"Fiorentina"}),
    "Inter": ("IT", {"Inter", "Inter Milan"}),
    "Milan": ("IT", {"Milan", "AC Milan"}),
    "Atalanta": ("IT", {"Atalanta", "Atalanta BC"}),
    "Ajax": ("NL", {"Ajax"}),
    "AZ Alkmaar": ("NL", {"AZ Alkmaar"}),
    "FC Twente": ("NL", {"FC Twente"}),
    "Monaco": ("FR", {"Monaco"}),
    "Nice": ("FR", {"Nice"}),
    "Bayer Leverkusen": ("DE", {"Bayer Leverkusen"}),
    "Real Betis": ("ES", {"Real Betis"}),
    "Villarreal": ("ES", {"Villarreal"}),
    "Real Sociedad": ("ES", {"Real Sociedad"}),
    "Eintracht Frankfurt": ("DE", {"Eintracht Frankfurt"}),
    "Athletic Club": ("ES", {"Athletic Club"}),
    "Barcelona": ("ES", {"Barcelona"}),
    "Atlético Madrid": ("ES", {"Atlético Madrid"}),
    "Real Madrid": ("ES", {"Real Madrid"}),
    "RB Leipzig": ("DE", {"RB Leipzig"}),
    "Bayern München": ("DE", {"Bayern München"}),
    "Borussia Dortmund": ("DE", {"Borussia Dortmund"}),

    "Liverpool": ("EN", {"Liverpool", "Liverpool FC"}),
    "Chelsea": ("EN", {"Chelsea", "Chelsea FC"}),
    "Heart of Midlothian": ("SC", {"Heart of Midlothian", "Hearts", "Heart of Midlothian FC"}),
    'Manchester City': ('EN', {'Manchester City'}),
    'Celtic': ('SC', {'Celtic'}),
    'PSV Eindhoven': ('NL', {'PSV Eindhoven'}),
    'Arsenal': ('EN', {'Arsenal'}),
    'Feyenoord': ('NL', {'Feyenoord'}),
    'Rangers': ('SC', {'Rangers'}),
    'Juventus': ('IT', {'Juventus'}),
    'FC Midtjylland': ('DK', {'FC Midtjylland'}),
    'PAOK Thessaloniki': ('GR', {'PAOK Thessaloniki'}),
    'Maccabi Haifa': ('IL', {'Maccabi Haifa'}),
    'FCSB': ('RO', {'FCSB'}),
    'Fenerbahçe': ('TR', {'Fenerbahçe'}),
    'Galatasaray': ('TR', {'Galatasaray'}),


    "Manchester United": ("EN", {"Manchester United", "Manchester United FC"}),
    "Basel": ("CH", {"Basel", "FC Basel", "FC Basel 1893"}),
    "Anderlecht": ("BE", {"Anderlecht", "RSC Anderlecht"}),
    "Sporting CP": ("PT", {"Sporting CP", "Sporting Lisbon", "Sporting"}),
    "Benfica": ("PT", {"Benfica", "SL Benfica"}),
    "Porto": ("PT", {"Porto", "FC Porto"}),
    "FC Porto": ("PT", {"Porto", "FC Porto"}),
    "Braga": ("PT", {"Braga", "SC Braga"}),
    "SC Braga": ("PT", {"Braga", "SC Braga"}),
    "Club Brugge": ("BE", {"Club Brugge", "Club Brugge KV"}),
    "Young Boys": ("CH", {"Young Boys", "BSC Young Boys", "BSC Young Boys Bern", "Young Boys Bern"}),
    "Genk": ("BE", {"Genk", "KRC Genk"}),
    "Antwerp": ("BE", {"Antwerp", "Royal Antwerp", "Royal Antwerp FC"}),
    "Servette": ("CH", {"Servette", "Servette FC"}),
    "Union SG": ("BE", {"Union SG", "Union St.Gilloise", "Union Saint-Gilloise"}),
    "Lugano": ("CH", {"Lugano", "FC Lugano"}),
}
HISTORICAL = (
    ("CH", {"Young Boys", "BSC Young Boys", "BSC Young Boys Bern", "Young Boys Bern"}, 17, 2024,
     "https://www.uefa.com/news-media/mediaservices/informationkits/competitions/uefachampionsleague/2025/match/2041871/"),
    ("AT", {"Salzburg", "RB Salzburg", "Red Bull Salzburg"}, 17, 2023,
     "https://www.uefa.com/uefachampionsleague/news/0252-0e75b57a6e45-c9dfa4fdaf17-1000--salzburg-facts/"),
    ("NL", {"Ajax", "Ajax Amsterdam"}, 36, 2022,
     "https://www.uefa.com/uefaconferenceleague/news/0289-19d9a6173b9e-7a84339b24c0-1000--club-facts-ajax/"),
)


def uefa_url(s):
    try:
        p = urlparse(s)
        return p.scheme == "https" and p.hostname == "www.uefa.com" and not p.username and not p.password
    except (ValueError, TypeError, AttributeError):
        return False


def year(value):
    if not isinstance(value, str) or len(value) != 7 or value[4] != "/":
        return None
    try:
        y = int(value[:4])
        return y if value[5:] == str(y+1)[-2:] else None
    except ValueError:
        return None


def load(root):
    output = []
    def add(club, source, reviewed, season, competition, status, archive):
        if club not in CLUBS or not uefa_url(source) or year(season) is None:
            return
        country, aliases = CLUBS[club]
        output.append(dict(country=country, aliases=sorted(aliases), season_start=year(season),
                           competition=competition, status=status, source_url=source,
                           review_date=reviewed, archive=archive))
    file = "priority-uefa-verified-2026-12-22.json"
    u = json.loads((root/"docs"/file).read_text())
    for club in u["clubs"]:
        flags = club["ucl_main"]
        if len(flags) != len(u["seasons"]):
            raise ValueError("Invalid UCL season alignment")
        for season,flag in zip(u["seasons"],flags):
            if type(flag) is bool:
                add(club["club"],club["source"],u["checked"],season,"UCL",
                    "main_stage" if flag else "not_main_stage",file)
    for season in u["season_evidence"]:
        for key, status in (("main","main_stage"),("qualifying_only","qualifying_only")):
            for club in season[key]:
                add(club,season["source"],u["checked"],season["season"],"UCL",status,file)
    file = "priority-europa-evidence-2026-12-22.json"
    e = json.loads((root/"docs"/file).read_text())
    for club in e["europa_league"]:
        if len(club["stages"]) != len(e["seasons"]):
            raise ValueError("Invalid UEL season alignment")
        for season,stage in zip(e["seasons"],club["stages"]):
            # Null is unknown; never infer nonqualification.
            if isinstance(stage,str) and stage:
                add(club["club"],club["source"],e["review_date"],season,"UEL",stage,file)
    union=e["union_sg"]
    if union.get("promotion")==2021 and uefa_url(union.get("source")):
        add("Union SG",union["source"],e["review_date"],"2021/22","domestic","promotion",file)
    if union.get("europa_group_2022_23") is True:
        add("Union SG",union["source"],e["review_date"],"2022/23","UEL","group",file)
    for file in ("priority-uefa-club-history-2026-12-26.json","priority-uefa-club-history-2026-12-27.json","priority-uefa-batch-history-2026-12-27.json", "es-de-uefa-batch-history-2026-12-28.json", "es-de-uefa-eight-history-2026-12-28.json", "fr-uefa-two-history-2026-12-28.json", "fr-it-nl-uefa-sixteen-history-2026-12-28.json", "six-leagues-uefa-three-top1-history-2026-12-29.json", "six-leagues-uefa-two-top2-history-2026-12-29.json", "six-leagues-uefa-four-regular-history-2026-12-29.json", "six-leagues-uefa-denmark-two-history-2026-12-29.json", "six-leagues-uefa-turkey-three-history-2026-12-29.json", "six-leagues-uefa-greece-israel-two-history-2026-12-29.json", "austria-uefa-two-history-2026-12-29.json", "austria-uefa-three-history-2026-12-31.json"):
        h = json.loads((root/"docs"/file).read_text())
        if h.get("schema")!="academy-uefa-club-history-v1":
            raise ValueError("Invalid UEFA history archive")
        for row in h["observations"]:
            if row.get("competition") not in ("UCL","UEL","UECL"):
                raise ValueError("Invalid European competition")
            add(row["club"],row["source"],h["review_date"],row["season"],row["competition"],row["status"],file)
    # Reviewed Austrian nonparticipation and title facts are kept distinct
    # from competition campaigns. Only these explicitly bound sources qualify.
    file = "austria-uefa-three-history-2026-12-31.json"
    h = json.loads((root/"docs"/file).read_text())
    if h.get("production_activation") is not False or h.get("review_date") != "2026-12-31":
        raise ValueError("Invalid Austrian documentary review")
    absence_sources = {
        ("LASK","2022/23"): "https://www.uefa.com/uefaeuropaleague/news/0254-0e99d1927920-f37ee8bf2534-1000--club-facts-lask/",
        ("LASK","2025/26"): "https://www.lask.at/de/m/news/lask-scheitert-im-europacup-play-off",
    }
    for row in h["documented_nonparticipation"]:
        if absence_sources.get((row["club"],row["season"])) != row["source"]:
            raise ValueError("Invalid Austrian absence evidence")
        country, aliases = CLUBS[row["club"]]
        output.append(dict(country=country,aliases=sorted(aliases),season_start=year(row["season"]),
            competition="UEFA",status="documented_nonparticipation",source_url=row["source"],
            review_date=h["review_date"],archive=file))
    title_sources = {
        "Austria Wien": (24,2021,"https://www.uefa.com/uefaconferenceleague/news/0278-15f6116adc2c-a16bcb798ad8-1000--austria-wien-facts/"),
        "Rapid Wien": (32,2021,"https://www.uefa.com/uefaconferenceleague/news/0277-158ca3fa7567-2f20deec5171-1000--club-facts-rapid-wien/"),
        "LASK": (2,2026,"https://www.lask.at/de/m/club"),
    }
    for row in h["historical_titles"]:
        if title_sources.get(row["club"]) != (row["titles"],row["through_year"],row["source"]):
            raise ValueError("Invalid Austrian title evidence")
        country, aliases = CLUBS[row["club"]]
        output.append(dict(country=country,aliases=sorted(aliases),competition="domestic",
            status="historical_title_total",titles=row["titles"],through_year=row["through_year"],
            source_url=row["source"],review_date=h["review_date"],archive=file))
    # Continental evidence is explicit; CAF is not UEFA and cannot trigger an
    # existing European certification or silently count as a UEFA campaign.
    file = "priority-caf-club-history-2026-12-27.json"
    h = json.loads((root/"docs"/file).read_text())
    if h.get("schema") != "academy-caf-club-history-v1" or h.get("activation") is not False:
        raise ValueError("Invalid CAF history archive")
    for row in h["observations"]:
        comp, status, source = row["competition"], row["status"], row["source"]
        url = urlparse(source)
        hosts = {"www.cafonline.com", "www.orlandopiratesfc.com"}
        if comp == "CAF" and status == "documented_nonparticipation":
            hosts = {"www.sowetan.co.za"}
        if (row["club"] != "Orlando Pirates" or year(row["season"]) is None
                or (comp, status) not in {("CAF_CC","final"),("CAF_CL","second_qualifying_round"),
                    ("CAF_CL","semi_final"),("CAF_CL","qualifying_only"),("CAF","documented_nonparticipation")}
                or url.scheme != "https" or url.hostname not in hosts or url.username or url.password):
            raise ValueError("Invalid CAF campaign evidence")
        output.append(dict(country="ZA", aliases=["Orlando Pirates"], season_start=year(row["season"]),
            competition=comp, status=status, source_url=source, review_date=h["review_date"], archive=file))
    from . import saudi_afc_review
    output.extend(saudi_afc_review.observations(saudi_afc_review.load(root)))
    for country,aliases,titles,through,url in HISTORICAL:
        output.append(dict(country=country,aliases=sorted(aliases),competition="domestic",
                           status="historical_title_total",titles=titles,through_year=through,
                           source_url=url,review_date="2026-12-22",archive="structural-uefa-evidence-2026-12-22.md"))
    return output


def for_club(rows,country,division,aliases,years,cutoff):
    from .structural_dossiers_v3 import valid_date
    if division != 1:
        return []
    return [{k:v for k,v in row.items() if k not in ("aliases","country")}
            for row in rows if row["country"]==country and set(row["aliases"]) & aliases
            and valid_date(row["review_date"]) and row["review_date"]<=cutoff
            and (row.get("season_start") in years or
                 (row.get("status")=="historical_title_total" and str(row["through_year"])<=cutoff[:4]))]
