"""Separate official overall standings from regular-stage documentary evidence."""
import json
from datetime import date
from urllib.parse import urlparse

SCOTLAND_ARCHIVE = "docs/scotland-secondary-finals-2026-12-27.json"
BELGIUM_ARCHIVE = "docs/belgium-secondary-finals-2026-12-27.json"
PORTUGAL_ARCHIVE = "docs/portugal-official-finals-2026-12-27.json"
PORTUGAL_SOURCES = {
    2021: "https://www.ligaportugal.pt/equipa/106/bsad/ligaportugalbwin/20212022",
    2022: "https://www.ligaportugal.pt/competicao/626/liga-portugal-bwin/20222023/classificacao",
    2023: "https://www.ligaportugal.pt/competicao/621/liga-portugal-betclic/20232024/classificacao",
    2024: "https://www.ligaportugal.pt/competicao/721/liga-portugal-betclic/20242025/classificacao",
    2025: "https://www.ligaportugal.pt/competicao/854/liga-portugal-betclic/20252026/classificacao",
}
SWISS_ARCHIVE = "docs/switzerland-official-finals-2026-12-26.json"
SWISS_2016_PDF = ("https://assets-eu-01.kc-usercontent.com/3668e732-8a21-0181-1c69-be073a63937a/"
                  "c185ba87-2275-4923-a201-cd4e43855964/Rapport_Annuel_SFL_2016-17_FR.pdf#page=23")


def load(root):
    path = root / SWISS_ARCHIVE
    data = json.loads(path.read_text()) if path.exists() else {}
    pt = root / PORTUGAL_ARCHIVE
    if pt.exists():
        data["other_archives"] = {"PT": json.loads(pt.read_text())}
    be = root / BELGIUM_ARCHIVE
    if be.exists():
        data["secondary_archives"] = {"BE": json.loads(be.read_text())}
    sc = root / SCOTLAND_ARCHIVE
    if sc.exists():
        data["scotland_secondary_archive"] = json.loads(sc.read_text())
    from . import priority_final_evidence
    data["priority_final_archive"] = priority_final_evidence.load(root)
    from . import split_final_evidence
    data["split_final_archive"] = split_final_evidence.load(root)
    return data


def valid_table(table, archived_rosters, country="CH"):
    y = table.get("season_start")
    if type(y) is not int or not 2016 <= y <= 2025 or table.get("stage") != "overall_final":
        return False
    url = table.get("source_url")
    if not isinstance(url,str):
        return False
    try:
        p = urlparse(url)
        source = (url == SWISS_2016_PDF if y == 2016 else
                  p.scheme == "https" and p.netloc == "report.sfl.ch" and
                  p.path.startswith(f"/report/sportlicher-rueckblick/{y}-{str(y+1)[-2:]}/"))
    except ValueError:
        return False
    if country == "PT":
        source = PORTUGAL_SOURCES.get(y) == url and y in archived_rosters
        n = 18
    elif country == "CH":
        n = 10 if y < 2023 else 12
    else:
        return False
    rows = table.get("rows",[])
    if not source or not isinstance(rows,list) or len(rows) != n:
        return False
    if any(not isinstance(r,dict) or type(r.get("rank")) is not int or
           not isinstance(r.get("club"),str) or not r["club"].strip() for r in rows):
        return False
    roster = {r["club"] for r in rows}
    return (len(roster) == n and {r["rank"] for r in rows} == set(range(1,n+1))
            and (y not in archived_rosters or roster == archived_rosters[y]))


# England is a single-stage league. Existing complete, explicitly sourced
# 38-match final tables qualify as final observations without re-importing.
ENGLISH_SOURCES = {
    2021: ("secondary_final_table", "https://www.rsssf.org/tablese/eng2022.html"),
    2022: ("secondary_final_table", "https://www.rsssf.org/tablese/eng2023.html"),
    2023: ("secondary_final_table", "https://www.rsssf.org/tablese/eng2024.html"),
    2024: ("official_final_table", "https://www.premierleague.com/en/tables/premier-league/2024-25?round=L_1"),
    2025: ("official_final_table", "https://www.premierleague.com/en/tables/premier-league?competition=8&season=2025"),
}


ENGLISH_D2_SOURCES = {
    2021: ENGLISH_SOURCES[2021], 2022: ENGLISH_SOURCES[2022],
    2023: ("official_final_table", "https://www.efl.com/competitions/efl-championship/2023-24/"),
    2024: ("secondary_final_table", "https://www.rsssf.org/tablese/eng2025.html"),
    2025: ("official_final_table", "https://www.efl.com/news/2026/may/02/ipswich-clinch-premier-league-promotion---championship-final-day/"),
}

def english_finals(historical_tables, names, first_year, cutoff, source_type, division=1):
    result=[]
    n = 20 if division == 1 else 24
    for y,(kind,url) in (ENGLISH_SOURCES if division == 1 else ENGLISH_D2_SOURCES).items():
        if kind!=source_type or not first_year-5<=y<first_year:
            continue
        tables=[(a,date_,t) for a,date_,t in historical_tables if t.get("season_start")==y]
        if len(tables)!=1:
            continue
        archive,reviewed,t=tables[0]
        if (archive!="england_sporting_history.json" or not isinstance(reviewed,str) or reviewed>cutoff
            or t.get("division")!=division or t.get("stage")!="regular_season"
            or (t.get("source_type"),t.get("source_url"))!=(kind,url)):
            continue
        rows=t.get("rows",[])
        if (len(rows)!=n or any(type(r.get("rank")) is not int or r.get("played")!=2*(n-1)
                or not isinstance(r.get("club"),str) or not r["club"] for r in rows)
                or len({r["club"] for r in rows})!=n or {r["rank"] for r in rows}!=set(range(1,n+1))):
            continue
        found=[r for r in rows if r["club"] in names]
        if len(found)==1:
            result.append(dict(season=y,stage="overall_final",club=found[0]["club"],rank=found[0]["rank"],
                 source_url=url,reviewed_date=reviewed,archive=archive,source_access=kind))
    return result


# Exact, previously archived single-stage full-season sources.
ITALY_2021_CORROBORATION = (
    "AC Milan", "Inter Milan", "Napoli", "Juventus", "Lazio", "Roma", "Fiorentina",
    "Atalanta BC", "Hellas Verona", "Torino", "Sassuolo", "Udinese", "Bologna",
    "Empoli", "Sampdoria", "Spezia", "Salernitana", "Cagliari", "Genoa", "Venezia",
)
ITALY_2021_SOURCE = "https://www.sportsmole.co.uk/football/Serie-A/2021-22/table.html"
ROUND_ROBIN_SOURCES = {
    **{("SA",1,y): ("saudi_arabia_d1_sporting_history.json","regular_season","secondary_final_table",16 if y<2023 else 18,f"https://www.rsssf.org/tabless/sau{y+1}.html") for y in range(2021,2026)},
    ("IT",1,2021): ("italy_sporting_history.json",None,"secondary_final_table",20,"https://www.transfermarkt.com/serie-a/spieltagtabelle/wettbewerb/IT1/saison_id/2021"),
    ('DE',1,2021): ('germany_sporting_history.json',None,'official_final_table',18,'https://www.bundesliga.com/de/bundesliga/liveticker-ergebnisse-tabelle/2021-2022/34'),
    ('DE',1,2022): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/bundesliga/2022-23/34'),
    ('DE',1,2023): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/bundesliga/2023-24/34'),
    ('DE',1,2024): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/bundesliga/2024-2025/34'),
    ('DE',1,2025): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/bundesliga/2025-2026/34'),
    ('DE',2,2021): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/2-bundesliga/2021-22/current'),
    ('DE',2,2022): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/2-bundesliga/2022-23/current'),
    ('DE',2,2023): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/2-bundesliga/2023-24/current'),
    ('DE',2,2024): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/2-bundesliga/2024-2025/34'),
    ('DE',2,2025): ('germany_sporting_history.json',None,'official_final_table',18,'https://datencenter.dfb.de/datencenter/2-bundesliga/2025-2026/34'),
    ('ES',1,2021): ('spain_sporting_history.json',None,'official_final_table',20,'https://rfef.es/sites/default/files/2023-07/MEMORIA%202022.pdf#page=110'),
    ('ES',1,2022): ('spain_sporting_history.json',None,'official_final_table',20,'https://rfef.es/sites/default/files/2023-07/MEMORIA_RFEF_2023%20interactivo%20baja.pdf#page=122'),
    ('ES',1,2023): ('spain_sporting_history.json',None,'official_final_table',20,'https://rfef.es/sites/default/files/2024-11/MEMORIA_RFEF_2024_Interactivo.pdf#page=126'),
    ('ES',1,2024): ('spain_sporting_history.json',None,'official_final_table',20,'https://www.cdleganes.com/public/Attachment/2026/2/informeauditoracdleganes2024_2025definitivo.pdf#page=59'),
    ('ES',1,2025): ('spain_sporting_history.json',None,'official_final_table',20,'https://rfef.es/sites/default/files/2026-11/MEMORIA_RFEF_2025-2026_05.11.2026_baja.pdf#page=115'),
    ('ES',2,2021): ('spain_sporting_history.json',None,'official_final_table',22,'https://rfef.es/sites/default/files/2023-07/MEMORIA%202022.pdf#page=111'),
    ('ES',2,2022): ('spain_sporting_history.json',None,'official_final_table',22,'https://www.realracingclub.es/partidos/temporada-2022-2023-laliga-smartbank-42-r-racing-club-vs-fc-cartagena'),
    ('ES',2,2023): ('spain_sporting_history.json',None,'official_final_table',22,'https://rfef.es/sites/default/files/2024-11/MEMORIA_RFEF_2024_Interactivo.pdf#page=127'),
    ('ES',2,2024): ('spain_sporting_history.json',None,'official_final_table',22,'https://www.realracingclub.es/partidos/temporada-2024-2025-laliga-hypermotion-42-r-racing-club-vs-granada-cf'),
    ('ES',2,2025): ('spain_sporting_history.json',None,'official_final_table',22,'https://rfef.es/sites/default/files/2026-11/MEMORIA_RFEF_2025-2026_05.11.2026_baja.pdf?cb=8c3e3921#page=116'),
    ('FR',2,2021): ('france_sporting_history.json',None,'secondary_final_table',20,'https://www.lequipe.fr/Football/ligue-2/saison-2021-2022/page-classement-equipes/general'),
    ('FR',2,2022): ('france_sporting_history.json',None,'secondary_final_table',20,'https://www.lequipe.fr/Football/ligue-2/saison-2022-2023/page-classement-equipes/general'),
    ('FR',2,2023): ('france_sporting_history.json',None,'secondary_final_table',20,'https://www.lequipe.fr/Football/ligue-2/saison-2023-2024/page-classement-equipes/general'),
    ('FR',2,2024): ('france_sporting_history.json',None,'secondary_final_table',18,'https://www.lequipe.fr/Football/ligue-2/saison-2024-2025/page-classement-equipes/general'),
    ('FR',2,2025): ('france_sporting_history.json',None,'secondary_final_table',18,'https://www.lequipe.fr/Football/ligue-2/saison-2025-2026/page-classement-equipes/general'),
    ('EN',2,2021): ('england_sporting_history.json','regular_season','secondary_final_table',24,'https://www.rsssf.org/tablese/eng2022.html'),
    ('EN',2,2022): ('england_sporting_history.json','regular_season','secondary_final_table',24,'https://www.rsssf.org/tablese/eng2023.html'),
    ('EN',2,2023): ('england_sporting_history.json','regular_season','official_final_table',24,'https://www.efl.com/competitions/efl-championship/2023-24/'),
    ('EN',2,2024): ('england_sporting_history.json','regular_season','secondary_final_table',24,'https://www.rsssf.org/tablese/eng2025.html'),
    ('EN',2,2025): ('england_sporting_history.json','regular_season','official_final_table',24,'https://www.efl.com/news/2026/may/02/ipswich-clinch-premier-league-promotion---championship-final-day/'),
    ('IT',1,2022): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.sportsmole.co.uk/football/Serie-A/2022-23/table.html'),
    ('IT',1,2023): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.sportsmole.co.uk/football/Serie-A/2023-24/table.html'),
    ('IT',1,2024): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.sportsmole.co.uk/football/Serie-A/2024-25/table.html'),
    ('IT',1,2025): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.sportsmole.co.uk/football/Serie-A/2025-26/table.html'),
    ('IT',2,2021): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.sportsmole.co.uk/football/serie-b/2021-22/table.html'),
    ('IT',2,2022): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.sportsmole.co.uk/football/serie-b/2022-23/table.html'),
    ('IT',2,2023): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.rsssf.org/tablesi/ital2024.html'),
    ('IT',2,2024): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.sportsmole.co.uk/football/Serie-B/2024-25/table.html'),
    ('IT',2,2025): ('italy_sporting_history.json',None,'secondary_final_table',20,'https://www.sportsmole.co.uk/football/Serie-B/2025-26/table.html'),
    ('NL',1,2021): ('netherlands_sporting_history.json','regular_season','secondary_final_table',18,'https://www.sportsmole.co.uk/football/Eredivisie/2021-22/table.html'),
    ('NL',1,2022): ('netherlands_sporting_history.json','regular_season','secondary_final_table',18,'https://www.sportsmole.co.uk/football/eredivisie/2022-23/table.html'),
    ('NL',1,2023): ('netherlands_sporting_history.json','regular_season','secondary_final_table',18,'https://www.sportsmole.co.uk/football/Eredivisie/2023-24/table.html'),
    ('NL',1,2024): ('netherlands_sporting_history.json','regular_season','secondary_final_table',18,'https://www.sportsmole.co.uk/football/Eredivisie/2024-25/table.html'),
    ('NL',1,2025): ('netherlands_sporting_history.json','regular_season','secondary_final_table',18,'https://www.sportsmole.co.uk/football/Eredivisie/2025-26/table.html'),
    ('TR',1,2021): ('turkey_sporting_history.json','regular_season','official_final_table',20,'https://www.tff.org/Resources/TFF/Auto/f11601a22ab2474299d6ac51e36a69df.pdf'),
    ('TR',1,2022): ('turkey_sporting_history.json','regular_season','official_final_table',19,'https://www.tff.org/Resources/TFF/Auto/1fbbce6a89c1444abeddf2066d5853b2.pdf'),
    ('TR',1,2023): ('turkey_sporting_history.json','regular_season','official_final_table',20,'https://www.tff.org/Resources/TFF/Auto/c8702e24d1614305b478ded543786b5c.pdf'),
    ('TR',1,2024): ('turkey_sporting_history.json','regular_season','official_final_table',19,'https://www.tff.org/Resources/TFF/Auto/9b87492fa64742839861615e03e53fa1.pdf'),
    ('TR',1,2025): ('turkey_sporting_history.json','regular_season','official_final_table',18,'https://www.tff.org/Resources/TFF/Auto/c2b73a098e3949c5bb776968eea6f931.pdf'),
    ('ZA',1,2021): ('south_africa_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tablesz/zaf2022.html'),
    ('ZA',1,2022): ('south_africa_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tablesz/zaf2023.html'),
    ('ZA',1,2023): ('south_africa_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tablesz/zaf2024.html'),
    ('ZA',1,2024): ('south_africa_d1_sporting_history.json','regular_season','secondary_final_table',15,'https://www.rsssf.org/tablesz/zaf2025.html'),
    ('ZA',1,2025): ('south_africa_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tablesz/zaf2026.html'),
    ('AE',1,2021): ('uae_d1_sporting_history.json','regular_season','secondary_final_table',14,'https://www.rsssf.org/tablesu/uae2022.html'),
    ('AE',1,2022): ('uae_d1_sporting_history.json','regular_season','secondary_final_table',14,'https://www.rsssf.org/tablesu/uae2023.html'),
    ('AE',1,2023): ('uae_d1_sporting_history.json','regular_season','secondary_final_table',14,'https://www.rsssf.org/tablesu/uae2024.html'),
    ('AE',1,2024): ('uae_d1_sporting_history.json','regular_season','secondary_final_table',14,'https://www.rsssf.org/tablesu/uae2025.html'),
    ('AE',1,2025): ('uae_d1_sporting_history.json','regular_season','secondary_final_table',14,'https://www.rsssf.org/tablesu/uae2026.html'),
    ('SA',1,2021): ('saudi_arabia_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tabless/sau2022.html'),
    ('SA',1,2022): ('saudi_arabia_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tabless/sau2023.html'),
    ('SA',1,2023): ('saudi_arabia_d1_sporting_history.json','regular_season','secondary_final_table',18,'https://www.rsssf.org/tabless/sau2024.html'),
    ('SA',1,2024): ('saudi_arabia_d1_sporting_history.json','regular_season','secondary_final_table',18,'https://www.rsssf.org/tabless/sau2025.html'),
    ('SA',1,2025): ('saudi_arabia_d1_sporting_history.json','regular_season','secondary_final_table',18,'https://www.rsssf.org/tabless/sau2026.html'),
    # 2021 is explicitly numbered across two final groups, not round-robin.
    ('CN',1,2021): ('china_2021_sporting_history.json','overall_final','secondary_final_table',16,'https://www.rsssf.org/tablesc/china2021.html'),
    ('CN',1,2022): ('china_d1_sporting_history.json','regular_season','secondary_final_table',18,'https://www.rsssf.org/tablesc/china2022.html'),
    ('CN',1,2023): ('china_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tablesc/china2023.html'),
    ('CN',1,2024): ('china_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tablesc/china2024.html'),
    ('CN',1,2025): ('china_d1_sporting_history.json','regular_season','secondary_final_table',16,'https://www.rsssf.org/tablesc/china2025.html'),
}

def archived_round_robin(archive, country, division, exact_names, first_year, cutoff, historical_tables, source_type):
    """Reuse complete single-stage finals; keep prior club-specific reviews intact."""
    registered=any(r.get("country")==country and r.get("division")==division and r.get("club") in exact_names
        for r in archive.get("priority_final_archive",{}).get("clubs",[]))
    if registered:
        return []
    output=[]
    for y in range(first_year-5,first_year):
        contract=ROUND_ROBIN_SOURCES.get((country,division,y))
        if not contract:
            continue
        file,stage,kind,n,url=contract
        if kind!=source_type:
            continue
        matches=[(a,stamp,t) for a,stamp,t in historical_tables if t.get("season_start")==y]
        if len(matches)!=1:
            continue
        a,stamp,t=matches[0]
        try:
            if date.fromisoformat(stamp).isoformat()!=stamp or stamp>cutoff:
                continue
        except (TypeError,ValueError):
            continue
        if (a,t.get("stage"),t.get("source_type"),t.get("source_url"),t.get("division"))!=(file,stage,kind,url,division):
            continue
        if (country,division,y)==("ZA",1,2024) and cutoff<"2026-12-27":
            continue
        rows=t.get("rows",[])
        china_split = (country,division,y) == ("CN",1,2021)
        if china_split and (stamp != "2026-12-29" or not isinstance(rows,list) or
                any(not isinstance(r,dict) or type(r.get("rank")) is not int or
                    r.get("final_group") != ("championship" if r["rank"]<=8 else "relegation") for r in rows)):
            continue
        if (not isinstance(rows,list) or len(rows)!=n or any(not isinstance(r,dict)
                or type(r.get("rank")) is not int or r.get("played")!=(22 if china_split else 2*(n-1))
                or not isinstance(r.get("club"),str) or not r["club"].strip()
                or r["club"]!=r["club"].strip() for r in rows)
                or len({r["club"] for r in rows})!=n or {r["rank"] for r in rows}!=set(range(1,n+1))):
            continue
        if (country,division,y)==("IT",1,2021):
            # Transfermarkt is also the market-value source; independently
            # corroborate every rank before treating this as review-ready.
            if cutoff<"2026-12-28" or tuple(r["club"] for r in sorted(rows,key=lambda r:r["rank"]))!=ITALY_2021_CORROBORATION:
                continue
            url=ITALY_2021_SOURCE
            stamp="2026-12-28"
        found=[r for r in rows if r["club"] in exact_names]
        if len(found)==1:
            record=dict(season=y,stage="overall_final",club=found[0]["club"],rank=found[0]["rank"],
                        source_url=url,reviewed_date=stamp,archive=file,source_access=kind)
            if (country,division,y)==("ZA",1,2024):
                record["roster_caveat"]="Royal_AM_results_annulled_not_in_ranked_table"
            output.append(record)
    return output


def for_club(archive, country, division, exact_names, first_year, cutoff, historical_tables):
    if any((country,division,y) in ROUND_ROBIN_SOURCES for y in range(first_year-5,first_year)):
        return archived_round_robin(archive,country,division,exact_names,first_year,cutoff,historical_tables,"official_final_table")
    if country=="EN" and division in (1,2):
        return english_finals(historical_tables,exact_names,first_year,cutoff,"official_final_table",division)
    archive_file = SWISS_ARCHIVE
    if country == "PT":
        archive = archive.get("other_archives",{}).get("PT",{})
        archive_file = PORTUGAL_ARCHIVE
    if division != 1 or country not in ("CH","PT") or (country,division)!=(archive.get("country"),archive.get("division")):
        return []
    reviewed = archive.get("review_date")
    try:
        if date.fromisoformat(reviewed).isoformat()!=reviewed or reviewed>cutoff:
            return []
    except (TypeError,ValueError):
        return []
    if archive.get("schema")!="academy-official-final-ranks-v1":
        return []
    rosters = {t["season_start"]:{r["club"] for r in t["rows"]} for _,_,t in historical_tables
               if t.get("season_start") in range(2021,2026) and t.get("rows")}
    tables = archive.get("seasons",[])
    result=[]
    for table in tables:
        if not valid_table(table,rosters,country):
            continue
        y=table["season_start"]
        if country == "PT":
            # Single exact archived full-season ranking must corroborate the
            # independent indexed final table, not just its membership.
            comparable = [t for _, stamp, t in historical_tables
                          if t.get("season_start")==y and t.get("stage")=="regular_season"
                          and isinstance(stamp,str) and stamp<=cutoff]
            if (len(comparable)!=1 or
                {(r["club"],r["rank"]) for r in comparable[0]["rows"]} !=
                {(r["club"],r["rank"]) for r in table["rows"]}):
                continue
        if not first_year-10<=y<first_year or sum(t.get("season_start")==y for t in tables)!=1:
            continue
        rows=[r for r in table["rows"] if r["club"] in exact_names]
        if len(rows)==1:
            result.append(dict(season=y,stage="overall_final",rank=rows[0]["rank"],
                               club=rows[0]["club"],source_url=table["source_url"],
                               reviewed_date=reviewed,archive=archive_file,
                               source_access=table.get("source_access","official_report")))
    return sorted(result,key=lambda r:r["season"])


def recurrence(rows, years):
    expected=set(years)
    selected=[r for r in rows if r["season"] in expected]
    if len(selected)!=len(expected) or {r["season"] for r in selected}!=expected:
        return None
    return dict(stage="overall_final",seasons=sorted(expected),titles=sum(r["rank"]==1 for r in selected),
                top_two=sum(r["rank"]<=2 for r in selected),top_three=sum(r["rank"]<=3 for r in selected),
                top_four=sum(r["rank"]<=4 for r in selected))


def scotland_finals(archive, exact_names, first_year, cutoff, historical_tables):
    if (archive.get("schema"),archive.get("country"),archive.get("division"),archive.get("review_date")) != (
            "academy-scotland-secondary-finals-v1","SC",1,"2026-12-27") or cutoff<"2026-12-27":
        return []
    output=[]
    tables=archive.get("seasons",[])
    for y in range(first_year-5,first_year):
        selected=[t for t in tables if t.get("season_start")==y]
        base=[t for _,stamp,t in historical_tables if t.get("season_start")==y and t.get("division")==1
              and t.get("stage")=="regular_stage" and isinstance(stamp,str) and stamp<=cutoff]
        if len(selected)!=1 or len(base)!=1:continue
        t=selected[0]; rows=t.get("rows",[]); regular=base[0].get("rows",[])
        # Verify the full roster and the split groups independently of the final
        # order. A club cannot cross the top/bottom six after the split.
        def complete(rs):
            return len(rs)==12 and all(isinstance(r,dict) and type(r.get("rank")) is int
                and isinstance(r.get("club"),str) and r["club"] for r in rs) and len({r["club"] for r in rs})==12 and {r["rank"] for r in rs}==set(range(1,13))
        if (t.get("stage")!="overall_final" or t.get("source_url")!=f"https://rsssf.org/tabless/scot{y+1}.html"
            or not complete(rows) or not complete(regular) or any(r.get("played")!=38 for r in rows)
            or {r["club"] for r in rows if r["rank"]<=6}!={r["club"] for r in regular if r["rank"]<=6}
            or {r["club"] for r in rows if r["rank"]>6}!={r["club"] for r in regular if r["rank"]>6}):
            continue
        found=[r for r in rows if r["club"] in exact_names]
        if len(found)==1:
            output.append(dict(season=y,stage="overall_final",club=found[0]["club"],rank=found[0]["rank"],
                source_url=t["source_url"],reviewed_date=archive["review_date"],archive=SCOTLAND_ARCHIVE,
                source_access="secondary_full_post_split"))
    return output


def france_finals(historical_tables, names, first_year, cutoff):
    """Ligue 1 has one full double round-robin table, not a split/playoff table."""
    result = []
    for y in range(max(2021, first_year-5), min(2026, first_year)):
        tables = [(a,stamp,t) for a,stamp,t in historical_tables if t.get("season_start")==y]
        if len(tables)!=1:
            continue
        archive,reviewed,t=tables[0]
        url=f"https://www.lequipe.fr/Football/ligue-1/saison-{y}-{y+1}/page-classement-equipes/general"
        n=20 if y<2023 else 18
        if (archive!="france_sporting_history.json" or not isinstance(reviewed,str) or reviewed>cutoff
            or t.get("division")!=1 or t.get("stage")!="regular_season"
            or (t.get("source_type"),t.get("source_url"))!=("secondary_final_table",url)):
            continue
        rows=t.get("rows",[])
        if (len(rows)!=n or any(type(r.get("rank")) is not int or r.get("played")!=2*(n-1)
            or not isinstance(r.get("club"),str) or not r["club"] for r in rows)
            or len({r["club"] for r in rows})!=n or {r["rank"] for r in rows}!=set(range(1,n+1))):
            continue
        found=[r for r in rows if r["club"] in names]
        if len(found)==1:
            result.append(dict(season=y,stage="overall_final",club=found[0]["club"],rank=found[0]["rank"],
                source_url=url,reviewed_date=reviewed,archive=archive,source_access="secondary_final_table"))
    return result


def secondary_for_club(archive, country, division, exact_names, first_year, cutoff, historical_tables):
    """Complete independent documentary finals, never official standings."""
    if (country,division)==("FR",1):
        return france_finals(historical_tables,exact_names,first_year,cutoff)
    if country=="EN" and division in (1,2):
        return english_finals(historical_tables,exact_names,first_year,cutoff,"secondary_final_table",division)
    if (country,division)==("SC",1):
        from . import priority_final_evidence
        old=priority_final_evidence.for_club(archive.get("priority_final_archive",{}),country,division,exact_names,first_year,cutoff,historical_tables)
        reviewed=scotland_finals(archive.get("scotland_secondary_archive",{}),exact_names,first_year,cutoff,historical_tables)
        registered=any(r.get("country")==country and r.get("division")==division and r.get("club") in exact_names
                       for r in archive.get("priority_final_archive",{}).get("clubs",[]))
        if registered and not old:return []
        if old:
            prior={r["season"]:r["rank"] for r in old}
            if any(prior.get(r["season"])!=r["rank"] for r in reviewed):return []
            return old
        return reviewed
    if division == 1 and country in ("DK", "GR", "IL", "RO", "AT"):
        from . import priority_final_evidence, split_final_evidence
        prior = priority_final_evidence.for_club(archive.get("priority_final_archive", {}), country, division, exact_names, first_year, cutoff, historical_tables)
        reviewed = split_final_evidence.for_club(archive.get("split_final_archive", {}), country, division, exact_names, first_year, cutoff, historical_tables)
        registered = any(r.get("country") == country and r.get("division") == division and r.get("club") in exact_names for r in archive.get("priority_final_archive", {}).get("clubs", []))
        if registered and not prior:
            return []
        if prior:
            ranks = {r["season"]:r["rank"] for r in prior}
            if any(ranks.get(r["season"]) != r["rank"] for r in reviewed):
                return []
            return prior
        return reviewed
    if (country, division) != ("BE", 1):
        from . import priority_final_evidence
        prior=priority_final_evidence.for_club(archive.get("priority_final_archive",{}),country,division,exact_names,first_year,cutoff,historical_tables)
        return prior or archived_round_robin(archive,country,division,exact_names,first_year,cutoff,historical_tables,"secondary_final_table")
    archive = archive.get("secondary_archives", {}).get("BE", {})
    reviewed = archive.get("review_date")
    try:
        if date.fromisoformat(reviewed).isoformat() != reviewed or reviewed > cutoff:
            return []
    except (TypeError, ValueError):
        return []
    if (archive.get("schema"), archive.get("country"), archive.get("division")) != (
            "academy-secondary-final-ranks-v1", "BE", 1):
        return []
    tables = archive.get("seasons", [])
    result = []
    for t in tables:
        y = t.get("season_start")
        if type(y) is not int or y not in range(2021, 2026) or not first_year-5 <= y < first_year:
            continue
        if (t.get("stage") != "overall_final" or
                t.get("source_url") != f"https://www.rsssf.org/tablesb/belg{y+1}.html" or
                sum(v.get("season_start") == y for v in tables) != 1):
            continue
        rows = t.get("rows", [])
        n = 18 if y < 2023 else 16
        if not isinstance(rows, list) or len(rows) != n or any(
                not isinstance(r, dict) or type(r.get("rank")) is not int or
                not isinstance(r.get("club"), str) for r in rows):
            continue
        roster = {r["club"] for r in rows}
        if len(roster) != n or {r["rank"] for r in rows} != set(range(1, n+1)):
            continue
        reference = [v for _, stamp, v in historical_tables if v.get("season_start") == y
                     and isinstance(stamp, str) and stamp <= cutoff]
        if len(reference) != 1 or roster != {r["club"] for r in reference[0]["rows"]}:
            continue
        found = [r for r in rows if r["club"] in exact_names]
        if len(found) == 1:
            row = found[0]
            result.append(dict(season=y, stage="overall_final", rank=row["rank"], club=row["club"],
                               ranking_stage=row["stage"], source_url=t["source_url"],
                               reviewed_date=reviewed, archive=BELGIUM_ARCHIVE,
                               source_access="secondary_historical_archive"))
    return sorted(result, key=lambda r: r["season"])
