"""Reviewed club-level certifications, separate from match/production admission."""
import json

ARCHIVE = "docs/individual-club-certifications-2026-12-27.json"
SCHEMA = "academy-individual-certification-v1"
BASEL_ABSENCE = "https://report.sfl.ch/report/sportlicher-rueckblick/2024-25/grosse-namen-bern-die-lange-reise-des-fc-lugano"

ANDERLECHT_ABSENCE = "https://press.rsca.be/le-rsc-anderlecht-presente-des-comptes-positifs-apres-la-saison-23-24"
ANDERLECHT_TITLES = "https://www.uefa.com/uefaconferenceleague/news/0278-15f65e00ac6f-82458d3a1f5b-1000--anderlecht-facts/"
ANDERLECHT_RANKS = [
    [2021,3,"https://www.uefa.com/uefaconferenceleague/news/027f-179cc01d1bb0-41cbf502bb7b-1000--anderlecht-vs-az-alkmaar-facts/","official_uefa"],
    [2022,11,"https://fbref.com/en/squads/08ad393c/history/Anderlecht-Stats-and-History","independent_secondary"],
    [2023,3,"https://editorial.uefa.com/resources/0290-1bba67b46b87-fb69e389a4d7-1000/first_division_clubs_2024-25.pdf#page=11","official_uefa"],
    [2024,4,"https://press.rsca.be/rsc-anderlecht-approves-the-2025-2026-annual-accounts-a-loss-of-137-million-euros","official_club"],
    [2025,4,"https://press.rsca.be/rsc-anderlecht-approves-the-2025-2026-annual-accounts-a-loss-of-137-million-euros","official_club"],
]


# Exactly the seven categories explicitly approved on 27 December.
# Porto and Benfica: the user expressly waived additional historical review.
BATCH = {
    ("PT","Sporting CP"): ("TOP1",[2,4,1,1,2]),
    ("PT","Benfica"): ("TOP1",[3,1,2,2,3]),
    ("PT","Porto"): ("TOP1",[1,2,3,3,1]),
    ("PT","Braga"): ("TOP3",[4,3,4,4,4]),
    ("CH","Lugano"): ("TOP3",[4,3,2,4,3]),
    ("BE","Club Brugge"): ("TOP1",[1,4,1,2,1]),
    ("BE","Union Saint-Gilloise"): ("TOP1",[2,3,2,1,2]),
    ("BE","Genk"): ("TOP2",[6,2,5,3,7]),
}
PRIORITY_SEVEN = {
    ('EN','Manchester City'): ("TOP1",[1, 1, 1, 3, 2]),
    ('SC','Celtic'): ("TOP1",[1, 1, 1, 1, 1]),
    ('NL','PSV Eindhoven'): ("TOP1",[2, 2, 1, 1, 1]),
    ('EN','Arsenal'): ("TOP2",[5, 2, 2, 2, 1]),
    ('NL','Feyenoord'): ("TOP2",[3, 1, 2, 3, 2]),
    ('SC','Rangers'): ("TOP2",[2, 2, 2, 2, 3]),
    ('IT','Juventus'): ("TOP2",[4, 7, 3, 4, 6]),
}
# Categories explicitly approved by the user after the continental review.
CONTINENTAL_SEVEN = {
    ("DK","FC Midtjylland"): ("TOP2",[2,7,1,2,2]),
    ("GR","PAOK Thessaloniki"): ("TOP3",[2,4,1,3,3]),
    ("IL","Maccabi Haifa"): ("TOP2",[1,1,2,3,5]),
    ("RO","FCSB"): ("TOP2",[2,2,1,1,8]),
    ("TR","Fenerbahçe"): ("TOP2",[2,2,2,2,2]),
    ("TR","Galatasaray"): ("TOP1",[13,1,1,1,1]),
    ("ZA","Orlando Pirates"): ("TOP2",[6,2,2,2,1]),
}
# All seven user decisions require full D1/D2 coverage and verified continental evidence.
CONTINENTAL_CERTIFIABLE = frozenset(CONTINENTAL_SEVEN)
CAF_ORLANDO_CAMPAIGNS = [(2021,"CAF_CC","final"),(2022,"CAF","documented_nonparticipation"),(2023,"CAF_CL","second_qualifying_round"),(2024,"CAF_CL","semi_final"),(2025,"CAF_CL","qualifying_only")]
CONTINENTAL_ABSENCES = {
    ("ZA","Orlando Pirates"): [{"season_start":2022,"source_url":"https://www.sowetan.co.za/sport/soccer/2022-08-03-pule-not-happy-about-orlando-pirates-missing-out-on-caf-competitions/"}],
    ("TR","Galatasaray"): [{"season_start":2022,"source_url":"https://www.uefa.com/uefaeuropaleague/news/024c-0e994121d925-88c848e7a5e0-1000--club-facts-galatasaray/"}],
}
PRIORITY_ABSENCES = {
    ("EN","Arsenal"): [{"season_start":2021,"source_url":'https://www.uefa.com/uefachampionsleague/news/0254-0d7cbaf0b0c8-c542e29bdd9e-1000--club-facts-arsenal/'}],
    ("IT","Juventus"): [{"season_start":2023,"source_url":'https://www.uefa.com/news-media/news/0283-1899ede31dd4-3e4a12d922fd-1000--the-cfcb-concludes-its-proceedings-against-juventus-and-/'}],
}
JUVENTUS_HISTORY = [[y,r] for y,r in zip(range(2016,2026),[1,1,1,1,4,4,7,3,4,6])]
JUVENTUS_HISTORY_SOURCE = 'https://www.statmuse.com/fc/club/juventus-franchise-266/history'
JUVENTUS_TITLES = 'https://www.uefa.com/uefachampionsleague/news/0291-1bd224644e03-93127bb6b65d-1000--juventus-vs-psv-eindhoven-facts/'

# User-confirmed TOP3 decisions, never a generic historical exception.
HEARTS_CHELSEA = {
    ("EN","Chelsea"): ([3,12,6,4,10],[2021,2022,2024,2025],True,6,
        "https://www.chelseafc.com/en/mens-trophy-cabinet-asia"),
    ("SC","Heart of Midlothian"): ([3,4,3,7,2],[2022,2023,2024],False,4,
        "https://www.uefa.com/news-media/mediaservices/informationkits/competitions/uefaconferenceleague/2023/match/2035737/"),
}
HEARTS_CHELSEA_ABSENCES = {
    ("EN","Chelsea"): [{"season_start":2023,"source_url":"https://www.chelseafc.com/en/news/article/conference-league-qualification-for-next-season-confirmed"}],
    ("SC","Heart of Midlothian"): [
        {"season_start":2021,"source_url":HEARTS_CHELSEA[("SC","Heart of Midlothian")][4]},
        {"season_start":2025,"source_url":"https://www.heartsfc.co.uk/blogs/news/heart-of-midlothian-annual-report-financial-statements"}],
}
CHELSEA_TEN_YEAR_RANKS = [[y,r] for y,r in zip(range(2016,2026),[1,5,3,4,4,3,12,6,4,10])]
CHELSEA_TEN_YEAR_SOURCE = "https://www.footballhistory.org/club/chelsea-statistics.html"

ES_DE_DATE = "2026-12-28"
ES_DE_BATCH = {
    ("ES", "Barcelona"): ("TOP1", [2,1,2,1,1], "l_0ErfuF", "t_32jSEF"),
    ("ES", "Atlético Madrid"): ("TOP2", [3,3,4,3,4], "l_0ErfuF", "t_3NIiXl"),
    ("ES", "Real Madrid"): ("TOP1", [1,2,1,2,2], "l_0ErfuF", "t_4NZcri"),
    ("DE", "RB Leipzig"): ("TOP2", [4,3,4,7,3], "l_1Isor4", "t_0oqUbb"),
    ("DE", "Bayern München"): ("TOP1", [1,1,3,1,1], "l_1Isor4", "t_1cpjqO"),
    ("DE", "Borussia Dortmund"): ("TOP2", [2,2,5,4,2], "l_1Isor4", "t_386iz1"),
}
ES_DE_ABSENCES = {("DE", "RB Leipzig"): [{"season_start": 2025, "source_url": "https://www.bundesliga.com/en/bundesliga/news/bayern-munich-host-rb-leipzig-2025-26-new-season-opening-fixture-32821"}]}

# Explicit user-approved exceptions only; no generic change to domestic recurrence.
ES_DE_EXCEPTION_REF = "user_approved_es_de_eight_exceptions_2026-12-28"
ES_DE_EXCEPTIONS = {
    ("DE", "Bayer Leverkusen"): ["TOP2",["l_1Isor4","t_2lHR8t"],[[2016,12],[2017,5],[2018,4],[2019,5],[2020,6],[2021,3],[2022,6],[2023,1],[2024,2],[2025,6]],"https://www.statmuse.com/fc/club/bayer-leverkusen-240/history",{"title":"Champion de Bundesliga 2023/24 (sans défaite).","source_url":"https://www.bundesliga.com/en/bundesliga/news/the-incredible-numbers-behind-bayer-leverkusen-s-record-breaking-start-25633"},["EL-GS","CL-GS","EL-GS","CL-LS","CL-LS"],[[2021,"UEL","round_of_16","https://www.uefa.com/uefaeuropaleague/history/seasons/2022/clubs/"],[2022,"UCL","group","https://www.uefa.com/uefachampionsleague/history/seasons/2023/clubs/"],[2023,"UEL","final","https://www.uefa.com/uefaeuropaleague/history/seasons/2024/clubs/"],[2024,"UCL","round_of_16","https://www.uefa.com/uefachampionsleague/history/seasons/2025/clubs/"],[2025,"UCL","round_of_16","https://www.uefa.com/uefachampionsleague/history/seasons/2026/clubs/"]],[]],
    ("ES", "Real Betis"): ["TOP3",["l_0ErfuF","t_0HSzvM"],[[2016,15],[2017,6],[2018,10],[2019,15],[2020,6],[2021,5],[2022,6],[2023,7],[2024,6],[2025,5]],"https://www.statmuse.com/fc/club/real-betis-155/history",{"title":"Coupe du Roi 2022.","source_url":"https://www.laliga.com/noticias/palmares-copa-del-rey"},["EL-GS","EL-GS","EL-GS","CO-PO","EL-LS"],[[2021,"UEL","round_of_16","https://www.uefa.com/uefaeuropaleague/history/seasons/2022/clubs/"],[2022,"UEL","round_of_16","https://www.uefa.com/uefaeuropaleague/history/seasons/2023/clubs/"],[2023,"UEL","group","https://www.uefa.com/uefaeuropaleague/history/seasons/2024/clubs/"],[2024,"UECL","final","https://www.uefa.com/uefaconferenceleague/history/seasons/2025/clubs/"],[2025,"UEL","quarter_finals","https://www.uefa.com/uefaeuropaleague/history/seasons/2026/clubs/"]],[]],
    ("ES", "Villarreal"): ["TOP4",["l_0ErfuF","t_4SV4jg"],[[2016,5],[2017,5],[2018,14],[2019,5],[2020,7],[2021,7],[2022,5],[2023,8],[2024,5],[2025,3]],"https://www.statmuse.com/fc/club/villarreal-162/history",{"title":"Ligue Europa 2020/21.","source_url":"https://www.uefa.com/uefaeuropaleague/news/0269-125f1aaaeb0d-c59e8a06ac14-1000--highlights-2021-final/"},["CL-GS","ECL-PO","EL-GS","—","CL-LS"],[[2021,"UCL","semi_final","https://www.uefa.com/uefachampionsleague/history/seasons/2022/clubs/"],[2022,"UECL","round_of_16","https://www.uefa.com/uefaconferenceleague/history/seasons/2023/clubs/"],[2023,"UEL","round_of_16","https://www.uefa.com/uefaeuropaleague/history/seasons/2024/clubs/"],[2025,"UCL","league_phase","https://www.uefa.com/uefachampionsleague/history/seasons/2026/clubs/"]],[{"season_start":2024,"source_url":"https://mail.kassiesa.net/uefa/history/qual2024.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2025/clubs/","https://www.uefa.com/uefaeuropaleague/history/seasons/2025/clubs/","https://www.uefa.com/uefaconferenceleague/history/seasons/2025/clubs/"]}]],
    ("ES", "Real Sociedad"): ["TOP3",["l_0ErfuF","t_1hKtUw"],[[2016,6],[2017,12],[2018,9],[2019,6],[2020,5],[2021,6],[2022,4],[2023,6],[2024,11],[2025,10]],"https://www.statmuse.com/fc/club/real-sociedad-franchise-157/history",{"title":"Coupe du Roi, éditions 2020 et 2026.","source_url":"https://www.laliga.com/noticias/palmares-copa-del-rey"},["EL-GS","EL-GS","CL-GS","EL-LS","—"],[[2021,"UEL","knockout_playoffs","https://www.uefa.com/uefaeuropaleague/history/seasons/2022/clubs/"],[2022,"UEL","round_of_16","https://www.uefa.com/uefaeuropaleague/history/seasons/2023/clubs/"],[2023,"UCL","round_of_16","https://www.uefa.com/uefachampionsleague/history/seasons/2024/clubs/"],[2024,"UEL","round_of_16","https://www.uefa.com/uefaeuropaleague/history/seasons/2025/clubs/"]],[{"season_start":2025,"source_url":"https://mail.kassiesa.net/uefa/history/qual2025.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2026/clubs/","https://www.uefa.com/uefaeuropaleague/history/seasons/2026/clubs/","https://www.uefa.com/uefaconferenceleague/history/seasons/2026/clubs/"]}]],
    ("DE", "Eintracht Frankfurt"): ["TOP3",["l_1Isor4","t_0acTGj"],[[2016,11],[2017,8],[2018,7],[2019,9],[2020,5],[2021,11],[2022,7],[2023,6],[2024,3],[2025,8]],"https://www.statmuse.com/fc/club/eintracht-frankfurt-franchise-208/history",{"title":"Ligue Europa 2021/22.","source_url":"https://www.uefa.com/uefaeuropaleague/news/0272-1486886cbecc-29a90353e67a-1000--eintracht-frankfurt-meet-the-2021-22-uefa-europa-league-wi/"},["EL-GS","CL-GS","ECL-PO","EL-LS","CL-LS"],[[2021,"UEL","final","https://www.uefa.com/uefaeuropaleague/history/seasons/2022/clubs/"],[2022,"UCL","round_of_16","https://www.uefa.com/uefachampionsleague/history/seasons/2023/clubs/"],[2023,"UECL","knockout_playoffs","https://www.uefa.com/uefaconferenceleague/history/seasons/2024/clubs/"],[2024,"UEL","quarter_finals","https://www.uefa.com/uefaeuropaleague/history/seasons/2025/clubs/"],[2025,"UCL","league_phase","https://www.uefa.com/uefachampionsleague/history/seasons/2026/clubs/"]],[]],
    ("ES", "Athletic Club"): ["TOP4",["l_0ErfuF","t_3kZPrE"],[[2016,7],[2017,16],[2018,8],[2019,11],[2020,10],[2021,8],[2022,8],[2023,5],[2024,4],[2025,12]],"https://www.statmuse.com/fc/club/atl%C3%A9tico-de-bilbao-143/history",{"title":"Coupe du Roi 2024.","source_url":"https://www.laliga.com/noticias/palmares-copa-del-rey"},["—","—","—","EL-LS","CL-LS"],[[2024,"UEL","semi_final","https://www.uefa.com/uefaeuropaleague/history/seasons/2025/clubs/"],[2025,"UCL","league_phase","https://www.uefa.com/uefachampionsleague/history/seasons/2026/clubs/"]],[{"season_start":2021,"source_url":"https://mail.kassiesa.net/uefa/history/qual2021.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2022/clubs/","https://www.uefa.com/uefaeuropaleague/history/seasons/2022/clubs/","https://www.uefa.com/uefaconferenceleague/history/seasons/2022/clubs/"]},{"season_start":2022,"source_url":"https://mail.kassiesa.net/uefa/history/qual2022.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2023/clubs/","https://www.uefa.com/uefaeuropaleague/history/seasons/2023/clubs/","https://www.uefa.com/uefaconferenceleague/history/seasons/2023/clubs/"]},{"season_start":2023,"source_url":"https://mail.kassiesa.net/uefa/history/qual2023.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2024/clubs/","https://www.uefa.com/uefaeuropaleague/history/seasons/2024/clubs/","https://www.uefa.com/uefaconferenceleague/history/seasons/2024/clubs/"]}]],
}
ES_DE_EXCEPTION_ABSENCES = {key: row[7] for key, row in ES_DE_EXCEPTIONS.items()}

FR_TWO_REF = "user_approved_fr_two_historical_review_2026-12-28"
FR_TWO = {
    ("FR", "Monaco"): ["TOP3",["l_3FJFUl","t_13gLEF"],[[2016,1],[2017,2],[2018,17],[2019,9],[2020,3],[2021,3],[2022,6],[2023,2],[2024,3],[2025,7]],"https://www.statmuse.com/fc/club/monaco-333/history",{"title":"Huit championnats de France, dont 2016/17.","source_url":"https://www.asmonaco.com/fr/club/palmares"},["CL-Q3nc","CL-Q3nc","—","CL-LS","CL-LS"],[[2021,"UCL","qualifying_only","https://www.uefa.com/uefachampionsleague/history/seasons/2022/clubs/"],[2022,"UCL","qualifying_only","https://www.uefa.com/uefachampionsleague/history/seasons/2023/clubs/"],[2024,"UCL","knockout_playoffs","https://www.uefa.com/uefachampionsleague/history/seasons/2025/clubs/"],[2025,"UCL","knockout_playoffs","https://www.uefa.com/uefachampionsleague/history/seasons/2026/clubs/"]],[{"season_start":2023,"source_url":"https://mail.kassiesa.net/uefa/history/qual2023.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2024/clubs/","https://www.uefa.com/uefaeuropaleague/history/seasons/2024/clubs/","https://www.uefa.com/uefaconferenceleague/history/seasons/2024/clubs/"]}]],
    ("FR", "Nice"): ["TOP4",["l_3FJFUl","t_0QUJ2Y"],[[2016,3],[2017,8],[2018,7],[2019,5],[2020,9],[2021,5],[2022,9],[2023,5],[2024,4],[2025,16]],"https://www.statmuse.com/fc/club/nice-345/history",{"title":"Quatre titres de champion de France (1951, 1952, 1956, 1959).","source_url":"https://www.ogcnice.com/fr/club/histoire/les-50-glorieuses.html"},["—","ECL-PO","—","EL-LS","CL-Q3nc"],[[2022,"UECL","quarter_finals","https://www.uefa.com/uefaconferenceleague/history/seasons/2023/clubs/"],[2024,"UEL","league_phase","https://www.uefa.com/uefaeuropaleague/history/seasons/2025/clubs/"],[2025,"UCL","qualifying_only","https://www.uefa.com/uefachampionsleague/history/seasons/2026/clubs/"]],[{"season_start":2021,"source_url":"https://mail.kassiesa.net/uefa/history/qual2021.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2022/clubs/","https://www.uefa.com/uefaeuropaleague/history/seasons/2022/clubs/","https://www.uefa.com/uefaconferenceleague/history/seasons/2022/clubs/"]},{"season_start":2023,"source_url":"https://mail.kassiesa.net/uefa/history/qual2023.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2024/clubs/","https://www.uefa.com/uefaeuropaleague/history/seasons/2024/clubs/","https://www.uefa.com/uefaconferenceleague/history/seasons/2024/clubs/"]}]],
}
FR_TWO_ABSENCES = {key: row[7] for key, row in FR_TWO.items()}

FR_IT_NL_REF = "user_approved_fr_it_nl_nineteen_2026-12-28"
FR_IT_NL_REVIEW = "docs/fr-it-nl-sixteen-historical-review-2026-12-28.json"
FR_IT_NL_TOPS = {
    ("FR", "Paris Saint-Germain"): ("TOP1", ["l_3FJFUl","t_41iFW3"], False, [[2016,1,2,"final"],[2017,1,1,"final"],[2018,1,1,"final"],[2019,1,1,"shortened_final"],[2020,1,2,"final"],[2021,1,1,"final"],[2022,1,1,"final"],[2023,1,1,"final"],[2024,1,1,"final"],[2025,1,1,"final"]]),
    ("FR", "Lille"): ("TOP3", ["l_3FJFUl","t_0tnX1I"], True, [[2016,1,11,"final"],[2017,1,17,"final"],[2018,1,2,"final"],[2019,1,4,"shortened_final"],[2020,1,1,"final"],[2021,1,10,"final"],[2022,1,5,"final"],[2023,1,4,"final"],[2024,1,5,"final"],[2025,1,3,"final"]]),
    ("FR", "Lyon"): ("TOP3", ["l_3FJFUl","t_0xMlRV"], True, [[2016,1,4,"final"],[2017,1,3,"final"],[2018,1,3,"final"],[2019,1,7,"shortened_final"],[2020,1,4,"final"],[2021,1,8,"final"],[2022,1,7,"final"],[2023,1,6,"final"],[2024,1,6,"final"],[2025,1,4,"final"]]),
    ("FR", "Marseille"): ("TOP2", ["l_3FJFUl","t_2s2eyG"], True, [[2016,1,5,"final"],[2017,1,4,"final"],[2018,1,5,"final"],[2019,1,2,"shortened_final"],[2020,1,5,"final"],[2021,1,2,"final"],[2022,1,3,"final"],[2023,1,8,"final"],[2024,1,2,"final"],[2025,1,5,"final"]]),
    ("FR", "Lens"): ("TOP4", ["l_3FJFUl","t_38NVJO"], True, [[2016,2,4,"final"],[2017,2,14,"final"],[2018,2,5,"final"],[2019,2,2,"shortened_final"],[2020,1,7,"final"],[2021,1,7,"final"],[2022,1,2,"final"],[2023,1,7,"final"],[2024,1,8,"final"],[2025,1,2,"final"]]),
    ("FR", "Rennes"): ("TOP4", ["l_3FJFUl","t_3Ng6PH"], True, [[2016,1,9,"final"],[2017,1,5,"final"],[2018,1,10,"final"],[2019,1,3,"shortened_final"],[2020,1,6,"final"],[2021,1,4,"final"],[2022,1,4,"final"],[2023,1,10,"final"],[2024,1,12,"final"],[2025,1,6,"final"]]),
    ("IT", "Napoli"): ("TOP2", ["l_0ALvwF","t_2toJRF"], False, [[2016,1,3,"final"],[2017,1,2,"final"],[2018,1,2,"final"],[2019,1,7,"final"],[2020,1,5,"final"],[2021,1,3,"final"],[2022,1,1,"final"],[2023,1,10,"final"],[2024,1,1,"final"],[2025,1,2,"final"]]),
    ("IT", "Lazio"): ("TOP3", ["l_0ALvwF","t_0KBH0z"], True, [[2016,1,5,"final"],[2017,1,5,"final"],[2018,1,8,"final"],[2019,1,4,"final"],[2020,1,6,"final"],[2021,1,5,"final"],[2022,1,2,"final"],[2023,1,7,"final"],[2024,1,7,"final"],[2025,1,9,"final"]]),
    ("IT", "Roma"): ("TOP3", ["l_0ALvwF","t_0RhqmW"], True, [[2016,1,2,"final"],[2017,1,3,"final"],[2018,1,6,"final"],[2019,1,5,"final"],[2020,1,7,"final"],[2021,1,6,"final"],[2022,1,6,"final"],[2023,1,6,"final"],[2024,1,5,"final"],[2025,1,3,"final"]]),
    ("IT", "Fiorentina"): ("TOP4", ["l_0ALvwF","t_3QzSiW"], True, [[2016,1,8,"final"],[2017,1,8,"final"],[2018,1,16,"final"],[2019,1,10,"final"],[2020,1,13,"final"],[2021,1,7,"final"],[2022,1,8,"final"],[2023,1,8,"final"],[2024,1,6,"final"],[2025,1,15,"final"]]),
    ("IT", "Inter"): ("TOP1", ["l_0ALvwF","t_3CPHHF"], False, [[2016,1,7,"final"],[2017,1,4,"final"],[2018,1,4,"final"],[2019,1,2,"final"],[2020,1,1,"final"],[2021,1,2,"final"],[2022,1,3,"final"],[2023,1,1,"final"],[2024,1,2,"final"],[2025,1,1,"final"]]),
    ("IT", "Milan"): ("TOP2", ["l_0ALvwF","t_1DYf1D"], True, [[2016,1,6,"final"],[2017,1,6,"final"],[2018,1,5,"final"],[2019,1,6,"final"],[2020,1,2,"final"],[2021,1,1,"final"],[2022,1,4,"final"],[2023,1,2,"final"],[2024,1,8,"final"],[2025,1,5,"final"]]),
    ("IT", "Atalanta"): ("TOP3", ["l_0ALvwF","t_0r0zEG"], True, [[2016,1,4,"final"],[2017,1,7,"final"],[2018,1,3,"final"],[2019,1,3,"final"],[2020,1,3,"final"],[2021,1,8,"final"],[2022,1,5,"final"],[2023,1,4,"final"],[2024,1,3,"final"],[2025,1,7,"final"]]),
    ("NL", "Ajax"): ("TOP1", ["l_4H43wr","t_3t08JG"], True, [[2016,1,2,"final"],[2017,1,2,"final"],[2018,1,1,"final"],[2019,1,1,"abandoned_standings"],[2020,1,1,"final"],[2021,1,1,"final"],[2022,1,3,"final"],[2023,1,5,"final"],[2024,1,2,"final"],[2025,1,5,"final"]]),
    ("NL", "AZ Alkmaar"): ("TOP3", ["l_4H43wr","t_1cDwJb"], True, [[2016,1,6,"final"],[2017,1,3,"final"],[2018,1,4,"final"],[2019,1,2,"abandoned_standings"],[2020,1,3,"final"],[2021,1,5,"final"],[2022,1,4,"final"],[2023,1,4,"final"],[2024,1,5,"final"],[2025,1,7,"final"]]),
    ("NL", "FC Twente"): ("TOP4", ["l_4H43wr","t_0Q0ym3"], True, [[2016,1,7,"final"],[2017,1,18,"final"],[2018,2,1,"final"],[2019,1,14,"abandoned_standings"],[2020,1,10,"final"],[2021,1,4,"final"],[2022,1,5,"final"],[2023,1,3,"final"],[2024,1,6,"final"],[2025,1,4,"final"]]),
}

BATCH_DATE = "2026-12-27"
UNITED_HISTORY = [[y,r] for y,r in zip(range(2016,2026),[6,2,6,3,2,6,3,8,15,3])]
UNITED_HISTORY_SOURCE = "https://fbref.com/en/squads/19538871/history/Manchester-United-Stats-and-History"
UNITED_TITLE_SOURCE = "https://www.manutd.com/en/club/history/trophy-room"
UNITED_ABSENCE = "https://www.uefa.com/uefachampionsleague/news/02a9-2182eec9c6f2-0b6ba68925e0-1000--manchester-united-in-the-2026-27-champions-league-what-are-t/"
UNITED_RANK_CORROBORATION = [
    [2021,6,"https://www.premierleague.com/en/news/4076282"],
    [2022,3,"https://www.premierleague.com/en/news/4076282"],
    [2023,8,"https://www.premierleague.com/en/news/4076282"],
    [2024,15,"https://www.premierleague.com/en/news/4322001"],
    [2025,3,"https://www.premierleague.com/en/tables/premier-league/2025-26"],
]

BATCH_ABSENCES = {
    ("BE","Genk"): [{"season_start":2022,"source_url":"https://www.uefa.com/uefaconferenceleague/news/0284-18dec670b70f-cae41f85a17c-1000--club-facts-genk/"},{"season_start":2024,"source_url":"https://www.uefa.com/uefaeuropaleague/news/029c-1e982c79daa1-597a684fc805-1000--2025-26-europa-league-meet-the-league-phase-teams/"}],
    ("CH","Lugano"): [{"season_start":2021,"source_url":"https://report.sfl.ch/report/sportlicher-rueckblick/2021-22/ybs-meisterstueck-gegen-manchester-united"}],
    ("BE","Union Saint-Gilloise"): [{"season_start":2021,"source_url":"https://fr.uefa.com/uefaeuropaleague/news/0280-17c8a07e5266-f83e6d9865fb-1000--europa-league-2023-union-saint-gilloise-leverkusen-faits-et-/"}],
}
BELGIAN_BATCH_SOURCES = [
    ["https://editorial.uefa.com/resources/0279-161fb68b3ca5-f10bf774dc62-1000/top-division_clubs_in_europe_2022-23.pdf#page=11","official_uefa"],
    ["https://www.sportsmole.co.uk/football/belgian-pro-league/2022-23/table.html","independent_secondary"],
    ["https://editorial.uefa.com/resources/0290-1bba67b46b87-fb69e389a4d7-1000/first_division_clubs_2024-25.pdf#page=11","official_uefa"],
    ["https://www.proleague.be/fr/matchs/saison-2024-2025-jupiler-pro-league-40-union-saint-gilloise-vs-kaa-gent","official_league"],
    ["https://www.proleague.be/fr/jupliler-pro-league-20252026-kalender?roundId=cd071bd9-ede4-4329-9530-d4da23dc483e","official_league"]
]

GENK_SOURCES = [
    ["https://www.zerozero.pt/equipa/genk/historico-competicoes?id_comp=15&op=titles","independent_secondary_playoff"],
    ["https://www.sportsmole.co.uk/football/belgian-pro-league/2022-23/table.html","independent_secondary"],
    BELGIAN_BATCH_SOURCES[2],
    ["https://fbref.com/en/squads/1e972a99/history/Genk-Stats-and-History","independent_secondary"],
    ["https://fbref.com/en/squads/1e972a99/history/Genk-Stats-and-History","independent_secondary"],
]

from . import south_africa_review, delegated_top_review, saudi_afc_review, china_continental_review, uae_top_review, afc_user_top3_exceptions, user_confirmed_five_review


def load(root):
    p = root / ARCHIVE
    data = json.loads(p.read_text()) if p.exists() else {}
    supplemental = root / FR_IT_NL_REVIEW
    data["fr_it_nl_review"] = json.loads(supplemental.read_text()) if supplemental.exists() else {}
    data["south_africa_review"] = south_africa_review.load(root)
    data["delegated_top_review"] = delegated_top_review.load(root)
    data["saudi_afc_review"] = saudi_afc_review.load(root)
    data["china_continental_review"] = china_continental_review.load(root)
    data["uae_top_review"] = uae_top_review.load(root)
    data["afc_user_top3_exceptions"] = afc_user_top3_exceptions.load(root)
    data["user_confirmed_five_review"] = user_confirmed_five_review.load(root)
    return data


# Three explicitly user-approved TOP1 dossiers with five independently checked UEFA seasons.
SIX_LEAGUES_TOP1_REF = "reviewed_six_leagues_three_top1_2026-12-29"
SIX_LEAGUES_TOP1 = {
    ("DK", "FC København"): ["l_49Zmno","t_4eCFHQ",[1,1,3,1,7],["ECL-Q2","CL-PO","CL-Q2","CO-Q2","CL-Q2"],[[2021,"UECL","round_of_16","https://www.uefa.com/uefaconferenceleague/history/clubs/52709/"],[2022,"UCL","group","https://www.uefa.com/uefachampionsleague/history/clubs/52709/"],[2023,"UCL","round_of_16","https://www.uefa.com/uefachampionsleague/history/clubs/52709/"],[2024,"UECL","round_of_16","https://www.uefa.com/uefaconferenceleague/history/clubs/52709/"],[2025,"UCL","league_phase","https://www.uefa.com/uefachampionsleague/history/clubs/52709/"]]],
    ("GR", "Olympiacos"): ["l_3xwVF2","t_3rpdJh",[1,3,3,1,2],["CL-Q2","CL-Q2","EL-Q3","EL-LS","CL-LS"],[[2021,"UEL","knockout_playoffs","https://www.uefa.com/uefaeuropaleague/history/clubs/2610/"],[2022,"UEL","group","https://www.uefa.com/uefaeuropaleague/history/clubs/2610/"],[2023,"UECL","final","https://www.uefa.com/uefaconferenceleague/history/clubs/2610/"],[2024,"UEL","round_of_16","https://www.uefa.com/uefaeuropaleague/history/clubs/2610/"],[2025,"UCL","knockout_playoffs","https://www.uefa.com/uefachampionsleague/history/clubs/2610--olympiacos/"]]],
    ("IL", "Maccabi Tel Aviv"): ["l_16Sq13","t_2saIo8",[3,3,1,1,3],["ECL-Q2","ECL-Q2","ECL-Q2","CL-Q2","CL-Q2"],[[2021,"UECL","knockout_playoffs","https://www.uefa.com/uefaconferenceleague/history/clubs/57477/"],[2022,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/57477/"],[2023,"UECL","round_of_16","https://www.uefa.com/uefaconferenceleague/history/clubs/57477/"],[2024,"UEL","league_phase","https://www.uefa.com/uefaeuropaleague/history/clubs/57477--maccabi-tel-aviv/"],[2025,"UEL","league_phase","https://www.uefa.com/uefaeuropaleague/history/clubs/57477--maccabi-tel-aviv/"]]],
}

SIX_LEAGUES_TOP2_REF = "reviewed_six_leagues_two_top2_2026-12-29"
SIX_LEAGUES_TOP2 = {
    ("RO", "CFR Cluj"): ["l_0kSJLz","t_11HeMJ",[1,3,2,2,3],["CL-Q1","CL-Q1","ECL-Q2","CO-Q2","EL-Q1"],[[2021,"UECL","group","https://www.uefa.com/uefaconferenceleague/history/clubs/88131--cfr-cluj/"],[2022,"UECL","knockout_playoffs","https://www.uefa.com/uefaconferenceleague/history/clubs/88131--cfr-cluj/"],[2023,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/88131--cfr-cluj/"],[2024,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/88131--cfr-cluj/"],[2025,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/88131--cfr-cluj/"]]],
    ("IL", "Hapoel Beer Sheva"): ["l_16Sq13","t_3A3W9Z",[2,2,3,2,1],["ECL-Q2","ECL-Q2","ECL-Q2","CO-Q2","EL-Q1"],[[2021,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/59340--h-beer-sheva/"],[2022,"UECL","group","https://www.uefa.com/uefaconferenceleague/history/clubs/59340--h-beer-sheva/"],[2023,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/59340--h-beer-sheva/"],[2024,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/59340--h-beer-sheva/"],[2025,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/59340--h-beer-sheva/"]]],
}

# Four specifically approved regular TOP dossiers; each has one documented absence.
SIX_LEAGUES_FOUR_REF = "reviewed_six_leagues_four_regular_2026-12-29"
SIX_LEAGUES_FOUR = {
    ("DK", "Brøndby IF"): ["TOP3","l_49Zmno","t_4Mrl3A",[4,5,2,3,4],["CL-PO","ECL-Q2",None,"CO-Q2","CO-Q2"],[[2021,"UEL","group","https://www.uefa.com/uefaeuropaleague/history/clubs/50021--brondby/"],[2022,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50021--brondby/"],[2024,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50021--brondby/"],[2025,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50021--brondby/"]],[{"season_start":2023,"source_url":"https://mail.kassiesa.net/uefa/history/qual2023.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/50021--brondby/","https://www.uefa.com/uefaeuropaleague/history/clubs/50021--brondby/","https://www.uefa.com/uefaconferenceleague/history/clubs/50021--brondby/"]}]],
    ("GR", "AEK Athens"): ["TOP2","l_3xwVF2","t_2jeqmO",[5,1,2,4,1],["ECL-Q2",None,"CL-Q3","CO-Q2","CO-Q2"],[[2021,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50129--aek-athens/"],[2023,"UEL","group","https://www.uefa.com/uefaeuropaleague/history/clubs/50129--aek-athens/"],[2024,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50129--aek-athens/"],[2025,"UECL","quarter_finals","https://www.uefa.com/uefaconferenceleague/history/clubs/50129--aek-athens/"]],[{"season_start":2022,"source_url":"https://mail.kassiesa.net/uefa/history/qual2022.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/50129--aek-athens/","https://www.uefa.com/uefaeuropaleague/history/clubs/50129--aek-athens/","https://www.uefa.com/uefaconferenceleague/history/clubs/50129--aek-athens/"]}]],
    ("GR", "Panathinaikos"): ["TOP3","l_3xwVF2","t_3ImeRW",[4,2,4,2,4],[None,"ECL-Q3","CL-Q2nc","EL-Q2","CL-Q2nc"],[[2022,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50084--panathinaikos/"],[2023,"UEL","group","https://www.uefa.com/uefaeuropaleague/history/clubs/50084--panathinaikos/"],[2024,"UECL","round_of_16","https://www.uefa.com/uefaconferenceleague/history/clubs/50084--panathinaikos/"],[2025,"UEL","round_of_16","https://www.uefa.com/uefaeuropaleague/history/clubs/50084--panathinaikos/"]],[{"season_start":2021,"source_url":"https://mail.kassiesa.net/uefa/history/qual2021.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/50084--panathinaikos/","https://www.uefa.com/uefaeuropaleague/history/clubs/50084--panathinaikos/","https://www.uefa.com/uefaconferenceleague/history/clubs/50084--panathinaikos/"]}]],
    ("RO", "Universitatea Craiova"): ["TOP3","l_0kSJLz","t_2SZyGH",[3,4,3,3,1],["ECL-Q2","ECL-Q2",None,"CO-Q2","CO-Q2"],[[2021,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/2606501--univ-craiova/"],[2022,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/2606501--univ-craiova/"],[2024,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/2606501--univ-craiova/"],[2025,"UECL","league_phase","https://www.uefa.com/uefaconferenceleague/history/clubs/2606501--univ-craiova/"]],[{"season_start":2023,"source_url":"https://mail.kassiesa.net/uefa/history/qual2023.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/2606501--univ-craiova/","https://www.uefa.com/uefaeuropaleague/history/clubs/2606501--univ-craiova/","https://www.uefa.com/uefaconferenceleague/history/clubs/2606501--univ-craiova/"]}]],
}

# Named historical exceptions approved on 28 December; no general relaxation.
DK_TWO_EXCEPTION_REF = "reviewed_denmark_two_historical_exceptions_2026-12-29"
DK_TWO_EXCEPTIONS = {
    ("DK", "AGF"): ["t_0rrO78",[[2016,11],[2017,7],[2018,8],[2019,3],[2020,4],[2021,10],[2022,3],[2023,5],[2024,6],[2025,1]],"https://superstats.dk/hold/alltime?id=13",{"title":"Champion du Danemark 2025/26.","source_url":"https://agf.dk/klubben/historie"},["ECL-Q2",None,"ECL-Q2",None,None],[[2021,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50019/"],[2023,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50019/"]],[{"season_start":2022,"source_url":"https://mail.kassiesa.net/uefa/history/qual2022.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/50019--agf/","https://www.uefa.com/uefaeuropaleague/history/clubs/50019--agf/","https://www.uefa.com/uefaconferenceleague/history/clubs/50019/"]},{"season_start":2024,"source_url":"https://mail.kassiesa.net/uefa/history/qual2024.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/50019--agf/","https://www.uefa.com/uefaeuropaleague/history/clubs/50019--agf/","https://www.uefa.com/uefaconferenceleague/history/clubs/50019/"]},{"season_start":2025,"source_url":"https://mail.kassiesa.net/uefa/history/qual2025.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/50019--agf/","https://www.uefa.com/uefaeuropaleague/history/clubs/50019--agf/","https://www.uefa.com/uefaconferenceleague/history/clubs/50019/"]}]],
    ("DK", "Nordsjælland"): ["t_4L4qT5",[[2016,5],[2017,3],[2018,6],[2019,6],[2020,5],[2021,9],[2022,2],[2023,4],[2024,5],[2025,3]],"https://superstats.dk/hold/fcn/alltime",{"title":"Champion du Danemark 2011/12.","source_url":"https://fcn.dk/klubben/historie"},[None,None,"ECL-Q3",None,None],[[2023,"UECL","group","https://www.uefa.com/uefaconferenceleague/history/clubs/79940/"]],[{"season_start":2021,"source_url":"https://mail.kassiesa.net/uefa/history/qual2021.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/79940--nordsj%C3%A6lland/","https://www.uefa.com/uefaeuropaleague/history/clubs/79940--nordsjaelland/","https://www.uefa.com/uefaconferenceleague/history/clubs/79940/"]},{"season_start":2022,"source_url":"https://mail.kassiesa.net/uefa/history/qual2022.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/79940--nordsj%C3%A6lland/","https://www.uefa.com/uefaeuropaleague/history/clubs/79940--nordsjaelland/","https://www.uefa.com/uefaconferenceleague/history/clubs/79940/"]},{"season_start":2024,"source_url":"https://mail.kassiesa.net/uefa/history/qual2024.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/79940--nordsj%C3%A6lland/","https://www.uefa.com/uefaeuropaleague/history/clubs/79940--nordsjaelland/","https://www.uefa.com/uefaconferenceleague/history/clubs/79940/"]},{"season_start":2025,"source_url":"https://mail.kassiesa.net/uefa/history/qual2025.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/79940--nordsj%C3%A6lland/","https://www.uefa.com/uefaeuropaleague/history/clubs/79940--nordsjaelland/","https://www.uefa.com/uefaconferenceleague/history/clubs/79940/"]}]],
}

# Named Turkish exceptions only. Earlier league finals cross-checked against RSSSF, recent finals TFF.
TR_THREE_EXCEPTION_REF = "reviewed_turkey_three_historical_exceptions_2026-12-29"
TR_THREE_EXCEPTIONS = {
    ("TR", "Beşiktaş"): ["TOP3","t_0QAIlC",[[2016,1],[2017,4],[2018,3],[2019,3],[2020,1],[2021,6],[2022,3],[2023,6],[2024,4],[2025,4]],["https://www.rsssf.org/tablest/tur2017.html","https://www.rsssf.org/tablest/tur2018.html","https://www.rsssf.org/tablest/tur2019.html","https://www.rsssf.org/tablest/tur2020.html","https://www.rsssf.org/tablest/tur2021.html","https://www.tff.org/Resources/TFF/Auto/f11601a22ab2474299d6ac51e36a69df.pdf","https://www.tff.org/Resources/TFF/Auto/1fbbce6a89c1444abeddf2066d5853b2.pdf","https://www.tff.org/Resources/TFF/Auto/c8702e24d1614305b478ded543786b5c.pdf","https://www.tff.org/Resources/TFF/Auto/9b87492fa64742839861615e03e53fa1.pdf","https://www.tff.org/Resources/TFF/Auto/c2b73a098e3949c5bb776968eea6f931.pdf"],{"title":"Champion de Turquie 2020/21.","source_url":"https://www.rsssf.org/tablest/tur2021.html"},["CL-GS",None,"ECL-Q2","EL-PO","EL-Q2"],[[2021,"UCL","group","https://www.uefa.com/uefachampionsleague/history/clubs/50157/"],[2023,"UECL","group","https://www.uefa.com/uefaconferenceleague/history/clubs/50157/"],[2024,"UEL","league_phase","https://www.uefa.com/uefaeuropaleague/history/clubs/50157/"],[2025,"UEL","qualifying_only","https://www.uefa.com/uefaeuropaleague/history/clubs/50157/"]],[{"season_start":2022,"source_url":"https://mail.kassiesa.net/uefa/history/qual2022.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/50157/","https://www.uefa.com/uefaeuropaleague/history/clubs/50157/","https://www.uefa.com/uefaconferenceleague/history/clubs/50157/"]}]],
    ("TR", "Başakşehir"): ["TOP4","t_0vXWmF",[[2016,2],[2017,3],[2018,2],[2019,1],[2020,12],[2021,4],[2022,5],[2023,4],[2024,5],[2025,5]],["https://www.rsssf.org/tablest/tur2017.html","https://www.rsssf.org/tablest/tur2018.html","https://www.rsssf.org/tablest/tur2019.html","https://www.rsssf.org/tablest/tur2020.html","https://www.rsssf.org/tablest/tur2021.html","https://www.tff.org/Resources/TFF/Auto/f11601a22ab2474299d6ac51e36a69df.pdf","https://www.tff.org/Resources/TFF/Auto/1fbbce6a89c1444abeddf2066d5853b2.pdf","https://www.tff.org/Resources/TFF/Auto/c8702e24d1614305b478ded543786b5c.pdf","https://www.tff.org/Resources/TFF/Auto/9b87492fa64742839861615e03e53fa1.pdf","https://www.tff.org/Resources/TFF/Auto/c2b73a098e3949c5bb776968eea6f931.pdf"],{"title":"Champion de Turquie 2019/20.","source_url":"https://www.uefa.com/uefaconferenceleague/news/0278-15f65ed55b56-5b49e041c82b-1000--istanbul-basaksehir-facts/"},[None,"ECL-Q2",None,"CO-Q2","CO-Q2"],[[2022,"UECL","round_of_16","https://www.uefa.com/uefaconferenceleague/history/clubs/2600288--istanbul-basaksehir/"],[2024,"UECL","league_phase","https://www.uefa.com/uefaconferenceleague/history/clubs/2600288--istanbul-basaksehir/"],[2025,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/2600288--istanbul-basaksehir/"]],[{"season_start":2021,"source_url":"https://mail.kassiesa.net/uefa/history/qual2021.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/2600288/","https://www.uefa.com/uefaeuropaleague/history/clubs/2600288/","https://www.uefa.com/uefaconferenceleague/history/clubs/2600288--istanbul-basaksehir/"]},{"season_start":2023,"source_url":"https://mail.kassiesa.net/uefa/history/qual2023.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/2600288/","https://www.uefa.com/uefaeuropaleague/history/clubs/2600288/","https://www.uefa.com/uefaconferenceleague/history/clubs/2600288--istanbul-basaksehir/"]}]],
    ("TR", "Trabzonspor"): ["TOP3","t_3DwdkH",[[2016,6],[2017,5],[2018,4],[2019,2],[2020,4],[2021,1],[2022,6],[2023,3],[2024,7],[2025,3]],["https://www.rsssf.org/tablest/tur2017.html","https://www.rsssf.org/tablest/tur2018.html","https://www.rsssf.org/tablest/tur2019.html","https://www.rsssf.org/tablest/tur2020.html","https://www.rsssf.org/tablest/tur2021.html","https://www.tff.org/Resources/TFF/Auto/f11601a22ab2474299d6ac51e36a69df.pdf","https://www.tff.org/Resources/TFF/Auto/1fbbce6a89c1444abeddf2066d5853b2.pdf","https://www.tff.org/Resources/TFF/Auto/c8702e24d1614305b478ded543786b5c.pdf","https://www.tff.org/Resources/TFF/Auto/9b87492fa64742839861615e03e53fa1.pdf","https://www.tff.org/Resources/TFF/Auto/c2b73a098e3949c5bb776968eea6f931.pdf"],{"title":"Champion de Turquie 2021/22.","source_url":"https://www.uefa.com/uefaconferenceleague/news/027c-16df68226612-6b0b14213fbc-1000--club-facts-trabzonspor/"},["ECL-Q3","CL-PO",None,"EL-Q2",None],[[2021,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/52731--trabzonspor/"],[2022,"UEL","group","https://www.uefa.com/uefaeuropaleague/history/clubs/52731/"],[2024,"UEL","qualifying_only","https://www.uefa.com/uefaeuropaleague/history/clubs/52731/"]],[{"season_start":2023,"source_url":"https://mail.kassiesa.net/uefa/history/qual2023.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/52731/","https://www.uefa.com/uefaeuropaleague/history/clubs/52731/","https://www.uefa.com/uefaconferenceleague/history/clubs/52731--trabzonspor/"]},{"season_start":2025,"source_url":"https://mail.kassiesa.net/uefa/history/qual2025.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/52731/","https://www.uefa.com/uefaeuropaleague/history/clubs/52731/","https://www.uefa.com/uefaconferenceleague/history/clubs/52731--trabzonspor/"]}]],
}

# Named historical exceptions. Aris played in D2 in 2016/17 and 2017/18.
GR_IL_TWO_EXCEPTION_REF = "reviewed_greece_israel_two_historical_exceptions_2026-12-29"
GR_IL_TWO_EXCEPTIONS = {
    ("GR", "Aris Thessaloniki"): ["l_3xwVF2","t_48GNlO",[{"season_start":2016,"division":2,"rank":3,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2017.html"},{"season_start":2017,"division":2,"rank":2,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2018.html"},{"season_start":2018,"division":1,"rank":5,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2019.html"},{"season_start":2019,"division":1,"rank":5,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2020.html"},{"season_start":2020,"division":1,"rank":3,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2021.html"},{"season_start":2021,"division":1,"rank":3,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2022.html"},{"season_start":2022,"division":1,"rank":5,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2023.html"},{"season_start":2023,"division":1,"rank":5,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2024.html"},{"season_start":2024,"division":1,"rank":5,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2025.html"},{"season_start":2025,"division":1,"rank":5,"status":"final","source_url":"https://www.rsssf.org/tablesg/grk2026.html"}],{"title":"3 titres de champion de Grèce : 1928, 1932, 1946.","source_url":"https://www.arisfc.gr/gr/magazines/MP90.pdf#page=5"},["ECL-Q2","ECL-Q2","ECL-Q2",None,"CO-Q2"],[[2021,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/52949--aris-thessaloniki/"],[2022,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/52949--aris-thessaloniki/"],[2023,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/52949--aris-thessaloniki/"],[2025,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/52949--aris-thessaloniki/"]],[{"season_start":2024,"source_url":"https://mail.kassiesa.net/uefa/history/qual2024.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/seasons/2025/clubs/","https://www.uefa.com/uefaeuropaleague/history/clubs/52949/","https://www.uefa.com/uefaconferenceleague/history/clubs/52949--aris-thessaloniki/"]}]],
    ("IL", "Beitar Jerusalem"): ["l_16Sq13","t_2W4Cwa",[{"season_start":2016,"division":1,"rank":3,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2017.html"},{"season_start":2017,"division":1,"rank":3,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2018.html"},{"season_start":2018,"division":1,"rank":7,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2019.html"},{"season_start":2019,"division":1,"rank":3,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2020.html"},{"season_start":2020,"division":1,"rank":10,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2021.html"},{"season_start":2021,"division":1,"rank":10,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2022.html"},{"season_start":2022,"division":1,"rank":8,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2023.html"},{"season_start":2023,"division":1,"rank":11,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2024.html"},{"season_start":2024,"division":1,"rank":4,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2025.html"},{"season_start":2025,"division":1,"rank":2,"status":"final","source_url":"https://www.rsssf.org/tablesi/isra2026.html"}],{"title":"Champions d'Israël 1996/97 et 1997/98.","source_url":"https://www.beitarfc.co.il/news/96-97-98/"},[None,None,"ECL-Q2",None,"CO-Q2"],[[2023,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/59034--beitar-jerusalem/"],[2025,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/59034--beitar-jerusalem/"]],[{"season_start":2021,"source_url":"https://mail.kassiesa.net/uefa/history/qual2021.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/59034--beitar/","https://www.uefa.com/uefaeuropaleague/history/clubs/59034/","https://www.uefa.com/uefaconferenceleague/history/clubs/59034--beitar-jerusalem/"]},{"season_start":2022,"source_url":"https://mail.kassiesa.net/uefa/history/qual2022.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/59034--beitar/","https://www.uefa.com/uefaeuropaleague/history/clubs/59034/","https://www.uefa.com/uefaconferenceleague/history/clubs/59034--beitar-jerusalem/"]},{"season_start":2024,"source_url":"https://mail.kassiesa.net/uefa/history/qual2024.html","official_competition_sources":["https://www.uefa.com/uefachampionsleague/history/clubs/59034--beitar/","https://www.uefa.com/uefaeuropaleague/history/clubs/59034/","https://www.uefa.com/uefaconferenceleague/history/clubs/59034--beitar-jerusalem/"]}]],
}

# Exact user-approved historical exceptions. The 2016/17 LASK rank is D2.
AT_THREE_REF = "reviewed_austria_three_historical_exceptions_2026-12-31"
AT_THREE = {
    "Austria Wien": ("TOP4", "t_1AVPg7", [2,7,4,7,8,3,5,8,3,4], ["ECL-Q2","EL-PO","ECL-Q2","CO-Q2","CO-Q2"],
        [[2021,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50110/"],[2022,"UECL","group","https://www.uefa.com/uefaconferenceleague/history/clubs/50110/"],[2023,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50110/"],[2024,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50110/"],[2025,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50110/"]], [], {"titles":24,"through_year":2021,"source_url":"https://www.uefa.com/uefaconferenceleague/news/0278-15f6116adc2c-a16bcb798ad8-1000--austria-wien-facts/"}, [[2021,5,5,23.9],[2022,5,5,25.08],[2023,6,6,22.93],[2024,6,6,24.53],[2025,6,6,31.88]]),
    "Rapid Wien": ("TOP3", "t_3A58ap", [5,3,7,2,2,5,4,4,5,5], ["CL-Q2nc","ECL-Q2","ECL-Q3","EL-Q2","CO-Q2"],
        [[2021,"UECL","knockout_playoffs","https://www.uefa.com/uefaconferenceleague/history/clubs/50042--rapid-wien/"],[2022,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50042--rapid-wien/"],[2023,"UECL","qualifying_only","https://www.uefa.com/uefaconferenceleague/history/clubs/50042--rapid-wien/"],[2024,"UECL","quarter_finals","https://www.uefa.com/uefaconferenceleague/history/clubs/50042--rapid-wien/"],[2025,"UECL","league_phase","https://www.uefa.com/uefaconferenceleague/history/clubs/50042--rapid-wien/"]], [], {"titles":32,"through_year":2021,"source_url":"https://www.uefa.com/uefaconferenceleague/news/0277-158ca3fa7567-2f20deec5171-1000--club-facts-rapid-wien/"}, [[2021,2,2,45.28],[2022,4,4,34.1],[2023,4,4,37.38],[2024,3,3,50.8],[2025,2,2,88.2]]),
    "LASK": ("TOP3", "t_1ta56l", [1,4,2,4,4,8,3,3,7,1], ["ECL-Q3",None,"EL-PO","EL-PO",None],
        [[2021,"UECL","round_of_16","https://www.uefa.com/uefaconferenceleague/history/clubs/63405--lask/"],[2023,"UEL","group","https://www.uefa.com/uefaeuropaleague/history/clubs/63405--lask/"],[2024,"UECL","league_phase","https://www.uefa.com/uefaconferenceleague/history/clubs/63405--lask/"]], [{"season_start":2022,"source_url":"https://www.uefa.com/uefaeuropaleague/news/0254-0e99d1927920-f37ee8bf2534-1000--club-facts-lask/"},{"season_start":2025,"source_url":"https://www.lask.at/de/m/news/lask-scheitert-im-europacup-play-off"}], {"titles":2,"through_year":2026,"source_url":"https://www.lask.at/de/m/club"}, [[2021,4,4,30.8],[2022,3,3,40.78],[2023,3,3,47.85],[2024,4,4,37.35],[2025,4,4,49.63]]),
}

def verify(d, registry, cutoff):
    """Only explicit reviewed snapshots, never derive a level from ranks alone."""
    if registry.get("schema") != SCHEMA or d["division"] != 1:
        return None
    decision = d.get("recorded_decision")
    if decision and decision.get("decision_reference") == user_confirmed_five_review.REF:
        return user_confirmed_five_review.verify(d, registry.get("user_confirmed_five_review", {}), cutoff, top=True)
    if decision and decision.get("decision_reference") == afc_user_top3_exceptions.REF:
        return afc_user_top3_exceptions.verify(d, registry.get("afc_user_top3_exceptions", {}), cutoff)
    if decision and decision.get("decision_reference") in (uae_top_review.WASL_REF,uae_top_review.USER_TOP3_REF):
        return uae_top_review.verify_user_review(d, registry.get("uae_top_review", {}), cutoff)
    if decision and decision.get("decision_reference") == south_africa_review.REF:
        return south_africa_review.verify(d, registry.get("south_africa_review", {}), cutoff, top=True)
    if not d.get("user_approved_level"):
        if d["country"] == "AE":
            return uae_top_review.verify(d, registry.get("uae_top_review", {}), cutoff)
        if d["country"] == "CN":
            return china_continental_review.verify(d, registry.get("china_continental_review", {}), cutoff, top=True)
        if d["country"] == "SA":
            return saudi_afc_review.verify(d, registry.get("saudi_afc_review", {}), cutoff)
        return delegated_top_review.verify(d, registry.get("delegated_top_review", {}), cutoff)
    if not decision:
        return None
    matches = [r for r in registry.get("clubs", []) if
               (r.get("country"), r.get("division"), r.get("club")) ==
               (d["country"], d["division"], decision["club"])]
    if len(matches) != 1:
        return None
    r = matches[0]
    from .structural_dossiers_v3 import valid_date
    reviewed = r.get("review_date")
    years = d["expected_seasons"]
    if (not valid_date(reviewed) or reviewed > cutoff or r.get("seasons") != years
            or r.get("level") != d["user_approved_level"] or not d["final_rank_market_review_ready"]):
        return None
    if r.get("review_basis") == "user_approved_united_historical_exception":
        # Explicit user decision 22 December; not a new inference or generic
        # exception for other clubs. Recent recurrence does not meet 4/5.
        if (d["country"],decision["club"],r["level"])!=("EN","Manchester United","TOP2"):
            return None
        actual=sorted([v["season"],v["rank"]] for v in
            d["official_final_observations"]+d["secondary_final_observations"] if v["season"] in years)
        q=d.get("european_qualification_coverage",[])
        if (reviewed!=BATCH_DATE or years!=list(range(2021,2026))
                or actual!=UNITED_HISTORY[-5:]
                or r.get("rank_corroboration")!=UNITED_RANK_CORROBORATION
                or r.get("ten_year_ranks")!=UNITED_HISTORY
                or r.get("ten_year_rank_source")!=UNITED_HISTORY_SOURCE
                or r.get("historical_title_evidence")!={"titles":20,"source_url":UNITED_TITLE_SOURCE}
                or r.get("documented_nonparticipation")!=[{"season_start":2025,"source_url":UNITED_ABSENCE}]
                or [v["season_start"] for v in q]!=years
                or [v["season_start"] for v in q if v["listed_qualified"]]!=[2021,2022,2023,2024]):
            return None
    elif r.get("review_basis") == "corroborated_five_year_ranks":
        # Explicit approval, exact cross-source review, not a generic bypass
        # of official standings for future clubs.
        if (d["country"], decision["club"], r["level"]) != ("BE","Anderlecht","TOP3"):
            return None
        actual = [[v["season"],v["rank"]] for v in d["secondary_final_observations"]]
        if (not d["secondary_final_recurrence"] or r.get("rank_corroboration") != ANDERLECHT_RANKS
                or actual != [v[:2] for v in ANDERLECHT_RANKS]
                or r.get("historical_title_evidence") != {"titles":34,"source_url":ANDERLECHT_TITLES}
                or d["secondary_final_recurrence"]["top_four"] != 4):
            return None
        qualifications=d.get("european_qualification_coverage",[])
        if ([v["season_start"] for v in qualifications] != years or
            [v["season_start"] for v in qualifications if v["listed_qualified"]] != [2021,2022,2024,2025]):
            return None
    elif r.get("review_basis") == "user_approved_batch_2026_12_27":
        key = (d["country"], decision["club"])
        approved = BATCH.get(key)
        if (not approved or reviewed != BATCH_DATE or
                decision.get("decision_date") != BATCH_DATE or
                decision.get("decision_reference") != ("user_approved_genk_exception_2026-12-27" if key==("BE","Genk") else "user_approved_batch_2026-12-27")
                or approved[0] != r["level"]):
            return None
        expected = [[y, rank] for y, rank in zip(years, approved[1])]
        belgian = d["country"] == "BE"
        source = "secondary" if belgian else "official"
        actual = [[v["season"], v["rank"]] for v in d[f"{source}_final_observations"]
                  if v["season"] in years]
        if (not d[f"{source}_final_recurrence"] or actual != expected
                or r.get("five_year_ranks") != expected):
            return None
        if belgian and r.get("rank_corroboration") != [
            pair + src for pair, src in zip(expected,GENK_SOURCES if key==("BE","Genk") else BELGIAN_BATCH_SOURCES)
        ]:
            return None
        waived = key in {("PT","Porto"),("PT","Benfica")}
        if r.get("additional_historical_review_waived_by_user",False) != waived:
            return None
        q = d.get("european_qualification_coverage",[])
        if ([v["season_start"] for v in q] != years or
            [v["season_start"] for v in q if v["listed_qualified"]] != r.get("europe_participation_years")):
            return None
        if r.get("documented_nonparticipation",[]) != BATCH_ABSENCES.get(key,[]):
            return None
    elif r.get("review_basis") == "user_approved_priority_seven_2026_12_27":
        key = (d["country"], decision["club"])
        approved = PRIORITY_SEVEN.get(key)
        if (not approved or reviewed != BATCH_DATE or years != list(range(2021,2026))
                or (decision.get("reconfirmed_on") if key == ("IT","Juventus") else decision.get("decision_date")) != BATCH_DATE
                or decision.get("decision_reference") != "user_approved_priority_seven_2026-12-27"
                or approved[0] != r["level"]):
            return None
        actual = sorted([v["season"],v["rank"]] for v in
            d["official_final_observations"] + d["secondary_final_observations"] if v["season"] in years)
        expected = [[y,rank] for y,rank in zip(years,approved[1])]
        if actual != expected or r.get("five_year_ranks") != expected:
            return None
        exception = key == ("IT","Juventus")
        if r.get("historical_exception",False) != exception:
            return None
        if exception:
            if (r.get("ten_year_ranks") != JUVENTUS_HISTORY
                    or r.get("ten_year_rank_source") != JUVENTUS_HISTORY_SOURCE
                    or r.get("historical_title_evidence") != {"consecutive_titles":9,"source_url":JUVENTUS_TITLES}):
                return None
        elif sum(rank <= 4 for _,rank in expected) < 4:
            return None
        q = d.get("european_qualification_coverage",[])
        absences = PRIORITY_ABSENCES.get(key,[])
        participation = [y for y in years if y not in {v["season_start"] for v in absences}]
        if ([v["season_start"] for v in q] != years
                or [v["season_start"] for v in q if v["listed_qualified"]] != participation
                or r.get("europe_participation_years") != participation
                or r.get("documented_nonparticipation",[]) != absences):
            return None
    elif r.get("review_basis") == "user_approved_liverpool_2026_12_27":
        # Explicit historical exception; no general weakening of 4/5.
        history = [[y, v] for y, v in zip(range(2016, 2026), [4,4,2,1,3,2,5,3,1,5])]
        actual = sorted([v["season"], v["rank"]] for v in
            d["official_final_observations"] + d["secondary_final_observations"] if v["season"] in years)
        q = d["european_qualification_coverage"]
        if ((d["country"], decision["club"], r["level"]) != ("EN", "Liverpool", "TOP2")
                or reviewed != BATCH_DATE or decision.get("decision_date") != BATCH_DATE
                or decision.get("decision_reference") != "user_approved_english_four_2026-12-27"
                or decision.get("historical_exception") is not True or r.get("historical_exception") is not True
                or years != list(range(2021, 2026)) or not d.get("continuous_d1_five_seasons")
                or actual != history[-5:] or r.get("five_year_ranks") != history[-5:]
                or r.get("ten_year_ranks") != history
                or r.get("ten_year_rank_source") != "https://www.footballhistory.org/club/liverpool-statistics.html"
                or r.get("historical_title_evidence") != {"title_seasons":[2019,2024],"source_url":"https://www.premierleague.com/en/premier-league-explained"}
                or [(v["season_start"],v["entry_stage"]) for v in q] != list(zip(years,["CL-GS","CL-GS","EL-GS","CL-LS","CL-LS"]))
                or [v["season_start"] for v in q if v["listed_qualified"]] != years
                or r.get("europe_participation_years") != years or r.get("documented_nonparticipation") != []):
            return None
        campaigns = sorted((v["season_start"], v["competition"], v["status"], v["source_url"])
            for v in d["sporting_context_observations"] if v["competition"] in ("UCL","UEL","UECL"))
        ucl = "https://www.uefa.com/uefachampionsleague/history/clubs/7889--liverpool/"
        uel = "https://www.uefa.com/uefaeuropaleague/history/clubs/7889--liverpool/"
        if campaigns != [(2021,"UCL","final",ucl),(2022,"UCL","round_of_16",ucl),(2023,"UEL","quarter_finals",uel),
                        (2024,"UCL","round_of_16",ucl),(2025,"UCL","quarter_finals",ucl)]:
            return None
    elif r.get("review_basis") == "user_approved_hearts_chelsea_2026_12_27":
        key=(d["country"],decision["club"])
        approved=HEARTS_CHELSEA.get(key)
        if (not approved or reviewed!=BATCH_DATE or years!=list(range(2021,2026))
                or decision.get("decision_date")!=BATCH_DATE
                or decision.get("decision_reference")!="user_approved_hearts_chelsea_2026-12-27"
                or r["level"]!="TOP3" or not d.get("continuous_d1_five_seasons")):
            return None
        ranks,participation,exception,titles,title_source=approved
        expected=[[y,v] for y,v in zip(years,ranks)]
        actual=sorted([v["season"],v["rank"]] for v in d["official_final_observations"]+d["secondary_final_observations"] if v["season"] in years)
        q=d.get("european_qualification_coverage",[])
        if (actual!=expected or r.get("five_year_ranks")!=expected
                or r.get("historical_exception") is not exception or decision.get("historical_exception") is not exception
                or r.get("historical_title_evidence")!={"titles":titles,"source_url":title_source}
                or [v["season_start"] for v in q]!=years
                or [v["season_start"] for v in q if v["listed_qualified"]]!=participation
                or r.get("europe_participation_years")!=participation
                or r.get("documented_nonparticipation")!=HEARTS_CHELSEA_ABSENCES[key]):
            return None
        if exception:
            if (r.get("ten_year_ranks")!=CHELSEA_TEN_YEAR_RANKS
                    or r.get("ten_year_rank_source")!=CHELSEA_TEN_YEAR_SOURCE
                    or CHELSEA_TEN_YEAR_RANKS[-5:]!=expected):
                return None
        elif sum(v<=4 for v in ranks)<4:
            return None
    elif r.get("review_basis") == "user_approved_continental_seven_2026_12_27":
        key = (d["country"], decision["club"])
        approved = CONTINENTAL_SEVEN.get(key)
        if (key not in CONTINENTAL_CERTIFIABLE or not approved or reviewed != BATCH_DATE
                or years != list(range(2021,2026)) or decision.get("decision_date") != BATCH_DATE
                or decision.get("decision_reference") != "user_approved_continental_seven_2026-12-27"
                or approved[0] != r["level"] or not d.get("continuous_d1_five_seasons")):
            return None
        actual = sorted([v["season"],v["rank"]] for v in
            d["official_final_observations"] + d["secondary_final_observations"] if v["season"] in years)
        expected = [[y,rank] for y,rank in zip(years,approved[1])]
        if actual != expected or r.get("five_year_ranks") != expected or sum(rank <= 4 for _,rank in expected) < 4:
            return None
        q = d.get("european_qualification_coverage",[])
        absences = CONTINENTAL_ABSENCES.get(key,[])
        participation = [y for y in years if y not in {v["season_start"] for v in absences}]
        if key == ("ZA","Orlando Pirates"):
            # CAF campaigns are independent of UEFA; never treat them as European qualification.
            caf = [v for v in d["sporting_context_observations"] if v["competition"] in ("CAF","CAF_CL","CAF_CC")]
            statuses = sorted((v["season_start"],v["competition"],v["status"]) for v in caf)
            if (q or statuses != CAF_ORLANDO_CAMPAIGNS
                    or r.get("continental_participation_years") != participation
                    or r.get("europe_participation_years",[]) != []
                    or r.get("documented_nonparticipation",[]) != absences
                    or [dict(season_start=v["season_start"],source_url=v["source_url"]) for v in caf if v["status"]=="documented_nonparticipation"] != absences):
                return None
        elif ([v["season_start"] for v in q] != years
                or [v["season_start"] for v in q if v["listed_qualified"]] != participation
                or r.get("europe_participation_years") != participation
                or r.get("documented_nonparticipation",[]) != absences):
            return None
    elif r.get("review_basis") == "user_approved_es_de_fourteen_2026-12-28":
        key = (d["country"], decision["club"])
        approved = ES_DE_BATCH.get(key)
        if (not approved or reviewed != ES_DE_DATE or decision.get("decision_date") != ES_DE_DATE
                or decision.get("decision_reference") != "user_approved_es_de_fourteen_2026-12-28"
                or r["level"] != approved[0] or years != list(range(2021, 2026))
                or (r.get("provider_league_id"), r.get("provider_team_id")) != approved[2:]
                or (decision.get("league_id"), decision.get("team_id")) != approved[2:]
                or decision.get("season") != "2026/2027" or not d.get("continuous_d1_five_seasons")):
            return None
        expected = [[y, rank] for y, rank in zip(years, approved[1])]
        actual = [[v["season"], v["rank"]] for v in d["official_final_observations"] if v["season"] in years]
        if (actual != expected or r.get("five_year_ranks") != expected
                or sum(rank <= 4 for _, rank in expected) < 4):
            return None
        absences = ES_DE_ABSENCES.get(key, [])
        participation = [y for y in years if y not in {v["season_start"] for v in absences}]
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [v["season_start"] for v in q if v["listed_qualified"]] != participation
                or any(not v["entry_stage"].startswith("CL-") for v in q if v["listed_qualified"])
                or r.get("europe_participation_years") != participation
                or r.get("documented_nonparticipation", []) != absences):
            return None
        markets = [v for v in d["season_market_comparisons"] if v["effective_date"] is None]
        if len(markets) != 5 or any(not v["historical_roster_matches_archive"] or not 1 <= v["rank_min"] <= v["rank_max"] <= 4 for v in markets):
            return None
        campaigns = [v for v in d["sporting_context_observations"] if v["competition"] == "UCL"]
        if (sorted(v["season_start"] for v in campaigns) != participation
                or any(v["source_url"] != f'https://www.uefa.com/uefachampionsleague/history/seasons/{v["season_start"]+1}/clubs/'
                    or v["status"] not in ("final", "semi_final", "quarter_finals", "round_of_16", "group", "league_phase", "knockout_playoffs")
                    for v in campaigns)):
            return None
    elif r.get("review_basis") == ES_DE_EXCEPTION_REF:
        key = (d["country"], decision["club"])
        approved = ES_DE_EXCEPTIONS.get(key)
        if not approved:
            return None
        level, ids, history, history_source, title, entries, campaigns, absences = approved
        if (reviewed != ES_DE_DATE or years != list(range(2021, 2026))
                or decision.get("decision_date") != ES_DE_DATE
                or decision.get("decision_reference") != ES_DE_EXCEPTION_REF
                or decision.get("historical_exception") is not True
                or r.get("historical_exception") is not True or r["level"] != level
                or [r.get("provider_league_id"), r.get("provider_team_id")] != ids
                or [decision.get("league_id"), decision.get("team_id")] != ids
                or decision.get("season") != "2026/2027" or not d.get("continuous_d1_five_seasons")):
            return None
        actual = [[v["season"], v["rank"]] for v in d["official_final_observations"] if v["season"] in years]
        if (actual != history[-5:] or r.get("five_year_ranks") != history[-5:]
                or r.get("ten_year_ranks") != history or r.get("ten_year_rank_source") != history_source
                or r.get("historical_title_evidence") != title):
            return None
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [(v.get("entry_stage") if v["listed_qualified"] else "—") for v in q] != entries
                or r.get("europe_participation_years") != [v[0] for v in campaigns]
                or r.get("documented_nonparticipation") != absences):
            return None
        evidence = [[v["season_start"], v["competition"], v["status"], v["source_url"]]
                    for v in d["sporting_context_observations"]
                    if v["competition"] in ("UCL", "UEL", "UECL")]
        if sorted(evidence) != sorted(campaigns):
            return None
    elif r.get("review_basis") == FR_TWO_REF:
        key = (d["country"], decision["club"])
        approved = FR_TWO.get(key)
        if not approved:
            return None
        level, ids, history, history_source, title, entries, campaigns, absences = approved
        if (reviewed != ES_DE_DATE or years != list(range(2021, 2026))
                or decision.get("decision_date") != "2026-12-27"
                or decision.get("decision_reference") != "user_expert_batch_eight_2026-12-27"
                or r.get("historical_exception") is not True or r["level"] != level
                or [r.get("provider_league_id"), r.get("provider_team_id")] != ids
                or [decision.get("league_id"), decision.get("team_id")] != ids
                or decision.get("season") != "2026/2027" or not d.get("continuous_d1_five_seasons")):
            return None
        actual = [[v["season"], v["rank"]] for v in d["secondary_final_observations"] if v["season"] in years]
        if (actual != history[-5:] or r.get("five_year_ranks") != history[-5:]
                or r.get("ten_year_ranks") != history or r.get("ten_year_rank_source") != history_source
                or r.get("historical_title_evidence") != title):
            return None
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [(v.get("entry_stage") if v["listed_qualified"] else "—") for v in q] != entries
                or r.get("europe_participation_years") != [v[0] for v in campaigns]
                or r.get("documented_nonparticipation") != absences):
            return None
        evidence = [[v["season_start"], v["competition"], v["status"], v["source_url"]]
                    for v in d["sporting_context_observations"]
                    if v["competition"] in ("UCL", "UEL", "UECL")]
        if sorted(evidence) != sorted(campaigns):
            return None
    elif r.get("review_basis") == FR_IT_NL_REF:
        key = (d["country"], decision["club"])
        approved = FR_IT_NL_TOPS.get(key)
        review = registry.get("fr_it_nl_review", {})
        if (not approved or review.get("schema") != "academy-ten-season-club-review-v1"
                or review.get("review_date") != ES_DE_DATE or review.get("activation") is not False):
            return None
        reviewed_rows = [v for v in review.get("clubs", []) if (v.get("country"), v.get("club")) == key]
        if len(reviewed_rows) != 1:
            return None
        h = reviewed_rows[0]
        level, ids, exception, ranks = approved
        if (reviewed != ES_DE_DATE or years != list(range(2021, 2026))
                or decision.get("decision_date") != ES_DE_DATE or decision.get("decision_reference") != FR_IT_NL_REF
                or h.get("decision_reference") != FR_IT_NL_REF or h.get("classification") != level
                or h.get("historical_exception") is not exception or r.get("historical_exception") is not exception
                or decision.get("historical_exception") is not exception or r["level"] != level
                or [r.get("provider_league_id"), r.get("provider_team_id")] != ids
                or [decision.get("league_id"), decision.get("team_id")] != ids
                or decision.get("season") != "2026/2027" or not d.get("continuous_d1_five_seasons")):
            return None
        history = h.get("history", [])
        if ([[v.get("season_start"), v.get("division"), v.get("rank"), v.get("status")] for v in history] != ranks
                or r.get("ten_year_divisional_history") != history
                or any(not isinstance(v.get("source_url"), str) or not v["source_url"].startswith("https://") for v in history)
                or r.get("historical_title_evidence") != h.get("title")):
            return None
        expected = [[y, rank] for y, div, rank, status in ranks[-5:] if div == 1 and status == "final"]
        actual = [[v["season"], v["rank"]] for v in d["secondary_final_observations"] if v["season"] in years]
        if (actual != expected or r.get("five_year_ranks") != expected
                or exception != (sum(rank <= 4 for _, rank in expected) < 4)):
            return None
        campaigns, absences = h.get("official_campaigns", []), h.get("documented_nonparticipation", [])
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [(v.get("entry_stage") if v["listed_qualified"] else "—") for v in q] != h.get("initial_competition_entries")
                or r.get("europe_participation_years") != [v[0] for v in campaigns]
                or r.get("documented_nonparticipation") != absences):
            return None
        evidence = [[v["season_start"], v["competition"], v["status"], v["source_url"]]
                    for v in d["sporting_context_observations"]
                    if v["competition"] in ("UCL", "UEL", "UECL")]
        if sorted(evidence) != sorted(campaigns):
            return None
    elif r.get("review_basis") in (SIX_LEAGUES_TOP1_REF, SIX_LEAGUES_TOP2_REF):
        key = (d["country"], decision["club"])
        is_top1 = r.get("review_basis") == SIX_LEAGUES_TOP1_REF
        approved = (SIX_LEAGUES_TOP1 if is_top1 else SIX_LEAGUES_TOP2).get(key)
        expected_level = "TOP1" if is_top1 else "TOP2"
        if not approved:
            return None
        league, team, ranks, entries, campaigns = approved
        if (reviewed != "2026-12-29" or years != list(range(2021,2026))
                or decision.get("decision_date") != "2026-12-28"
                or decision.get("decision_reference") != "user_approved_six_leagues_twenty_five_2026-12-28"
                or decision.get("historical_exception") is not False
                or r.get("historical_exception") is not False or r["level"] != expected_level
                or (r.get("provider_league_id"),r.get("provider_team_id")) != (league,team)
                or (decision.get("league_id"),decision.get("team_id"),decision.get("season")) != (league,team,"2026/2027")
                or not d.get("continuous_d1_five_seasons")):
            return None
        expected = [[y, rank] for y,rank in zip(years,ranks)]
        actual = [[v["season"],v["rank"]] for v in d["secondary_final_observations"] if v["season"] in years]
        if (actual != expected or r.get("five_year_ranks") != expected
                or sum(rank <= 4 for _,rank in expected) < 4):
            return None
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or any(v["listed_qualified"] is not True for v in q)
                or [v["entry_stage"] for v in q] != entries
                or r.get("europe_participation_years") != years
                or r.get("documented_nonparticipation") != []):
            return None
        evidence = [[v["season_start"],v["competition"],v["status"],v["source_url"]]
                    for v in d["sporting_context_observations"]
                    if v["competition"] in ("UCL","UEL","UECL")]
        if sorted(evidence) != sorted(campaigns):
            return None
        markets = [v for v in d["season_market_comparisons"] if v["effective_date"] is None]
        if len(markets) != 5 or any(not v["historical_roster_matches_archive"] or not 1 <= v["rank_min"] <= v["rank_max"] <= (1 if is_top1 else 4) for v in markets):
            return None
    elif r.get("review_basis") == SIX_LEAGUES_FOUR_REF:
        key = (d["country"], decision["club"])
        approved = SIX_LEAGUES_FOUR.get(key)
        if not approved:
            return None
        level, league, team, ranks, entries, campaigns, absences = approved
        if (reviewed != "2026-12-29" or years != list(range(2021,2026))
                or decision.get("decision_date") != "2026-12-28"
                or decision.get("decision_reference") != "user_approved_six_leagues_twenty_five_2026-12-28"
                or decision.get("historical_exception") is not False
                or r.get("historical_exception") is not False or r["level"] != level
                or (r.get("provider_league_id"),r.get("provider_team_id")) != (league,team)
                or (decision.get("league_id"),decision.get("team_id"),decision.get("season")) != (league,team,"2026/2027")
                or not d.get("continuous_d1_five_seasons")):
            return None
        expected = [[y, rank] for y,rank in zip(years,ranks)]
        actual = [[v["season"],v["rank"]] for v in d["secondary_final_observations"] if v["season"] in years]
        if (actual != expected or r.get("five_year_ranks") != expected
                or sum(rank <= 4 for _,rank in expected) < 4):
            return None
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [v.get("entry_stage") if v["listed_qualified"] else None for v in q] != entries
                or [v["season_start"] for v in q if v["listed_qualified"]] != [v[0] for v in campaigns]
                or r.get("europe_participation_years") != [v[0] for v in campaigns]
                or r.get("documented_nonparticipation") != absences):
            return None
        evidence = [[v["season_start"],v["competition"],v["status"],v["source_url"]]
                    for v in d["sporting_context_observations"]
                    if v["competition"] in ("UCL","UEL","UECL")]
        if sorted(evidence) != sorted(campaigns):
            return None
        markets = [v for v in d["season_market_comparisons"] if v["effective_date"] is None]
        if (len(markets) != 5
                or any(not v["historical_roster_matches_archive"] or not 1 <= v["rank_min"] <= v["rank_max"] for v in markets)
                or sum(v["rank_max"] <= 4 for v in markets) < 4):
            return None
    elif r.get("review_basis") == DK_TWO_EXCEPTION_REF:
        key = (d["country"], decision["club"])
        approved = DK_TWO_EXCEPTIONS.get(key)
        if not approved:
            return None
        team, history, history_source, title, entries, campaigns, absences = approved
        if (reviewed != "2026-12-29" or years != list(range(2021,2026))
                or decision.get("decision_date") != "2026-12-28"
                or decision.get("decision_reference") != "user_approved_six_leagues_twenty_five_2026-12-28"
                or decision.get("historical_exception") is not True
                or r.get("historical_exception") is not True or r["level"] != "TOP4"
                or (r.get("provider_league_id"),r.get("provider_team_id")) != ("l_49Zmno",team)
                or (decision.get("league_id"),decision.get("team_id"),decision.get("season")) != ("l_49Zmno",team,"2026/2027")
                or not d.get("continuous_d1_five_seasons")):
            return None
        actual = [[v["season"],v["rank"]] for v in d["secondary_final_observations"] if v["season"] in years]
        if (actual != history[-5:] or r.get("five_year_ranks") != history[-5:]
                or r.get("ten_year_ranks") != history or r.get("ten_year_rank_source") != history_source
                or r.get("historical_title_evidence") != title):
            return None
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [v.get("entry_stage") if v["listed_qualified"] else None for v in q] != entries
                or [v["season_start"] for v in q if v["listed_qualified"]] != [v[0] for v in campaigns]
                or r.get("europe_participation_years") != [v[0] for v in campaigns]
                or r.get("documented_nonparticipation") != absences):
            return None
        evidence = [[v["season_start"],v["competition"],v["status"],v["source_url"]]
                    for v in d["sporting_context_observations"]
                    if v["competition"] in ("UCL","UEL","UECL")]
        if sorted(evidence) != sorted(campaigns):
            return None
    elif r.get("review_basis") == TR_THREE_EXCEPTION_REF:
        key = (d["country"], decision["club"])
        approved = TR_THREE_EXCEPTIONS.get(key)
        if not approved:
            return None
        level, team, history, history_sources, title, entries, campaigns, absences = approved
        if (reviewed != "2026-12-29" or years != list(range(2021,2026))
                or decision.get("decision_date") != "2026-12-28"
                or decision.get("decision_reference") != "user_approved_six_leagues_twenty_five_2026-12-28"
                or decision.get("historical_exception") is not True
                or r.get("historical_exception") is not True or r["level"] != level
                or (r.get("provider_league_id"),r.get("provider_team_id")) != ("l_0S1uaf",team)
                or (decision.get("league_id"),decision.get("team_id"),decision.get("season")) != ("l_0S1uaf",team,"2026/2027")
                or not d.get("continuous_d1_five_seasons")):
            return None
        actual = [[v["season"],v["rank"]] for v in d["official_final_observations"] if v["season"] in years]
        if (actual != history[-5:] or r.get("five_year_ranks") != history[-5:]
                or r.get("ten_year_ranks") != history or r.get("ten_year_rank_sources") != history_sources
                or r.get("historical_title_evidence") != title):
            return None
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [v.get("entry_stage") if v["listed_qualified"] else None for v in q] != entries
                or [v["season_start"] for v in q if v["listed_qualified"]] != [v[0] for v in campaigns]
                or r.get("europe_participation_years") != [v[0] for v in campaigns]
                or r.get("documented_nonparticipation") != absences):
            return None
        evidence = [[v["season_start"],v["competition"],v["status"],v["source_url"]]
                    for v in d["sporting_context_observations"]
                    if v["competition"] in ("UCL","UEL","UECL")]
        if sorted(evidence) != sorted(campaigns):
            return None
    elif r.get("review_basis") == AT_THREE_REF:
        club = decision["club"]
        approved = AT_THREE.get(club)
        if d["country"] != "AT" or not approved:
            return None
        level,team,ranks,entries,campaigns,absences,title,markets = approved
        if (reviewed != "2026-12-31" or years != list(range(2021,2026))
                or decision.get("decision_date") != "2026-12-30"
                or decision.get("decision_reference") != "user_approved_austria_four_2026-12-30"
                or decision.get("historical_exception") is not True
                or r.get("historical_exception") is not True or r["level"] != level
                or (r.get("provider_league_id"),r.get("provider_team_id")) != ("l_3zsMpo",team)
                or (decision.get("league_id"),decision.get("team_id"),decision.get("season")) != ("l_3zsMpo",team,"2026/2027")
                or not d.get("continuous_d1_five_seasons")):
            return None
        history=[dict(season_start=y,division=2 if club=="LASK" and y==2016 else 1,
                      rank=rank,source_url=f"https://www.rsssf.org/tableso/oost{y+1}.html")
                 for y,rank in zip(range(2016,2026),ranks)]
        expected=[[v["season_start"],v["rank"]] for v in history[-5:]]
        actual=sorted([v["season"],v["rank"]] for v in d["secondary_final_observations"]
                      if v["season"] in years and v["stage"]=="overall_final")
        if (actual != expected or r.get("five_year_ranks") != expected
                or r.get("ten_year_divisional_history") != history
                or r.get("historical_title_evidence") != title
                or r.get("market_comparisons") != markets):
            return None
        q=d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [v.get("entry_stage") if v["listed_qualified"] else None for v in q] != entries
                or [v["season_start"] for v in q if v["listed_qualified"]] != [v[0] for v in campaigns]
                or r.get("europe_participation_years") != [v[0] for v in campaigns]
                or r.get("documented_nonparticipation") != absences):
            return None
        evidence=d["sporting_context_observations"]
        actual_campaigns=sorted([v["season_start"],v["competition"],v["status"],v["source_url"]]
                                for v in evidence if v["competition"] in ("UCL","UEL","UECL"))
        actual_absences=sorted([dict(season_start=v["season_start"],source_url=v["source_url"])
                              for v in evidence if v["competition"]=="UEFA" and v["status"]=="documented_nonparticipation"],
                              key=lambda v:v["season_start"])
        titles=[dict(titles=v["titles"],through_year=v["through_year"],source_url=v["source_url"])
                for v in evidence if v["status"]=="historical_title_total"]
        if actual_campaigns != campaigns or actual_absences != absences or titles != [title]:
            return None
    elif r.get("review_basis") == GR_IL_TWO_EXCEPTION_REF:
        key = (d["country"], decision["club"])
        approved = GR_IL_TWO_EXCEPTIONS.get(key)
        if not approved:
            return None
        league, team, history, title, entries, campaigns, absences = approved
        if (reviewed != "2026-12-29" or years != list(range(2021,2026))
                or decision.get("decision_date") != "2026-12-28"
                or decision.get("decision_reference") != "user_approved_six_leagues_twenty_five_2026-12-28"
                or decision.get("historical_exception") is not True
                or r.get("historical_exception") is not True or r["level"] != "TOP4"
                or (r.get("provider_league_id"),r.get("provider_team_id")) != (league,team)
                or (decision.get("league_id"),decision.get("team_id"),decision.get("season")) != (league,team,"2026/2027")
                or not d.get("continuous_d1_five_seasons")):
            return None
        actual = [[v["season"],v["rank"]] for v in d["secondary_final_observations"] if v["season"] in years]
        expected = [[v["season_start"],v["rank"]] for v in history[-5:] if v["division"] == 1]
        if (actual != expected or r.get("five_year_ranks") != expected
                or r.get("ten_year_divisional_history") != history
                or r.get("historical_title_evidence") != title):
            return None
        q = d["european_qualification_coverage"]
        if ([v["season_start"] for v in q] != years
                or [v.get("entry_stage") if v["listed_qualified"] else None for v in q] != entries
                or [v["season_start"] for v in q if v["listed_qualified"]] != [v[0] for v in campaigns]
                or r.get("europe_participation_years") != [v[0] for v in campaigns]
                or r.get("documented_nonparticipation") != absences):
            return None
        evidence = [[v["season_start"],v["competition"],v["status"],v["source_url"]]
                    for v in d["sporting_context_observations"]
                    if v["competition"] in ("UCL","UEL","UECL")]
        if sorted(evidence) != sorted(campaigns):
            return None
    else:
        if not d["official_final_recurrence"] or not d["ten_year_official_final_recurrence"]:
            return None
        actual = [[v["season"], v["rank"]] for v in d["official_final_observations"]]
        if actual != r.get("ten_year_ranks"):
            return None
    market = [[v["season_start"], v["rank_min"], v["rank_max"], v["eur_m"]]
              for v in d["season_market_comparisons"] if v["historical_roster_matches_archive"]
              and v["effective_date"] is None]
    if sorted(market) != r.get("market_comparisons") or len(market) != 5:
        return None
    if d["division_transition_coverage_years"] != years[1:] or d["division_transition_observations"]:
        return None
    europe = {v["season_start"] for v in d["sporting_context_observations"]
              if v["competition"] in ("UCL", "UEL", "UECL") and v["status"] != "not_main_stage"}
    absence = r.get("documented_nonparticipation", [])
    if absence:
        expected_absence = {("EN","Manchester United"): [{"season_start":2025,"source_url":UNITED_ABSENCE}],
                            ("CH","Basel"): [{"season_start":2024,"source_url":BASEL_ABSENCE}],
                            ("BE","Anderlecht"): [{"season_start":2023,"source_url":ANDERLECHT_ABSENCE}]}
        if r.get("review_basis") in (FR_IT_NL_REF, SIX_LEAGUES_FOUR_REF, DK_TWO_EXCEPTION_REF, TR_THREE_EXCEPTION_REF, GR_IL_TWO_EXCEPTION_REF, AT_THREE_REF):
            # Exact reviewed absence list already checked above.
            pass
        elif absence != {**expected_absence, **BATCH_ABSENCES, **PRIORITY_ABSENCES, **CONTINENTAL_ABSENCES, **HEARTS_CHELSEA_ABSENCES, **ES_DE_ABSENCES, **ES_DE_EXCEPTION_ABSENCES, **FR_TWO_ABSENCES}.get((d["country"],decision["club"])):
            return None
    if (d["country"],decision["club"],r.get("review_basis")) == ("ZA","Orlando Pirates","user_approved_continental_seven_2026_12_27"):
        if europe:
            return None
        return {**r,"archive":ARCHIVE,"scope":"club_structural_only"}
    if europe & {v["season_start"] for v in absence}:
        return None
    if europe != set(r.get("europe_participation_years", [])) or (
            europe | {v["season_start"] for v in absence}) != set(years):
        return None
    return {**r, "archive": ARCHIVE, "scope": "club_structural_only"}


def bound(d, league_id, team_id):
    cert = d.get("individual_certification")
    return bool(d.get("certified") and cert and
                (cert.get("provider_league_id"), cert.get("provider_team_id")) == (league_id, team_id))
