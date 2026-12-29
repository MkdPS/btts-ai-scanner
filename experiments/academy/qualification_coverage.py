"""Five-year association entry lists, separate from actual UEFA campaign evidence."""
import json

ARCHIVE = "docs/european-qualification-country-lists-2026-12-27.json"
EXTENSION = "docs/european-qualification-es-de-2026-12-28.json"
AT_EXTENSION = "docs/european-qualification-at-2026-12-29.json"
COUNTS = {"FR": [6,6,6,7,7], "EN": [7,7,8,7,9], "CH": [4,4,5,5,5], "PT": [6,6,6,5,5], "BE": [5,5,5,5,5]}
COUNTS.update({'IT': [7, 7, 7, 8, 7], 'NL': [5, 5, 5, 6, 6], 'TR': [5, 5, 4, 5, 5], 'DK': [5, 5, 4, 4, 4], 'SC': [5, 5, 5, 5, 5], 'GR': [4, 4, 5, 4, 5], 'IL': [4, 4, 4, 4, 4], 'RO': [4, 4, 4, 4, 4]})
COUNTS.update({"ES": [7,7,8,7,8], "DE": [7,8,7,8,7]})
COUNTS["AT"] = [5]*5
STAGES = {"CL-GS","CL-LS","CL-Q2","CL-Q2nc","CL-Q3nc","CL-PO",
          "EL-GS","EL-LS","EL-Q2","EL-Q3","EL-PO","ECL-Q2","ECL-Q3","CO-Q2","CO-PO","ECL-PO"}
STAGES.update({'CL-Q1', 'EL-Q3', 'CL-Q2nc', 'EL-Q2', 'CL-Q2', 'ECL-Q3', 'CL-LS', 'CL-Q3nc', 'EL-Q1', 'CL-GS', 'EL-GS', 'EL-LS', 'CO-PO', 'CL-Q3', 'ECL-Q2', 'EL-PO', 'CL-PO', 'ECL-PO', 'CO-Q2'})


# Exact, association-scoped aliases for the qualification-list source only.
# Do not treat orthographic differences as evidence of nonparticipation.
ENTRY_ALIASES = {
    "AT": (("Salzburg", "RB Salzburg", "FC Salzburg"), ("Sturm Graz", "SK Sturm Graz"),
           ("Austria Wien", "FK Austria Wien"), ("Rapid Wien", "SK Rapid Wien"), ("LASK", "LASK Linz")),
    "PT": (("Santa Clara", "CD Santa Clara"),),
    "IT": (("Inter", "Inter Milan"), ("Milan", "AC Milan"), ("Atalanta", "Atalanta BC")),
    "NL": (("FC Twente", "FC Twente Enschede"),),
    "TR": (("Beşiktaş", "Besiktas"), ("Başakşehir", "Istanbul Basaksehir")),
    "DK": (("FC København", "F.C. København"), ("AGF", "AGF Aarhus"),
           ("Silkeborg", "Silkeborg IF"), ("Nordsjælland", "FC Nordsjælland"), ("Viborg", "Viborg FF")),
    "GR": (("Olympiacos", "Olympiakos Piraeus"),),
    "IL": (("Maccabi Tel Aviv", "Maccabi Tel-Aviv"), ("Hapoel Beer Sheva", "Hapoel Beer-Sheva"),
           ("Maccabi Petah Tikva", "Maccabi Petah-Tikva")),
    "RO": (("Farul Constanţa", "Farul Constanta"), ("Sepsi", "Sepsi OSK")),
}


def entry_names(country, exact):
    names = set(exact)
    for aliases in ENTRY_ALIASES.get(country, ()):
        if names.intersection(aliases):
            names.update(aliases)
    return names


def load(root):
    p=root/ARCHIVE
    data = json.loads(p.read_text()) if p.exists() else {}
    supplemental = root/EXTENSION
    if supplemental.exists():
        data["es_de_supplement"] = json.loads(supplemental.read_text())
    at = root/AT_EXTENSION
    if at.exists():
        data["at_supplement"] = json.loads(at.read_text())
    return data


def for_club(archive, country, division, exact, years, cutoff):
    archive_path, expected_date = ARCHIVE, "2026-12-27"
    if country in ("ES", "DE"):
        archive = archive.get("es_de_supplement", {})
        archive_path, expected_date = EXTENSION, "2026-12-28"
    if country == "AT":
        archive = archive.get("at_supplement", {})
        archive_path, expected_date = AT_EXTENSION, "2026-12-29"
    if (country not in COUNTS or division != 1 or archive.get("schema")!="academy-european-qualification-country-v1"
            or archive.get("review_date")!=expected_date or cutoff<archive["review_date"]):
        return []
    exact = entry_names(country, exact)
    output=[]
    for y in sorted(set(years)&set(range(2021,2026))):
        tables=[t for t in archive.get("tables",[]) if (t.get("country"),t.get("season_start"))==(country,y)]
        if len(tables)!=1:
            continue
        t=tables[0]
        url = f"https://mail.kassiesa.net/uefa/history/qual{y}.html"
        if country == "AT":
            host = "bkassies.nl/uefabackup" if y < 2023 else "kassiesa.net/uefa"
            url = f"https://{host}/history/qual{y}.html"
        if t.get("source_url") != url:
            continue
        rows=t.get("clubs",[])
        if (len(rows)!=COUNTS[country][y-2021] or any(not isinstance(r.get("club"),str) or
                not r["club"].strip() or r.get("entry_stage") not in STAGES for r in rows) or
                len({r["club"] for r in rows})!=len(rows)):
            continue
        matches=[r for r in rows if r["club"] in exact]
        if len(matches)>1:
            continue
        output.append(dict(season_start=y,listed_qualified=bool(matches),
            entry_stage=matches[0]["entry_stage"] if matches else None,
            source_url=t["source_url"],source_kind="secondary_qualification_list",
            reviewed_date=archive["review_date"],archive=archive_path))
    return output
