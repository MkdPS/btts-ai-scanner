"""Season-page totals and explicitly dated Transfermarkt observations.

Accept a comparative rank only when the entire historical membership matches
a separately archived sporting table. Never treat a season_id page or its
retrieval date as a historical effective date. Documentary evidence only.
"""
import json
from collections import Counter
from datetime import date
from math import isfinite
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "academy-season-market-observations-v1"
# Explicit national source aliases, intentionally not fuzzy matches.
BE_ALIASES = {
    "Club Brugge KV": "Club Brugge", "RSC Anderlecht": "Anderlecht",
    "Royal Antwerp FC": "Royal Antwerp", "Royal Charleroi SC": "Charleroi",
    "KV Oostende (-2024)": "KV Oostende", "Oud-Heverlee Leuven": "OH Leuven",
    "Sint-Truidense VV": "Sint-Truiden", "Beerschot VA": "Beerschot",
    "KVC Westerlo": "Westerlo", "RWD Molenbeek": "RWDM",
}
PT_ALIASES = {
    "Benfica Lissabon":"SL Benfica", "Sporting Lissabon":"Sporting CP",
    "Vitória Guimarães SC":"Vitória SC", "GD Estoril Praia":"Estoril Praia",
    "CD Santa Clara":"Santa Clara", "Portimonense SAD":"Portimonense",
    "B SAD (2018-2024)":"BSAD", "CS Marítimo":"Marítimo",
    "CF Estrela Amadora":"Estrela Amadora", "Avs Futebol":"AVS Futebol SAD",
}
CH_ALIASES = {
    "FC Basel 1893":"FC Basel", "BSC Young Boys":"BSC Young Boys Bern",
    "FC Bâle 1893":"FC Basel", "FC Saint-Gall 1879":"FC Sankt Gallen",
    "FC Lucerne":"FC Luzern", "FC Stade-Lausanne-Ouchy":"FC Stade Lausanne-Ouchy",
    "FC St. Gallen 1879":"FC Sankt Gallen", "Grasshopper Club Zurich":"Grasshopper Club Zürich",
}
EN_ALIASES = {
    "FC Liverpool":"Liverpool", "Liverpool FC":"Liverpool", "Chelsea FC":"Chelsea",
    "Arsenal FC":"Arsenal", "Everton FC":"Everton", "FC Southampton":"Southampton",
    "FC Brentford":"Brentford", "Brentford FC":"Brentford", "FC Watford":"Watford",
    "Burnley FC":"Burnley", "FC Fulham":"Fulham", "Fulham FC":"Fulham",
    "AFC Sunderland":"Sunderland",
}
EN_D2_ALIASES = {**EN_ALIASES, "FC Burnley":"Burnley", "FC Middlesbrough":"Middlesbrough",
    "FC Reading":"Reading", "FC Millwall":"Millwall", "FC Barnsley":"Barnsley",
    "FC Blackpool":"Blackpool", "FC Portsmouth":"Portsmouth", "AFC Wrexham":"Wrexham"}
FR_ALIASES = {
    "Paris Saint-Germain": "Paris-SG",
    "AS Monaco": "Monaco",
    "OGC Nice": "Nice",
    "Olympique Lyonnais": "Lyon",
    "LOSC Lille": "Lille",
    "Stade Rennais FC": "Rennes",
    "Olympique de Marseille": "Marseille",
    "RC Lens": "Lens",
    "Stade de Reims": "Reims",
    "Montpellier Hérault SC": "Montpellier",
    "RC Strasbourg Alsace": "Strasbourg",
    "FC Girondins de Bordeaux": "Bordeaux",
    "FC Nantes": "Nantes",
    "AS Saint-Étienne": "Saint-Étienne",
    "Stade Brestois 29": "Brest",
    "FC Metz": "Metz",
    "Angers SCO": "Angers",
    "ESTAC Troyes": "Troyes",
    "FC Lorient": "Lorient",
    "Clermont Foot 63": "Clermont",
    "Toulouse FC": "Toulouse",
    "AJ Auxerre": "Auxerre",
    "Le Havre AC": "Le Havre"
}
FR_D2_ALIASES = {**FR_ALIASES, "FC Toulouse":"Toulouse", "Nîmes Olympique":"Nîmes",
    "Amiens SC":"Amiens", "SM Caen":"Caen", "Dijon FCO":"Dijon",
    "FC Sochaux-Montbéliard":"Sochaux", "EA Guingamp":"Guingamp", "FC Valenciennes":"Valenciennes",
    "Chamois Niortais FC":"Niort", "Grenoble Foot 38":"Grenoble", "Pau FC":"Pau",
    "AS Nancy-Lorraine":"Nancy", "Quevilly Rouen Métropole":"Quevilly-Rouen",
    "Quevilly - Rouen Métropole":"Quevilly-Rouen", "Rodez AF":"Rodez", "USL Dunkerque":"Dunkerque",
    "SC Bastia":"Bastia", "FC Girondins Bordeaux":"Bordeaux", "FC Annecy":"Annecy",
    "Stade Laval":"Laval", "US Concarneau":"Concarneau", "Red Star FC":"Red Star",
    "FC Martigues":"Martigues", "Stade Reims":"Reims", "Montpellier HSC":"Montpellier",
    "FC Le Mans":"Le Mans", "US Boulogne":"Boulogne-sur-Mer"}
DE_ALIASES = {
    "Bayer 04 Leverkusen": "Bayer Leverkusen",
    "TSG 1899 Hoffenheim": "TSG Hoffenheim",
    "1.FSV Mainz 05": "1. FSV Mainz 05",
    "1.FC Union Berlin": "1. FC Union Berlin",
    "1.FC Köln": "1. FC Köln",
    "SV Werder Bremen": "Werder Bremen",
    "1.FC Heidenheim 1846": "1. FC Heidenheim"
}
DE_D2_ALIASES = {**DE_ALIASES, "1.FC Nürnberg":"1. FC Nürnberg",
    "SSV Jahn Regensburg":"Jahn Regensburg", "SG Dynamo Dresden":"Dynamo Dresden",
    "FC Ingolstadt 04":"FC Ingolstadt", "FC Hansa Rostock":"Hansa Rostock",
    "FC Erzgebirge Aue":"Erzgebirge Aue", "1.FC Magdeburg":"1. FC Magdeburg",
    "1.FC Kaiserslautern":"1. FC Kaiserslautern", "SV 07 Elversberg":"SV Elversberg",
    "SSV Ulm 1846":"SSV Ulm 1846 Fussball"}
ES_ALIASES = {
    "Real Madrid": "Real Madrid CF",
    "FC Barcelone": "FC Barcelona",
    "Atlético de Madrid": "Club Atlético de Madrid",
    "Atlético Madrid": "Club Atlético de Madrid",
    "Real Sociedad": "Real Sociedad de Fútbol",
    "Real Sociedad San Sebastián": "Real Sociedad de Fútbol",
    "Athletic Bilbao": "Athletic Club",
    "FC Villarreal": "Villarreal CF",
    "FC Valencia": "Valencia CF",
    "Séville FC": "Sevilla FC",
    "FC Sevilla": "Sevilla FC",
    "Real Betis Sevilla": "Real Betis Balompié",
    "Celta Vigo": "RC Celta de Vigo",
    "Celta de Vigo": "RC Celta de Vigo",
    "FC Granada": "Granada CF",
    "FC Getafe": "Getafe CF",
    "CA Osasuna": "Club Atlético Osasuna",
    "Rayo Vallecano": "Rayo Vallecano de Madrid",
    "RCD Espanyol Barcelona": "RCD Espanyol de Barcelona",
    "Espanyol Barcelona": "RCD Espanyol de Barcelona",
    "Real Valladolid": "Real Valladolid CF",
    "FC Girona": "Girona FC",
    "FC Elche": "Elche CF",
    "UD Levante": "Levante UD"
}
ES_D2_ALIASES = {**ES_ALIASES, "Real Sociedad B":"Real Sociedad de Fútbol B",
    "Sporting Gijón":"Real Sporting de Gijón", "Real Saragossa":"Real Zaragoza",
    "FC Málaga":"Málaga CF", "CD Teneriffa":"CD Tenerife", "FC Fuenlabrada":"CF Fuenlabrada",
    "FC Villarreal B":"Villarreal CF B", "Racing Santander":"Real Racing Club de Santander",
    "Racing Ferrol":"Racing Club Ferrol", "Deportivo La Coruña":"RC Deportivo",
    "FC Cádiz":"Cádiz CF", "FC Córdoba":"Córdoba CF", "Cultural Leonesa":"Cultural y Deportiva Leonesa"}
AT_ALIASES = {"FC Red Bull Salzburg":"RB Salzburg", "LASK":"LASK Linz",
              "WSG Tirol":"Wattener SG Tirol", "SCR Altach":"SC Rheindorf Altach", "Grazer AK":"GAK 1902"}
SA_ALIASES = {
  "Al-Hilal SFC": "Al-Hilal",
  "Al-Nassr FC": "Al-Nasr",
  "Al-Shabab FC": "Al-Shabab",
  "Al-Ittihad Club": "Al-Ittihad",
  "Al-Ahli SFC": "Al-Ahly",
  "Al-Ettifaq FC": "Al-Ittifaq",
  "Al-Taawoun FC": "Al-Taawun",
  "Al-Faisaly FC": "Al-Faysali",
  "Al-Fateh SC": "Al-Fat'h",
  "Al-Fayha FC": "Faiha'a",
  "Damac FC": "Dhamk",
  "Al-Hazem SC": "Al-Hazm",
  "Al-Batin FC": "Al-Batin",
  "Abha Club": "Abha",
  "Al-Tai FC": "Al-Ta'ee",
  "Al-Raed SFC": "Al-Ra'ed",
  "Al-Wehda FC": "Al-Wahda",
  "Al-Khaleej FC": "Al-Khaleej",
  "Al-Adalah FC": "Al-Adala",
  "Al-Okhdood Club": "Ukhdood",
  "Al-Riyadh SC": "Al-Riyadh SC",
  "Al-Qadsiah FC": "Al-Qadisiya",
  "Al-Orobah FC": "Al-Urooba",
  "Al-Kholood Club": "Al-Khlood",
  "NEOM SC": "NEOM SC",
  "Al-Najma SC": "Al-Najma"
}
AE_ALIASES = {
    "Sharjah FC": "Sharjah", "Al-Wahda FC": "Al-Wahda", "Al-Ain FC": "Al-Ain",
    "Shabab Al-Ahli Club": "Shabab Al-Ahli Dubai", "Al-Wasl SC": "Al-Wasl",
    "Al-Nasr SC (UAE)": "Al-Nasr (Dubai)", "Al-Jazira Club": "Al-Jazeera",
    "FC Baniyas": "Bani Yas", "Khor Fakkan SSC": "Khor Fakkan", "Ajman Club": "Ajman",
    "Al-Ittihad Kalba SC": "Al-Ittihad (Kalba)", "Kalba FC": "Al-Ittihad (Kalba)",
    "Al-Orooba FC": "Al-Urooba", "Al-Dhafra FC": "Dhafra", "Emirates Club": "Emirates",
    "Al-Bataeh CSC": "Al-Bataeh", "Dibba Al-Fujairah Club": "Dibba", "Dibba SCC": "Dibba",
    "Dibba Al-Hisn SC": "Dibba Al-Hisn", "Hatta Club": "Hatta",
}
CN_ALIASES = {
    "Guangzhou FC (1954 - 2024)": "Guangzhou FC",
    "Dalian Professional": "Dalian Pro",
    "Henan Songshan Longmen": "Henan FC",
    "Wuhan Yangtze": "Wuhan Yangtze River",
}
CONFIG = {("CN",1): ("CSL","china_d1_sporting_history.json",CN_ALIASES),
          ("AE",1): ("UAE1","uae_d1_sporting_history.json",AE_ALIASES),
          ("SA",1): ("SA1","saudi_arabia_d1_sporting_history.json",SA_ALIASES),
          ("AT",1): ("A1","austria_sporting_history.json",AT_ALIASES),
          ("DE",1): ("L1","germany_sporting_history.json",DE_ALIASES),
          ("ES",1): ("ES1","spain_sporting_history.json",ES_ALIASES),
          ("ES",2): ("ES2","spain_sporting_history.json",ES_D2_ALIASES),
          ("FR",1): ("FR1","france_sporting_history.json",FR_ALIASES),
          ("EN",1): ("GB1","england_sporting_history.json",EN_ALIASES),
          ("EN",2): ("GB2","england_sporting_history.json",EN_D2_ALIASES),
          ("FR",2): ("FR2","france_sporting_history.json",FR_D2_ALIASES),
          ("DE",2): ("L2","germany_sporting_history.json",DE_D2_ALIASES),
          ("BE", 1): ("BE1", "belgium_sporting_history.json", BE_ALIASES),
          ("PT", 1): ("PO1", "portugal_sporting_history.json", PT_ALIASES),
          ("CH", 1): ("C1", "switzerland_sporting_history.json", CH_ALIASES)}

# Explicit source-label crosswalks, each reconciled against an archived roster.
PRIORITY_ALIASES = {'IT': {'ACF Fiorentina': 'Fiorentina',
        'AS Roma': 'Roma',
        'Bologna FC 1909': 'Bologna',
        'Cagliari Calcio': 'Cagliari',
        'FC Empoli': 'Empoli',
        'Genoa CFC': 'Genoa',
        'Juventus FC': 'Juventus',
        'SS Lazio': 'Lazio',
        'SSC Napoli': 'Napoli',
        'Spezia Calcio': 'Spezia',
        'Torino FC': 'Torino',
        'UC Sampdoria': 'Sampdoria',
        'US Salernitana 1919': 'Salernitana',
        'US Sassuolo': 'Sassuolo',
        'Udinese Calcio': 'Udinese',
        'Venezia FC': 'Venezia',
        'AC Monza': 'Monza',
        'US Cremonese': 'Cremonese',
        'US Lecce': 'Lecce',
        'Frosinone Calcio': 'Frosinone',
        'Como 1907': 'Como',
        'Parma Calcio 1913': 'Parma',
        'Pisa Sporting Club': 'Pisa'},
 'DK': {'Aarhus GF': 'AGF',
        'Bröndby IF': 'Brøndby IF',
        'FC Copenhagen': 'F.C. København',
        'FC Nordsjaelland': 'FC Nordsjælland',
        'Odense Boldklub': 'OB',
        'Sönderjyske Fodbold': 'Sønderjyske Fodbold',
        'Viborg FF': 'Viborg'},
 'GR': {'AEK Athens': 'AEK (Athinai)',
        'Asteras Aktor': 'Asteras Tripolis',
        'Athens Kallithea': 'Athens Kallithea FC',
        'Atromitos Athens': 'Atromitos Athinon',
        'OFI Crete': 'OFI Heraklion',
        'Olympiacos Piraeus': 'Olympiakos Piraeus',
        'PAS Lamia 1964': 'PAS Lamia',
        'Panathinaikos': 'Panathinaïkos',
        'Panetolikos': 'Panaitolikos Agriniou',
        'Panserraikos': 'Panserraïkos',
        'AE Kifisia': 'AE Kifisias',
        'AE Larisa': 'AE Larissas'},
 'IL': {'FC Ashdod': 'M.S. Ashdod',
        'Hapoel Beer Sheva': "Hapoel Be'er-Sheva",
        'Hapoel Petah Tikva': 'Hapoel Petah-Tikva',
        'Hapoel Tel Aviv': 'Hapoel Tel-Aviv',
        'Ihud Bnei Sakhnin': 'Bnei-Sakhnin',
        'Ironi Kiryat Shmona': 'Ironi Kiriat-Shmona',
        'Maccabi Bnei Reineh': 'Maccabi Bnei-Reineh',
        'Maccabi Tel Aviv': 'Maccabi Tel-Aviv'},
 'NL': {'Ajax Amsterdam': 'Ajax',
        'Almere City FC': 'Almere City',
        'Excelsior Rotterdam': 'SBV Excelsior',
        'FC Twente Enschede': 'FC Twente',
        'Feyenoord Rotterdam': 'Feyenoord',
        'Heracles Almelo': 'Heracles',
        'NEC Nijmegen': 'NEC',
        'SC Heerenveen': 'Heerenveen',
        'Vitesse Arnhem': 'Vitesse',
        'FC Groningen': 'Groningen',
        'Willem II Tilburg': 'Willem II',
        'SC Telstar': 'Telstar'},
 'RO': {'ACSM Politehnica Iasi': 'ACSM Politehnica Iași',
        'CFR Cluj': 'CFR 1907 Cluj',
        'FC Botosani': 'FC Botoșani',
        'FC Hermannstadt': 'AFC Hermannstadt (Sibiu)',
        'FC Rapid 1923': 'Fotbal Club Rapid',
        'FC U Craiova 1948': 'U Craiova 1948 SA',
        'FC Universitatea Cluj': 'AS FC Universitatea Cluj',
        'FC Voluntari': 'SC FC Voluntari SA',
        'FCV Farul Constanta': 'Farul Constanța',
        'Petrolul Ploiesti': 'ACS Petrolul 52 Ploiești',
        'SC Otelul Galati': 'ACS Suporter C. Oțelul Galați',
        'Sepsi OSK Sf. Gheorghe': 'Sepsi OSK Sfântu Gheorghe',
        'UTA Arad': 'AFC UTA Arad',
        'Universitatea Craiova': 'CS Universitatea Craiova',
        'ASFC Buzau (2016-2025)': 'Gloria Buzău',
        'ACSC FC Arges': 'ACS Campionii FC Argeș',
        'FC Metaloglobus Bucharest': 'FC Metaloglobus București',
        'FK Csikszereda Miercurea Ciuc': 'AFK Csíkszereda (Mierc. Ciuc)'},
 'SC': {'Aberdeen FC': 'Aberdeen',
        'Celtic FC': 'Celtic',
        'Dundee FC': 'Dundee',
        'Dundee United FC': 'Dundee United',
        'Heart of Midlothian FC': 'Heart of Midlothian',
        'Hibernian FC': 'Hibernian',
        'Livingston FC': 'Livingston',
        'Motherwell FC': 'Motherwell',
        'Rangers FC': 'Rangers',
        'Ross County FC': 'Ross County',
        'Kilmarnock FC': 'Kilmarnock',
        'Falkirk FC': 'Falkirk',
        'St. Johnstone FC': 'Saint Johnstone',
        'St. Mirren FC': 'Saint Mirren'},
 'TR': {'Basaksehir FK': 'Başakşehir',
        'Besiktas JK': 'Beşiktaş',
        'Caykur Rizespor': 'Çaykur Rizespor',
        'Fenerbahce': 'Fenerbahçe',
        'Gaziantep FK': 'Gaziantep Futbol Kulübü',
        'Genclerbirligi Ankara': 'Gençlerbirliği',
        'Kasimpasa': 'Kasımpaşa'},
 'ZA': {'AmaZulu FC': 'AmaZulu',
        'Durban City Football Club': 'Durban City',
        'Magesi FC': 'Magesi',
        'Mamelodi Sundowns FC': 'Mamelodi Sundowns',
        'Marumo Gallants FC': 'Marumo Gallants',
        'Polokwane City FC': 'Polokwane City',
        'Richards Bay FC': "Richard's Bay FC",
        'Sekhukhune United FC': 'Sekhukhune United',
        'Siwelele Football Club': 'Siwelele FC'}}
for _country, _aliases in {'NL': {'Vitesse Arnheim': 'Vitesse', 'Go Ahead Eagles Deventer': 'Go Ahead Eagles', 'SC Cambuur Leeuwarden': 'Cambuur'}, 'GR': {'Olympiakos Piräus': 'Olympiakos Piraeus', 'Panathinaikos Athen': 'Panathinaïkos', 'AEK Athen': 'AEK (Athinai)', 'OFI Kreta': 'OFI Heraklion', 'Atromitos Athen': 'Atromitos Athinon'}, 'TR': {'Altay SK': 'Altay', 'Istanbulspor': 'İstanbulspor'}}.items():
    PRIORITY_ALIASES[_country].update(_aliases)

# French season-table source labels. Maritzburg renamed Durban City in 2024:
# https://www.sabcsport.com/soccer/news/farook-kadodia-confirms-maritzburg-united-name-change-to-durban-city
for _country, _aliases in {'DK': {'Aalborg BK': 'AaB',
        'FC Copenhague': 'F.C. København',
        'SönderjyskE': 'Sønderjyske Fodbold',
        'Lyngby Boldklub': 'Lyngby BK',
        'Hvidovre IF': 'Hvidovre'},
 'GR': {'AEK Athènes': 'AEK (Athinai)',
        'Apollon Smyrni': 'Apollon Smyrnis',
        'Aris Salonique': 'Aris Thessaloniki',
        'Atromitos Athènes': 'Atromitos Athinon',
        'Ionikos Nikea': 'AO Ionikos (Nikaia)',
        'OFI Crète': 'OFI Heraklion',
        'Olympiakós Le Pirée': 'Olympiakos Piraeus'},
 'IL': {'Maccabi Petah Tikva': 'Maccabi Petah-Tikva',
        'Sekzia Ness Ziona': 'Sektzia Nes Tziona'},
 'RO': {'AFC Chindia Targoviste': 'AFC Chindia Târgoviște',
        'Academica Clinceni': 'ACS FC Academica Clinceni',
        'Gaz Metan Medias (- 2022)': 'CS Gaz Metan Mediaș'},
 'ZA': {'Cape Town City FC': 'Cape Town City',
        'Maritzburg United FC': 'Durban City',
        'Moroka Swallows FC': 'Moroka Swallows',
        'Royal AM FC': 'Royal AM',
        'Cape Town Spurs FC': 'Cape Town Spurs'}}.items():
    PRIORITY_ALIASES[_country].update(_aliases)

PRIORITY_CONFIG = {('IT', 1): ('IT1', 'italy_sporting_history.json'), ('DK', 1): ('DK1', 'denmark_sporting_history.json'), ('GR', 1): ('GR1', 'greece_sporting_history.json'), ('IL', 1): ('ISR1', 'israel_d1_sporting_history.json'), ('NL', 1): ('NL1', 'netherlands_sporting_history.json'), ('RO', 1): ('RO1', 'romania_d1_sporting_history.json'), ('SC', 1): ('SC1', 'scotland_sporting_history.json'), ('TR', 1): ('TR1', 'turkey_sporting_history.json'), ('ZA', 1): ('SFA1', 'south_africa_d1_sporting_history.json')}
CONFIG.update({k: (code, filename, PRIORITY_ALIASES[k[0]]) for k, (code, filename) in PRIORITY_CONFIG.items()})

IT_D2_ALIASES = {**PRIORITY_ALIASES["IT"], "Brescia Calcio (- 2025)":"Brescia",
    "FC Crotone":"Crotone", "Benevento Calcio":"Benevento", "Ascoli Calcio":"Ascoli",
    "LR Vicenza":"Vicenza", "AC Perugia Calcio":"Perugia", "Reggina 1914":"Reggina",
    "Ternana Calcio":"Ternana", "AS Cittadella":"Cittadella", "US Alessandria Calcio 1912":"Alessandria",
    "Genua CFC":"Genoa", "SSC Bari":"Bari", "Palermo FC":"Palermo", "FC Südtirol":"Südtirol",
    "Modena FC":"Modena", "Sampdoria Genua":"Sampdoria", "US Catanzaro":"Catanzaro",
    "AC Reggiana 1919":"Reggiana", "Calcio Lecco 1912":"Lecco", "SS Juve Stabia":"Juve Stabia",
    "Cesena FC":"Cesena", "Carrarese Calcio 1908":"Carrarese", "Mantova 1911":"Mantova",
    "US Avellino 1912":"Avellino", "Delfino Pescara 1936":"Pescara", "Calcio Padova":"Padova"}
CONFIG[("IT",2)] = ("IT2","italy_sporting_history.json",IT_D2_ALIASES)

NO_ALIASES = {
    "FK Bodö/Glimt":"Bodø/Glimt", "Rosenborg BK":"Rosenborg", "Molde FK":"Molde",
    "Valerenga Oslo":"Vålerenga", "Lilleström SK":"Lillestrøm", "Sarpsborg 08 FF":"Sarpsborg 08",
    "Viking FK":"Viking", "Odds BK":"Odd", "Aalesunds FK":"Aalesund",
    "FK Haugesund":"Haugesund", "Kristiansund BK":"Kristiansund", "Strömsgodset IF":"Strømsgodset",
    "Tromsö IL":"Tromsø", "Hamarkameratene":"HamKam", "FK Jerv":"Jerv", "SK Brann":"Brann",
    "Stabaek Fotball":"Stabæk", "Fredrikstad FK":"Fredrikstad", "KFUM-Kameratene Oslo":"KFUM",
    "Bryne FK":"Bryne", "IK Start":"Start",
}
CONFIG[("NO",1)] = ("NO1","norway_d1_sporting_history.json",NO_ALIASES)

JP_ALIASES = {"Urawa Red Diamonds":"Urawa Reds", "Kyoto Sanga":"Kyoto Sanga FC",
              "Júbilo Iwata":"Jubilo Iwata", "Machida Zelvia":"FC Machida Zelvia"}
CONFIG[("JP",1)] = ("JAP1","japan_d1_sporting_history.json",JP_ALIASES)

BR_ALIASES = {
    "SE Palmeiras São Paulo":"Palmeiras", "Flamengo Rio de Janeiro":"Flamengo",
    "EC Cruzeiro Belo Horizonte":"Cruzeiro", "Vasco da Gama Rio de Janeiro":"Vasco da Gama",
    "Corinthians São Paulo":"Corinthians", "EC Bahia":"Bahia",
    "Fluminense Football Club":"Fluminense", "Botafogo Rio de Janeiro":"Botafogo",
    "FC Santos":"Santos FC", "Clube Atlético Mineiro":"Atlético Mineiro",
    "FC São Paulo":"São Paulo", "Grêmio Porto Alegre":"Grêmio", "SC Internacional":"Internacional",
    "Coritiba FC":"Coritiba", "Esporte Clube Vitória":"Vitória", "Mirassol FC (SP)":"Mirassol",
    "Clube do Remo (PA)":"Remo", "Fortaleza Esporte Clube":"Fortaleza", "Ceará SC":"Ceará",
    "EC Juventude":"Juventude", "AC Goianiense":"Atlético Goianiense", "Criciúma EC":"Criciúma",
    "Cuiabá EC (MT)":"Cuiabá", "América FC (MG)":"América Mineiro", "Goiás EC":"Goiás", "Avaí FC (SC)":"Avaí",
}
CONFIG[("BR",1)] = ("BRA1","brazil_d1_sporting_history.json",BR_ALIASES)

AR_ALIASES = {
    "CA Boca Juniors":"Boca Juniors", "CA River Plate":"River Plate",
    "CA Rosario Central":"Rosario Central", "Club Estudiantes de La Plata":"Estudiantes La Plata",
    "CA Independiente":"Independiente", "CS Independiente Rivadavia":"Independiente Rivadavia",
    "CA Talleres":"Talleres (Córdoba)", "CA Newell's Old Boys":"Newell's Old Boys",
    "Club Atlético Tigre":"Tigre", "CA San Lorenzo de Almagro":"San Lorenzo de Almagro",
    "CA Lanús":"Lanús", "CA Platense":"Platense", "Club de Gimnasia y Esgrima La Plata":"Gimnasia La Plata",
    "Instituto ACC":"Instituto", "CA Belgrano":"Belgrano", "CA Huracán":"Huracán",
    "Gimnasia y Esgrima de Mendoza":"Gimnasia Mendoza", "CA Barracas Central":"Barracas Central",
    "CA Unión (Santa Fe)":"Unión (Santa Fe)", "Club Atlético Tucumán":"Atlético Tucumán",
    "CA Sarmiento (Junin)":"Sarmiento (Junín)", "CA Banfield":"Banfield",
    "CA Central Córdoba (SdE)":"Central Córdoba (Santiago del Estero)",
    "Club Deportivo Riestra":"Deportivo Riestra", "CA Aldosivi":"Aldosivi",
    "AA Estudiantes (Río Cuarto)":"Estudiantes Río Cuarto", "CD Godoy Cruz Antonio Tomba":"Godoy Cruz",
    "CA San Martín (San Juan)":"San Martín (San Juan)", "CA Colón":"Colón",
    "Arsenal FC":"Arsenal de Sarandí", "CA Patronato":"Patronato",
}
CONFIG[("AR",1)] = ("ARG1","argentina_d1_sporting_history.json",AR_ALIASES)

CY_ALIASES = {
    "Omonia Nikosia":"Omonia Nicosia", "APOEL Nikosia":"APOEL Nicosia", "AEK Larnaka":"AEK Larnaca",
    "Olympiakos Nikosia":"Olympiakos Nicosia", "Krasava ENY":"FC Krasava ENY Dig. Ipsona",
    "Akritas Chloraka":"Akritas Chlorakas", "Enosis Neon Paralimni":"Enosi Neon Paralimniou",
    "Karmiotissa FC":"Karmiotissa Pano Polemidion", "Nea Salamina Famagusta":"Nea Salamina Ammakhostou",
    "Omonia 29th May":"ALS Omonia 29th May", "Doxa Katokopia":"Doxa Katokopias",
    "AEZ Zakaki (1956-2026)":"AEZ Zakakiou", "PAEEK Kyrenia":"PAEEK",
}
CONFIG[("CY",1)] = ("ZYP1","cyprus_d1_sporting_history.json",CY_ALIASES)

# Maghreb: explicit Transfermarkt labels reconciled with complete RSSSF
# historical memberships, not fuzzy matching. For Rouissat, the independently
# published final row matches rank 12, 30 games, 9W/9D/12L, 30-35, 36 pts:
# https://www.lequipe.fr/Football/championnat-d-algerie/saison-2025-2026/page-classement-equipes/general
# This is a market-table alias, not a provider identity or roster activation.
MA_ALIASES = {
    "Wydad Casablanca": "WAC Casablanca",
    "Raja Club Athletic": "Raja Casablanca",
    "AS FAR Rabat": "FAR Rabat",
    "Renaissance de Berkane": "RS Berkane",
    "Ittihad Tanger": "IR Tanger",
    "Hassania d'Agadir": "HUS Agadir",
    "Hassania Union Sport d'Agadir": "HUS Agadir",
    "SC Chabab Mohammédia": "SCC Mohammedia",
    "Mouloudia d'Oujda": "MC Oujda",
    "Difaâ El Jadida": "DH El Jadida",
    "Olympique Khouribga": "OC Khouribga",
    "Olympique Safi": "OC Safi",
    "Club Athletic Youssoufia Berrechid": "CAY Berrechid",
    "Jeunesse Sportive de Soualem": "JS Soualem",
    "Union Touarga Sportif": "Union Touarga Sport",
    "Moghreb Atlético Tétouan": "MA Tétouan",
    "Renaissance Zemamra": "RCA Zemamra",
    "KACM Marrakech": "KAC Marrakech",
    "Union Yacoub El-Mansour": "US Yaacub Mansour"
}
DZ_ALIASES = {
    "NA Hussein Dey": "NA Hussein-Dey",
    "Olympique de Médéa": "Olympique Médéa",
    "RC Rélizane": "RC Relizane",
    "RC Arbaa": "RC Arbaâ",
    "MC Algiers": "MC Alger",
    "MB Rouissat": "Olympique Rouissat"
}
CONFIG[("MA",1)] = ("MAR1","morocco_d1_sporting_history.json",MA_ALIASES)
CONFIG[("DZ",1)] = ("ALG1","algeria_d1_sporting_history.json",DZ_ALIASES)

# Cymru Premier: exact national source names, no fuzzy matching.
WA_ALIASES = {"Penybont FC":"Pen-y-Bont","Newtown AFC":"Newtown","Llanelli Town AFC":"Llanelli Town"}
CONFIG[("WA",1)] = ("WAL1","wales_d1_sporting_history.json",WA_ALIASES)

SUPPLEMENTAL_COMPETITIONS = {("CH",1): ("C2","Super League"), ("PT",1): ("PO2","Liga Portugal")}
HOSTS = {"www.transfermarkt.at", "www.transfermarkt.com", "transfermarkt.com", "www.transfermarkt.fr",
         "www.transfermarkt.de", "www.transfermarkt.be", "www.transfermarkt.ch",
         "www.transfermarkt.co.uk", "www.transfermarkt.us"}


def parse_date(v):
    try:
        return date.fromisoformat(v)
    except (ValueError, TypeError):
        return None


def canonical(name, aliases):
    return aliases.get(name, name)


def source_matches(url, code, year, effective=None):
    try:
        p = urlparse(url)
        s = p.path.strip("/").split("/")
        if p.scheme != "https" or p.hostname not in HOSTS or p.username or p.password:
            return False
        query = parse_qs(p.query, keep_blank_values=True)
        if effective:
            return (s[1:6] == ["marktwerteverein","wettbewerb",code,"stichtag",effective]
                    and "saison_id" not in query)
        # Exact season selector in either supported URL form, never a conflicting
        # path/query pair or multiple query season parameters.
        # These calendar-year season dropdowns use the preceding year as selector.
        year = year-1 if code in ("CSL","NO1","JAP1","BRA1","AR1N","ARG1") else year
        if s[1:6] == ["startseite","wettbewerb",code,"saison_id",str(year)]:
            return "saison_id" not in query or query["saison_id"] == [str(year)]
        return (s[1:] in (["startseite","wettbewerb",code], ["startseite","wettbewerb",code,"plus"])
                and query.get("saison_id") == [str(year)])
    except (ValueError, TypeError, AttributeError):
        return False


def compare(dataset, sporting):
    key = dataset.get("country"), dataset.get("division")
    if (dataset.get("schema") != SCHEMA or key not in CONFIG
        or dataset.get("currency") != "EUR" or dataset.get("unit") != "million"
        or not parse_date(dataset.get("review_date"))):
        raise ValueError("Invalid season-market dataset")
    code, _, aliases = CONFIG[key]
    sporting_country = sporting.get("country")
    # The earlier Germany-only archive predates the country field; its exact
    # schema identifies the country. Never accept a contradictory country.
    if sporting_country is None and sporting.get("schema") == "academy-germany-sporting-history-v1":
        sporting_country = "DE"
    if dataset.get("competition_code") != code or sporting_country != key[0]:
        raise ValueError("Competition mismatch")
    if not parse_date(sporting.get("review_date")):
        raise ValueError("Unknown sporting archive review date")
    if key in (("NO",1),("CY",1),("MA",1),("DZ",1),("WA",1)):
        from .regional_d1_documentary import summarize
        summarize(sporting)
    if key in (("JP",1),("BR",1),("AR",1)):
        from .calendar_d1_documentary import summarize
        summarize(sporting)
    out = []
    counts = Counter((b.get("season_start"),b.get("effective_date")) for b in dataset["observations"])
    for block in dataset["observations"]:
        year = block.get("season_start")
        rows = block.get("rows")
        effective = block.get("effective_date")
        kind = block.get("source_kind")
        stamp = parse_date(effective)
        dated = kind == "dated_market_value"
        valid_kind = ((kind == "season_page_total_market_value" and effective is None) or
                      (dated and stamp is not None and type(year) is int
                       and date(year,7,1) <= stamp < date(year+1,7,1)
                       and stamp <= parse_date(dataset["review_date"])))
        block_code = code
        if key == ("AR",1):
            if type(year) is not int or not 2022 <= year <= 2026:
                raise ValueError("Invalid Argentina season")
            block_code, phase = ("AR1N","liga_profesional") if year <= 2024 else ("ARG1","apertura")
            if (block.get("competition_code"),block.get("source_phase")) != (block_code,phase):
                raise ValueError("Wrong Argentina competition or phase")
        if (type(year) is not int or counts[year,effective] != 1
            or not valid_kind
            or (key in (("CN",1),("NO",1),("JP",1),("BR",1),("AR",1)) and (dated or block.get("displayed_season") != year))
            or (key == ("JP",1) and year not in range(2021,2026))
            or (key == ("BR",1) and year not in range(2022,2027))
            or not source_matches(block.get("source_url"), block_code, year, effective)
            or not isinstance(rows, list)):
            raise ValueError("Invalid or duplicate market comparison season")
        values = {}
        for pair in rows:
            if (not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[0], str)
                or not pair[0].strip() or type(pair[1]) not in (int,float)
                or not isfinite(pair[1]) or pair[1] <= 0):
                raise ValueError("Invalid market observation")
            name = canonical(pair[0], aliases)
            if name in values:
                raise ValueError("Duplicate market club identity")
            values[name] = pair[1]
        tables = [t for t in sporting.get("seasons", []) if t.get("season_start") == year
                  and t.get("division") == key[1]
                  and (t.get("stage") in ("regular_stage","regular_season")
                       or (key == ("AR",1) and year >= 2025 and t.get("stage") == "annual_regular_group_stages")
                       or (key == ("CN",1) and year == 2021 and t.get("stage") == "overall_final"
                           and len(t.get("rows",[])) == 16 and all(r.get("played") == 22 for r in t["rows"]))
                       or (key in (("IT",1),("ES",1)) and t.get("stage") is None and len(t.get("rows",[])) == 20
                           and all(r.get("played") == 38 for r in t["rows"]))
                       or (key == ("DE",1) and t.get("stage") is None and len(t.get("rows",[])) == 18
                           and all(r.get("played") == 34 for r in t["rows"])))
                  and t.get("source_type") in ("official_final_table","secondary_final_table")]
        if key == ("EN",2):
            tables = [t for t in tables if len(t.get("rows",[])) == 24
                      and all(r.get("played") == 46 and type(r.get("rank")) is int for r in t["rows"])
                      and {r["rank"] for r in t["rows"]} == set(range(1,25))]
        if key in (("FR",2),("DE",2),("ES",2),("IT",2)):
            # Use the same exact independent source contract as final ranks.
            from .official_final_evidence import ROUND_ROBIN_SOURCES
            contract = ROUND_ROBIN_SOURCES.get((*key,year))
            tables = []
            if contract:
                _, stage, kind, n, url = contract
                for t in sporting.get("seasons", []):
                    if (t.get("season_start"), t.get("division"), t.get("stage"),
                        t.get("source_type"), t.get("source_url")) != (year,2,stage,kind,url):
                        continue
                    rs = t.get("rows",[])
                    if (len(rs) == n and all(r.get("played") == 2*(n-1)
                        and type(r.get("rank")) is int for r in rs)
                        and {r["rank"] for r in rs} == set(range(1,n+1))):
                        tables.append(t)
        historical = [r.get("club") for r in tables[0]["rows"]] if len(tables) == 1 else []
        historic_set = set(historical)
        raw_values = dict(values)
        row_sources = {club:block["source_url"] for club in values}
        supplements = block.get("supplemental_rows",[])
        # Reconstruct only from dated detailed tables specifying the historical
        # league and exact effective date, with an independent complete roster.
        # This is evidence collection, not adding the second division to scope.
        if supplements:
            if (not dated or key not in SUPPLEMENTAL_COMPETITIONS
                or len(historical)<2 or len(historic_set)!=len(historical)
                or block.get("source_access")!="direct_browser_visible_dated_table"):
                raise ValueError("Invalid supplemental dated comparison")
            alternate_code,historic_league=SUPPLEMENTAL_COMPETITIONS[key]
            for r in supplements:
                name=canonical(r.get("club"),aliases)
                val=r.get("eur_m")
                url=r.get("source_url")
                if (name not in historic_set or name in values or
                    type(val) not in (int,float) or not isfinite(val) or val<=0 or
                    r.get("effective_date")!=effective or r.get("league_at_date")!=historic_league or
                    r.get("source_access")!="direct_browser_visible_detailed_dated_table" or
                    not source_matches(url,alternate_code,year,effective) or
                    urlparse(url).path.rstrip("/").split("/")[-2:]!=["plus","1"]):
                    raise ValueError("Invalid, duplicate or wrong-division supplemental observation")
                values[name]=val
                row_sources[name]=url
            # Explicitly drop only nonmembers identified by independent sporting archive.
            values={club:val for club,val in values.items() if club in historic_set}
        roster_match = (len(historical) >= 2 and len(historic_set) == len(historical)
                        and historic_set == set(values))
        ranked = []
        for club,value in values.items():
            above = sum(v > value for v in values.values())
            equal = sum(v == value for v in values.values())
            ranked.append({"club":club, "eur_m":value, "row_source_url":row_sources[club],
                "rank_min":above+1 if roster_match else None,
                "rank_max":above+equal if roster_match else None})
        out.append({"country":key[0],"division":key[1],"season_start":year,
                    "source_url":block["source_url"],"source_access":block.get("source_access"),
                    "source_phase":block.get("source_phase"),
                    "review_date":max(dataset["review_date"], sporting["review_date"]),
                    "effective_date":effective,"source_kind":kind,"historical_roster_matches_archive":roster_match,
                    "sporting_roster_source":tables[0]["source_url"] if len(tables)==1 else None,
                    "market_clubs":len(values),"sporting_clubs":len(historical),
                    "missing_clubs":sorted(historic_set-set(values)),
                    "raw_missing_clubs":sorted(historic_set-set(raw_values)),
                    "raw_extra_clubs":sorted(set(raw_values)-historic_set),
                    "reconstructed_from_supplements":bool(supplements),
                    "prior_source_roster_conflict": bool(block.get("previous_indexed_observation") and
                        {canonical(pair[0],aliases) for pair in block["previous_indexed_observation"]["rows"]} != set(raw_values)),
                    "extra_clubs":sorted(set(values)-set(historical)),
                    "rows":ranked,"dated_relative_certified":False})
    return sorted(out, key=lambda x:x["season_start"])


def load(root=ROOT):
    output = []
    for path in sorted((root/"docs").glob("*transfermarkt-season-totals-*.json")):
        data=json.loads(path.read_text())
        key=data.get("country"),data.get("division")
        if key not in CONFIG:
            raise ValueError("Unmapped seasonal comparison competition")
        sporting=json.loads((root/"experiments/academy"/CONFIG[key][1]).read_text())
        if key == ("CN",1):
            split = json.loads((root/"experiments/academy/china_2021_sporting_history.json").read_text())
            if (split.get("country"), split.get("review_date")) != ("CN","2026-12-29"):
                raise ValueError("Invalid China 2021 split archive")
            sporting = {**sporting, "review_date":max(sporting["review_date"],split["review_date"]),
                        "seasons":sporting["seasons"] + split["seasons"]}
        output.extend(compare(data,sporting))
    keys=[(r["country"],r["division"],r["season_start"],r["effective_date"]) for r in output]
    if len(set(keys))!=len(keys):
        raise ValueError("Duplicate seasonal comparison archives")
    return output


def for_club(tables,country,division,names,years,cutoff):
    aliases=CONFIG.get((country,division),(None,None,{}))[2]
    targets={canonical(n,aliases) for n in names}
    output=[]
    for t in tables:
        if ((t["country"],t["division"])!=(country,division)
            or t["season_start"] not in years or t["review_date"]>cutoff):
            continue
        rows=[r for r in t["rows"] if r["club"] in targets]
        if len(rows)==1:
            output.append(dict(rows[0],season_start=t["season_start"],source_url=t["source_url"],
                review_date=t["review_date"],effective_date=t["effective_date"],source_kind=t["source_kind"],
                source_access=t["source_access"],source_phase=t.get("source_phase"),
                historical_roster_matches_archive=t["historical_roster_matches_archive"],
                comparison_clubs=t["market_clubs"],
                missing_historical_clubs=t["missing_clubs"], extra_non_historical_clubs=t["extra_clubs"],
                prior_source_roster_conflict=t["prior_source_roster_conflict"],
                raw_missing_clubs=t["raw_missing_clubs"],raw_extra_clubs=t["raw_extra_clubs"],
                reconstructed_from_supplements=t["reconstructed_from_supplements"],dated_relative_certified=False))
    return sorted(output,key=lambda r:r["season_start"])
