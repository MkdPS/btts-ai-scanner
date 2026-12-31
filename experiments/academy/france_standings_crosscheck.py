"""Automatic, read-only domestic leagues archive cross-check.

Flashscore is a dated human-reviewed reference, never scraped or refreshed
automatically here. The optional official API of football-data.org provides a
separate (non-LFP, possibly delayed) reference. Neither promotes an official
stake or selection, even when all rows agree.
"""
import json
from datetime import date, timedelta
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.request import Request, build_opener
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from app.prospective_audit import timestamp
from .complementary_v3 import NoRedirect
from .provider_access_probe import safe_quota
from .provider_standings_probe import numeric

LEAGUE = "l_3FJFUl"
SOURCE = "https://api.football-data.org/v4/competitions/FL1/standings"
REFERENCE = Path(__file__).resolve().parents[2] / "docs/france-current-table-crosscheck-2026-12-27.json"
FIELDS = ("played", "wins", "draws", "losses", "goals_for", "goals_against", "goal_difference", "points", "administrative_delta")
API_FIELDS = ("playedGames", "won", "draw", "lost", "goalsFor", "goalsAgainst", "goalDifference", "points")
# Exact aliases only; do not guess newly promoted clubs or use fuzzy matches.
ALIASES = {
    "Paris Saint-Germain": ("Paris Saint-Germain FC", "Paris Saint-Germain", "PSG"),
    "Marseille": ("Olympique de Marseille", "Marseille", "OM"),
    "Paris FC": ("Paris FC",),
    "Lyon": ("Olympique Lyonnais", "Lyon", "OL"),
    "Monaco": ("AS Monaco FC", "AS Monaco", "Monaco"),
    "Rennes": ("Stade Rennais FC 1901", "Stade Rennais FC", "Stade Rennais", "Rennes"),
    "Lille": ("Lille OSC", "LOSC Lille", "Lille", "LOSC"),
    "Lorient": ("FC Lorient", "Lorient"),
    "Brest": ("Stade Brestois 29", "Brest"),
    "Lens": ("Racing Club de Lens", "RC Lens", "Lens"),
    "Nice": ("OGC Nice", "Nice"),
    "Toulouse": ("Toulouse FC", "Toulouse"),
    "Le Mans": ("Le Mans FC", "Le Mans"),
    "Troyes": ("Espérance Sportive Troyes Aube Champagne", "ES Troyes AC", "ESTAC Troyes", "Troyes"),
    "Strasbourg": ("RC Strasbourg Alsace", "RC Strasbourg", "Strasbourg"),
    "Auxerre": ("AJ Auxerre", "Auxerre"),
    "Angers": ("Angers SCO", "Angers"),
    "Le Havre": ("Le Havre AC", "Havre AC", "Le Havre"),
}


# The league identifiers belong to the scanner's reviewed scope; provider codes
# are separate. Exact aliases only, with full-roster validation in every case.
@dataclass(frozen=True)
class LeagueSpec:
    league: str
    code: str
    size: int
    aliases: dict
    report_key: str
    cache_key: str
    provider: str = "football_data"
    country: str = ""
    league_names: tuple = ()
    catalogue_season: str = ""
    provider_season_id: int = 0

    @property
    def source(self):
        if self.provider=="apifootball":
            return "https://apiv3.apifootball.com/?"+urlencode({"action":"get_standings","league_id":self.code})
        if self.provider=="sportmonks":
            return f"https://api.sportmonks.com/v3/football/standings/seasons/{self.provider_season_id}"
        return f"https://api.football-data.org/v4/competitions/{self.code}/standings"

FRANCE = LeagueSpec(LEAGUE,"FL1",18,ALIASES,"france_table_crosscheck","football_data_daily_cache")
ENGLAND = LeagueSpec("l_4WFCIZ","PL",20,{
    "Arsenal": ("Arsenal FC","Arsenal"),
    "Manchester City": ("Manchester City FC","Manchester City","Man City"),
    "Brighton & Hove Albion": ("Brighton & Hove Albion FC","Brighton & Hove Albion","Brighton Hove","Brighton"),
    "Liverpool": ("Liverpool FC","Liverpool"),
    "Leeds United": ("Leeds United FC","Leeds United","Leeds"),
    "Aston Villa": ("Aston Villa FC","Aston Villa"),
    "Brentford": ("Brentford FC","Brentford"),
    "Chelsea": ("Chelsea FC","Chelsea"),
    "Hull City": ("Hull City AFC","Hull City","Hull"),
    "Newcastle United": ("Newcastle United FC","Newcastle United","Newcastle"),
    "Tottenham Hotspur": ("Tottenham Hotspur FC","Tottenham Hotspur","Tottenham","Spurs"),
    "AFC Bournemouth": ("AFC Bournemouth","Bournemouth"),
    "Everton": ("Everton FC","Everton"),
    "Nottingham Forest": ("Nottingham Forest FC","Nottingham Forest","Nottingham"),
    "Sunderland": ("Sunderland AFC","Sunderland"),
    "Coventry City": ("Coventry City FC","Coventry City","Coventry"),
    "Manchester United": ("Manchester United FC","Manchester United","Man United","Man Utd"),
    "Fulham": ("Fulham FC","Fulham"),
    "Ipswich Town": ("Ipswich Town FC","Ipswich Town","Ipswich"),
    "Crystal Palace": ("Crystal Palace FC","Crystal Palace"),
},"england_table_crosscheck","football_data_pl_daily_cache")

SPAIN = LeagueSpec("l_0ErfuF","PD",20,{
    "Barcelona": ("FC Barcelona", "Barcelona"),
    "Real Madrid": ("Real Madrid CF", "Real Madrid"),
    "Atlético Madrid": ("Club Atlético de Madrid", "Atlético de Madrid", "Atleti", "Atlético Madrid"),
    "Real Betis": ("Real Betis Balompié", "Real Betis"),
    "Sevilla": ("Sevilla FC", "Sevilla"),
    "Athletic Club": ("Athletic Bilbao", "Athletic Club"),
    "Villarreal": ("Villarreal CF", "Villarreal"),
    "Real Sociedad": ("Real Sociedad de Fútbol", "Real Sociedad"),
    "Deportivo Alavés": ("Alavés", "Deportivo Alavés"),
    "Rayo Vallecano": ("Rayo Vallecano de Madrid", "Rayo Vallecano"),
    "Espanyol": ("RCD Espanyol de Barcelona", "RCD Espanyol", "Espanyol"),
    "Racing Santander": ("Real Racing Club de Santander", "Racing Club de Santander", "Real Racing Club", "Racing Santander"),
    "Osasuna": ("CA Osasuna", "Osasuna"),
    "Deportivo A Coruña": ("RC Deportivo de La Coruña", "RC Deportivo", "Deportivo La Coruña", "Deportivo", "Deportivo A Coruña"),
    "Valencia": ("Valencia CF", "Valencia"),
    "Getafe": ("Getafe CF", "Getafe"),
    "Celta Vigo": ("RC Celta de Vigo", "Celta de Vigo", "Celta", "Celta Vigo"),
    "Levante": ("Levante UD", "Levante"),
    "Elche": ("Elche CF", "Elche"),
    "Málaga": ("Málaga CF", "Málaga"),
},"spain_table_crosscheck","football_data_pd_daily_cache")
GERMANY = LeagueSpec("l_1Isor4","BL1",18,{
    "Bayer Leverkusen": ("Bayer 04 Leverkusen", "Leverkusen", "Bayer Leverkusen"),
    "Borussia Dortmund": ("Dortmund", "Borussia Dortmund"),
    "Freiburg": ("SC Freiburg", "Freiburg"),
    "Bayern München": ("FC Bayern München", "Bayern", "Bayern München"),
    "RB Leipzig": ("RasenBallsport Leipzig", "RB Leipzig"),
    "Augsburg": ("FC Augsburg", "Augsburg"),
    "Eintracht Frankfurt": ("Frankfurt", "Eintracht Frankfurt"),
    "Elversberg": ("SV 07 Elversberg", "SV Elversberg", "Elversberg"),
    "Werder Bremen": ("SV Werder Bremen", "Bremen", "Werder Bremen"),
    "Hoffenheim": ("TSG 1899 Hoffenheim", "TSG Hoffenheim", "Hoffenheim"),
    "VfB Stuttgart": ("Stuttgart", "VfB Stuttgart"),
    "1. FC Köln": ("FC Köln", "Köln", "1. FC Köln"),
    "Hamburger SV": ("Hamburg", "Hamburger SV"),
    "Mainz 05": ("1. FSV Mainz 05", "FSV Mainz 05", "Mainz", "Mainz 05"),
    "Schalke 04": ("FC Schalke 04", "Schalke", "Schalke 04"),
    "Paderborn": ("SC Paderborn 07", "SC Paderborn", "Paderborn"),
    "Union Berlin": ("1. FC Union Berlin", "Union Berlin"),
    "Borussia Mönchengladbach": ("Mönchengladbach", "Gladbach", "Borussia Mönchengladbach"),
},"germany_table_crosscheck","football_data_bl1_daily_cache")
ITALY = LeagueSpec("l_0ALvwF","SA",20,{
    "Lazio": ("SS Lazio", "Lazio"),
    "Inter": ("FC Internazionale Milano", "Internazionale", "Inter Milan", "Inter"),
    "Milan": ("AC Milan", "Milan"),
    "Roma": ("AS Roma", "Roma"),
    "Como": ("Como 1907", "Como"),
    "Frosinone": ("Frosinone Calcio", "Frosinone"),
    "Juventus": ("Juventus FC", "Juventus"),
    "Bologna": ("Bologna FC 1909", "Bologna FC", "Bologna"),
    "Atalanta": ("Atalanta BC", "Atalanta"),
    "Napoli": ("SSC Napoli", "Napoli"),
    "Torino": ("Torino FC", "Torino"),
    "Monza": ("AC Monza", "Monza"),
    "Genoa": ("Genoa CFC", "Genoa"),
    "Cagliari": ("Cagliari Calcio", "Cagliari"),
    "Sassuolo": ("US Sassuolo Calcio", "Sassuolo"),
    "Lecce": ("US Lecce", "Lecce"),
    "Udinese": ("Udinese Calcio", "Udinese"),
    "Fiorentina": ("ACF Fiorentina", "Fiorentina"),
    "Parma": ("Parma Calcio 1913", "Parma"),
    "Venezia": ("Venezia FC", "Venezia"),
},"italy_table_crosscheck","football_data_sa_daily_cache")
PORTUGAL = LeagueSpec("l_4QexZg","PPL",18,{
    "FC Porto": ("Porto", "FC Porto"),
    "Benfica": ("Sport Lisboa e Benfica", "SL Benfica", "Benfica"),
    "Sporting CP": ("Sporting Clube de Portugal", "Sporting", "Sporting CP"),
    "Santa Clara": ("CD Santa Clara", "Santa Clara"),
    "Braga": ("Sporting Clube de Braga", "SC Braga", "Braga"),
    "Gil Vicente": ("Gil Vicente FC", "Gil Vicente"),
    "Arouca": ("FC Arouca", "Arouca"),
    "Académico Viseu": ("Académico de Viseu FC", "Académico Viseu FC", "Académico de Viseu", "Académico Viseu"),
    "Alverca": ("FC Alverca", "Alverca"),
    "Famalicão": ("FC Famalicão", "Famalicão"),
    "Nacional": ("CD Nacional", "Nacional"),
    "Moreirense": ("Moreirense FC", "Moreirense"),
    "Vitória de Guimarães": ("Vitória SC", "Vitória Guimarães", "Vitória Sport Clube", "Vitória de Guimarães"),
    "Estrela da Amadora": ("CF Estrela da Amadora", "CF Estrela Amadora", "Estrela Amadora", "Estrela da Amadora"),
    "Rio Ave": ("Rio Ave FC", "Rio Ave"),
    "Casa Pia AC": ("Casa Pia", "Casa Pia AC"),
    "Marítimo": ("CS Marítimo", "Marítimo"),
    "Estoril": ("GD Estoril Praia", "Estoril Praia", "Estoril"),
},"portugal_table_crosscheck","football_data_ppl_daily_cache")
NETHERLANDS = LeagueSpec("l_4H43wr","DED",18,{
    "PSV Eindhoven": ("PSV Eindhoven","PSV"),
    "Ajax": ("AFC Ajax","Ajax Amsterdam","Ajax"),
    "SC Heerenveen": ("SC Heerenveen","Heerenveen"),
    "FC Twente": ("FC Twente","FC Twente '65","Twente"),
    "AZ Alkmaar": ("AZ Alkmaar","AZ"),
    "Feyenoord": ("Feyenoord Rotterdam","Feyenoord"),
    "Fortuna Sittard": ("Fortuna Sittard","Fortuna"),
    "FC Groningen": ("FC Groningen","Groningen"),
    "NEC Nijmegen": ("NEC Nijmegen","N.E.C. Nijmegen","NEC","N.E.C."),
    "Go Ahead Eagles": ("Go Ahead Eagles",),
    "Excelsior": ("SBV Excelsior","Excelsior Rotterdam","Excelsior"),
    "FC Utrecht": ("FC Utrecht","Utrecht"),
    "Cambuur": ("SC Cambuur","Cambuur Leeuwarden","Cambuur"),
    "PEC Zwolle": ("PEC Zwolle","Zwolle"),
    "Sparta Rotterdam": ("Sparta Rotterdam","Sparta"),
    "Telstar": ("SC Telstar","Telstar"),
    "ADO Den Haag": ("ADO Den Haag","ADO"),
    "Willem II": ("Willem II Tilburg","Willem II"),
},"netherlands_table_crosscheck","football_data_ed_daily_cache")
CHAMPIONSHIP = LeagueSpec("l_4DWyTT","ELC",24,{
    "Middlesbrough": ("Middlesbrough FC","Middlesbrough"),
    "Stoke City": ("Stoke City FC","Stoke City"),
    "Wolverhampton Wanderers": ("Wolverhampton Wanderers FC","Wolverhampton Wanderers","Wolverhampton","Wolves"),
    "West Bromwich Albion": ("West Bromwich Albion FC","West Bromwich Albion","West Brom"),
    "Birmingham City": ("Birmingham City FC","Birmingham City"),
    "Southampton": ("Southampton FC","Southampton"),
    "West Ham United": ("West Ham United FC","West Ham United","West Ham"),
    "Swansea City": ("Swansea City AFC","Swansea City FC","Swansea City","Swansea"),
    "Sheffield United": ("Sheffield United FC","Sheffield United","Sheffield Utd"),
    "Norwich City": ("Norwich City FC","Norwich City","Norwich"),
    "Wrexham": ("Wrexham AFC","Wrexham"),
    "Queens Park Rangers": ("Queens Park Rangers FC","Queens Park Rangers","QPR"),
    "Bolton Wanderers": ("Bolton Wanderers FC","Bolton Wanderers","Bolton"),
    "Blackburn Rovers": ("Blackburn Rovers FC","Blackburn Rovers","Blackburn"),
    "Cardiff City": ("Cardiff City FC","Cardiff City","Cardiff"),
    "Portsmouth": ("Portsmouth FC","Portsmouth"),
    "Millwall": ("Millwall FC","Millwall"),
    "Charlton Athletic": ("Charlton Athletic FC","Charlton Athletic","Charlton"),
    "Lincoln City": ("Lincoln City FC","Lincoln City","Lincoln"),
    "Watford": ("Watford FC","Watford"),
    "Derby County": ("Derby County FC","Derby County"),
    "Burnley": ("Burnley FC","Burnley"),
    "Bristol City": ("Bristol City FC","Bristol City"),
    "Preston North End": ("Preston North End FC","Preston North End","Preston"),
},"championship_table_crosscheck","football_data_elc_daily_cache")
SPECS=(FRANCE,ENGLAND,SPAIN,GERMANY,ITALY,PORTUGAL,NETHERLANDS,CHAMPIONSHIP)

# The IDs and catalogue season were observed using the account on 2026-12-30.
# Exact aliases and the full roster must still reconcile; playoffs are not assumed.
BELGIUM = LeagueSpec("l_2L6d1F","63",18,{
    "Union St.Gilloise": ("Union St.Gilloise","Union Saint-Gilloise","Union SG","Royale Union Saint-Gilloise"),
    "Club Brugge": ("Club Brugge","Club Brugge KV","Club Brugge K.V."),
    "Anderlecht": ("Anderlecht","RSC Anderlecht"),
    "Gent": ("Gent","KAA Gent"),
    "Sporting Charleroi": ("Sporting Charleroi","Charleroi","Royal Charleroi SC"),
    "Genk": ("Genk","KRC Genk"),
    "SK Beveren": ("SK Beveren","Beveren","Waasland-Beveren"),
    "Standard Liège": ("Standard Liège","Standard Liege","Standard","Standard de Liège"),
    "Lommel": ("Lommel","Lommel SK"),
    "Zulte Waregem": ("Zulte Waregem","SV Zulte Waregem"),
    "Cercle Brugge": ("Cercle Brugge","Cercle Brugge KSV"),
    "Westerlo": ("Westerlo","KVC Westerlo"),
    "St.Truiden": ("St.Truiden","St. Truiden","St Truiden","Sint-Truiden","Sint-Truidense VV","STVV"),
    "OH Leuven": ("OH Leuven","Oud-Heverlee Leuven","Oud Heverlee Leuven","Leuven"),
    "Royal Antwerp": ("Royal Antwerp","Antwerp","Royal Antwerp FC"),
    "KV Mechelen": ("KV Mechelen","Mechelen"),
    "RAAL La Louvière": ("RAAL La Louvière","RAAL La Louviere","La Louvière","La Louviere"),
    "Kortrijk": ("Kortrijk","KV Kortrijk"),
},"belgium_table_crosscheck","apifootball_be_daily_cache","apifootball","Belgium",
("First Division A","Jupiler Pro League","Pro League"),"2026/2027")
SWITZERLAND = LeagueSpec("l_4d6Bwl","308",12,{
    "Lugano": ("Lugano","FC Lugano"),
    "Young Boys": ("Young Boys","BSC Young Boys"),
    "Sion": ("Sion","FC Sion"),
    "St. Gallen": ("St. Gallen","St.Gallen","St Gallen","FC St. Gallen","FC Sankt Gallen"),
    "FC Zürich": ("FC Zürich","FC Zurich","Zürich","Zurich"),
    "Luzern": ("Luzern","FC Luzern","Lucerne"),
    "Servette": ("Servette","Servette FC"),
    "Thun": ("Thun","FC Thun"),
    "Grasshopper": ("Grasshopper","Grasshoppers","Grasshopper Club Zürich","Grasshopper Club Zurich"),
    "FC Vaduz": ("Vaduz","FC Vaduz"),
    "Basel": ("Basel","FC Basel","FC Basel 1893"),
    "Lausanne": ("Lausanne","Lausanne Sport","Lausanne-Sport","FC Lausanne-Sport"),
},"switzerland_table_crosscheck","apifootball_ch_daily_cache","apifootball","Switzerland",
("Super League",),"2026/2027")
ALTERNATIVE_SPECS=(BELGIUM,SWITZERLAND)
DENMARK = LeagueSpec("l_49Zmno","271",12,{
    "FC Midtjylland": ("FC Midtjylland","Midtjylland"),
    "FC København": ("FC København","København","FC Copenhagen","Copenhagen"),
    "Viborg": ("Viborg","Viborg FF"),
    "Nordsjælland": ("Nordsjælland","FC Nordsjælland"),
    "OB": ("OB","Odense BK","Odense Boldklub"),
    "Brøndby IF": ("Brøndby IF","Brøndby"),
    "AGF": ("AGF","AGF Aarhus","Aarhus GF"),
    "AC Horsens": ("AC Horsens","Horsens"),
    "Randers FC": ("Randers FC","Randers"),
    "Silkeborg": ("Silkeborg","Silkeborg IF"),
    "Lyngby": ("Lyngby","Lyngby BK"),
    "Sønderjyske": ("Sønderjyske","SønderjyskE","Sønderjyske Fodbold"),
},"denmark_table_crosscheck","sportmonks_dk_daily_cache","sportmonks","Denmark",
("Superliga",),"2026/2027",27897)
SPORTMONKS_SPECS=(DENMARK,)
# Observed in the authenticated Belgian league 63 response on 2026-12-30.
# Bind abbreviated names to their provider IDs as well as the league scope.
BE_REVIEWED_NAMES={(1373,"Royale Union SG"):"Union St.Gilloise",
                   (148,"St. Liege"):"Standard Liège",
                   (1364,"Waregem"):"Zulte Waregem"}


class ValidationFailure(ValueError):
    """Fixed internal validation reason, never an exception from third-party input."""


def require(condition, reason):
    if not condition:
        raise ValidationFailure(reason)

def validate(rows,size=18):
    require(isinstance(rows,list) and len(rows)==size, "incomplete_table")
    require(len({x["team_id"] for x in rows})==size, "duplicate_club")
    for x in rows:
        require(all(type(x.get(k)) is int for k in FIELDS), "non_integer_stat")
        require(0<=x["played"]<=2*(size-1) and all(x[k]>=0 for k in FIELDS[:6]), "invalid_stat")
        require(x["wins"]+x["draws"]+x["losses"]==x["played"], "invalid_wdl")
        require(x["goals_for"]-x["goals_against"]==x["goal_difference"], "invalid_goal_difference")
        require(x["points"]==3*x["wins"]+x["draws"]+x["administrative_delta"], "invalid_points")
    require(sum(x["played"] for x in rows)%2==0 and sum(x["draws"] for x in rows)%2==0
        and sum(x["wins"]-x["losses"] for x in rows)==0
        and sum(x["goal_difference"] for x in rows)==0, "inconsistent_table_totals")
    return {x["team_id"]:x for x in rows}

def compare(archive, reference,size=18):
    a,b=validate(archive,size),validate(reference,size)
    require(set(a)==set(b),"roster_mismatch")
    differences=[]
    for tid, r in b.items():
        fields=[k for k in FIELDS if a[tid][k]!=r[k]]
        if "rank" in r and not a[tid]["rank_min"]<=r["rank"]<=a[tid]["rank_max"]:
            fields.append("rank")
        if fields:
            differences.append({"team_id":tid,"fields":fields,"archive":{k:([a[tid]["rank_min"],a[tid]["rank_max"]] if k=="rank" else a[tid][k]) for k in fields},
                                "reference":{k:r[k] for k in fields}})
    return {"matching_clubs":len(a)-len(differences),"differences":differences,
            "reference_ahead_clubs":[tid for tid,r in b.items() if r["played"]>a[tid]["played"]]}

def classify_differences(check, local, now, league=LEAGUE):
    """Explain reviewed point deductions without changing either reference."""
    reviewed, unexplained = [], []
    adjustments = local.get("administrative_adjustments") or []
    for diff in check["differences"]:
        tid = diff["team_id"]
        matched = []
        if set(diff["fields"]) == {"points", "administrative_delta"}:
            delta = diff["archive"]["administrative_delta"]
            for item in adjustments:
                if not isinstance(item, dict):
                    continue
                try:
                    effective = date.fromisoformat(item["effective_date"])
                    reviewed_date = date.fromisoformat(item["reviewed_date"])
                except (KeyError, ValueError, TypeError):
                    continue
                if (item.get("league_id") == league and item.get("season") == local["season"]
                        and item.get("team_id") == tid and item.get("status") == "effective"
                        and type(item.get("points_delta")) is int and item["points_delta"] == delta
                        and delta < 0 and diff["reference"]["administrative_delta"] == 0
                        and diff["archive"]["points"] - diff["reference"]["points"] == delta
                        and effective <= reviewed_date <= now.date()
                        and isinstance(item.get("sources"), list) and item["sources"]
                        and all(isinstance(url, str) and url.startswith("https://") for url in item["sources"])):
                    matched.append(item)
        if len(matched) == 1:
            diff["kind"] = "reviewed_deduction_not_reflected_by_api"
            reviewed.append(tid)
        else:
            diff["kind"] = "unexplained"
            unexplained.append(tid)
    return {"reviewed_administrative_only_clubs": reviewed,
            "unexplained_difference_clubs": unexplained}


def historical_reference(local, reference, now):
    require(reference["schema"]=="academy-manual-table-crosscheck-v1" and reference["league_id"]==LEAGUE,
            "invalid_reference")
    require(date.fromisoformat(reference["observed_date"])<=now.date(),"future_reference")
    if local["season"]!=reference["season"]:
        return {"status":"historical_season","admission_use":False}
    result=compare(local["standings"], reference["rows"])
    # The reference cannot be regarded as a live feed even when rows still agree.
    a=validate(local["standings"]);b=validate(reference["rows"])
    newer=any(a[t]["played"]>b[t]["played"] for t in a)
    status=("historical_reference_disagrees" if result["reference_ahead_clubs"] else
            "historical_reference_superseded" if newer else "historical_reference_agrees"
            if not result["differences"] else "historical_reference_disagrees")
    return {"status":status,"observed_date":reference["observed_date"],"source":reference["source"],
            "automatic_refresh":False,"admission_use":False,**result}

def fetch_api(token,source=SOURCE,quota=None):
    request = Request(source, headers={"Accept":"application/json","X-Auth-Token":token,
                                       "User-Agent":"FootballAI-Scanner/1.0"})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        if quota is not None:
            quota.update(safe_quota(response.headers))
        require(response.geturl()==source and response.headers.get_content_type()=="application/json","unexpected_response")
        raw=response.read(500001)
        require(len(raw)<=500000,"oversized_response")
    return json.loads(raw)

def checked_ranks(rows,size):
    """Preserve provider ranks, accepting only coherent competition-ranking ties.

    A shared rank must begin at its ordinal slot, contain equal points, and
    consume all subsequent slots. No invented rank or missing club is allowed.
    """
    require(len(rows)==size and all(type(r.get("rank")) is int for r in rows),
            "inconsistent_ranks")
    ordered=sorted(rows,key=lambda r:r["rank"])
    previous=None
    for ordinal,row in enumerate(ordered,1):
        if previous is not None:
            require(previous["points"]>=row["points"],"inconsistent_ranks")
        tied=previous is not None and row["rank"]==previous["rank"]
        if tied:
            require(row["points"]==previous["points"],"inconsistent_ranks")
        else:
            require(row["rank"]==ordinal,"inconsistent_ranks")
        previous=row
    return ordered


def parse_api(payload,local,now,spec=FRANCE):
    require(payload["competition"]["code"]==spec.code and payload["competition"]["type"]=="LEAGUE","wrong_competition")
    season=payload["season"]
    start,end=map(date.fromisoformat,(season["startDate"],season["endDate"]))
    require(start<=now.date()<=end and local["season"]==f"{start.year}/{end.year}","wrong_season")
    totals=[x for x in payload["standings"] if x.get("type")=="TOTAL"]
    # Football-data may attach a nonempty label even to the unique regular-season
    # TOTAL of a LEAGUE. The label is not an identity: insist on the explicit
    # regular-season stage for labeled tables, never accept a GROUP_* subset,
    # and still require exact coverage of all configured local team IDs.
    require(len(totals)==1,"ambiguous_total")
    total=totals[0]
    group,stage=total.get("group"),total.get("stage")
    require((group in (None,"") and stage in (None,"REGULAR_SEASON")) or
            (isinstance(group,str) and bool(group.strip()) and
             not group.strip().upper().startswith("GROUP_") and stage=="REGULAR_SEASON"),
            "ambiguous_total")
    a=validate(local["standings"],spec.size)
    by_name={v["team_name"]:k for k,v in a.items()}
    require(len(by_name)==spec.size,"duplicate_archive_names")
    rows=[]; api_ids=set()
    for r in totals[0]["table"]:
        team=r["team"]
        require(type(team.get("id")) is int and team["id"] not in api_ids,"duplicate_api_team")
        api_ids.add(team["id"])
        names={team.get("name"),team.get("shortName")}
        matches=[name for name in by_name if names.intersection(spec.aliases.get(name,(name,)))]
        require(len(matches)==1,"unknown_or_ambiguous_club")
        vals={k:r[source] for k,source in zip(FIELDS[:-1],API_FIELDS)}
        require(all(type(x) is int for x in vals.values()),"non_integer_stat")
        vals["administrative_delta"]=vals["points"]-3*vals["wins"]-vals["draws"]
        require(type(r.get("position")) is int,"invalid_rank")
        rows.append({"team_id":by_name[matches[0]],"rank":r["position"],**vals})
    validate(rows,spec.size)
    return checked_ranks(rows,spec.size)


def fetch_apifootball(token,source,quota):
    # Credentials never appear in the report's source or exception diagnostics.
    url=source+"&"+urlencode({"APIkey":token})
    request=Request(url,headers={"Accept":"application/json","User-Agent":"FootballAI-Scanner/1.0"})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        quota.update(safe_quota(response.headers))
        require(response.geturl()==url,"unexpected_response")
        raw=response.read(500001)
        require(len(raw)<=500000,"oversized_response")
    return json.loads(raw)

def parse_apifootball(payload,local,spec):
    require(local["season"]==spec.catalogue_season,"wrong_season")
    require(isinstance(payload,list) and len(payload)==spec.size,"incomplete_table")
    a=validate(local["standings"],spec.size)
    by_name={v["team_name"]:k for k,v in a.items()}
    require(len(by_name)==spec.size,"duplicate_archive_names")
    fields=("overall_league_payed","overall_league_W","overall_league_D","overall_league_L",
            "overall_league_GF","overall_league_GA","overall_league_PTS")
    rows=[]; ids=set(); explicit=True
    for raw in payload:
        require(str(raw.get("league_id"))==spec.code and raw.get("country_name")==spec.country
                and raw.get("league_name") in spec.league_names,"wrong_competition")
        period=raw.get("league_season")
        require(period in (None,"",local["season"]),"wrong_season")
        explicit=explicit and period==local["season"]
        require(numeric(raw.get("team_id")) and int(raw["team_id"])>0
                and int(raw["team_id"]) not in ids,"duplicate_api_team")
        ids.add(int(raw["team_id"]))
        matches=[name for name in by_name if raw.get("team_name") in spec.aliases.get(name,(name,))]
        if spec==BELGIUM:
            reviewed=BE_REVIEWED_NAMES.get((int(raw["team_id"]),raw.get("team_name")))
            if reviewed in by_name and reviewed not in matches:
                matches.append(reviewed)
        require(len(matches)==1,"unknown_or_ambiguous_club")
        require(all(numeric(raw.get(k)) for k in (*fields,"overall_league_position")),"non_integer_stat")
        vals={k:int(raw[f]) for k,f in zip(("played","wins","draws","losses","goals_for","goals_against","points"),fields)}
        vals["goal_difference"]=vals["goals_for"]-vals["goals_against"]
        vals["administrative_delta"]=vals["points"]-3*vals["wins"]-vals["draws"]
        rows.append({"team_id":by_name[matches[0]],"rank":int(raw["overall_league_position"]),**vals})
    validate(rows,spec.size)
    return checked_ranks(rows,spec.size),explicit


def fetch_sportmonks(token,source,quota):
    url=source+"?"+urlencode({"api_token":token,"include":"participant;details","per_page":50})
    request=Request(url,headers={"Accept":"application/json","User-Agent":"FootballAI-Scanner/1.0"})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        quota.update(safe_quota(response.headers))
        require(response.geturl()==url,"unexpected_response")
        raw=response.read(500001)
        require(len(raw)<=500000,"oversized_response")
    payload=json.loads(raw)
    # Sportmonks supplies per-entity rate-limit metadata in the JSON body.
    rate=payload.get("rate_limit") if isinstance(payload,dict) else None
    if isinstance(rate,dict):
        for key in ("remaining","resets_in_seconds"):
            value=rate.get(key)
            if type(value) is int and 0<=value<=10**9:
                quota[key]=value
    return payload

# Documented standing type IDs, not inferred from response order.
# https://docs.sportmonks.com/v3/definitions/types/standings
SM_FIELDS={129:"played",130:"wins",131:"draws",132:"losses",
           133:"goals_for",134:"goals_against"}

def sportmonks_name_matches(spec,by_name,pid,name):
    matches=[n for n in by_name if name in spec.aliases.get(n,(n,))]
    # Reviewed provider identity from the 2026-12-31 Danish diagnostic.
    # Do not generalize this alias to another club, competition or season.
    if (spec.league,spec.code,spec.provider_season_id,pid,name)==(
            "l_49Zmno","271",27897,2650,"Lyngby Boldklub") and by_name.get("Lyngby")=="t_0tDIZ5":
        if "Lyngby" not in matches:
            matches.append("Lyngby")
    return matches


def parse_sportmonks(payload,local,spec):
    require(local["season"]==spec.catalogue_season and spec.provider_season_id>0,"wrong_season")
    require(isinstance(payload,dict) and isinstance(payload.get("data"),list)
            and len(payload["data"])==spec.size,"incomplete_table")
    pagination=payload.get("pagination")
    require(pagination is None or (isinstance(pagination,dict) and pagination.get("has_more") is False),
            "incomplete_table")
    a=validate(local["standings"],spec.size)
    by_name={v["team_name"]:k for k,v in a.items()}
    require(len(by_name)==spec.size,"duplicate_archive_names")
    rows=[]; ids=set(); stages=set()
    for raw in payload["data"]:
        require(raw.get("league_id")==int(spec.code) and raw.get("sport_id")==1,"wrong_competition")
        require(raw.get("season_id")==spec.provider_season_id,"wrong_season")
        require(type(raw.get("stage_id")) is int and raw["stage_id"]>0
                and "group_id" in raw and raw["group_id"] is None,"ambiguous_total")
        stages.add(raw["stage_id"])
        team=raw["participant"]
        pid=raw.get("participant_id")
        require(type(pid) is int and pid>0 and team.get("id")==pid and pid not in ids,"duplicate_api_team")
        ids.add(pid)
        matches=sportmonks_name_matches(spec,by_name,pid,team.get("name"))
        require(len(matches)==1,"unknown_or_ambiguous_club")
        require(isinstance(raw.get("details"),list),"invalid_details")
        stats={}
        for detail in raw["details"]:
            tid=detail.get("type_id")
            if tid not in (*SM_FIELDS,179,187):
                continue
            require(type(tid) is int and tid not in stats and numeric(detail.get("value"))
                    and detail.get("standing_id")==raw.get("id"),"invalid_details")
            stats[tid]=int(detail["value"])
        require(all(k in stats for k in SM_FIELDS),"invalid_details")
        require(numeric(raw.get("points")) and numeric(raw.get("position")),"non_integer_stat")
        vals={name:stats[k] for k,name in SM_FIELDS.items()}
        vals["points"]=int(raw["points"])
        vals["goal_difference"]=vals["goals_for"]-vals["goals_against"]
        require(stats.get(179,vals["goal_difference"])==vals["goal_difference"]
                and stats.get(187,vals["points"])==vals["points"],"invalid_details")
        vals["administrative_delta"]=vals["points"]-3*vals["wins"]-vals["draws"]
        rows.append({"team_id":by_name[matches[0]],"rank":int(raw["position"]),**vals})
    require(len(stages)==1,"ambiguous_total")
    validate(rows,spec.size)
    return checked_ranks(rows,spec.size),True


FAILURE_REASONS=frozenset({"incomplete_table","duplicate_club","non_integer_stat","invalid_stat","invalid_wdl",
    "invalid_goal_difference","invalid_points","inconsistent_table_totals","roster_mismatch",
    "unexpected_response","oversized_response","wrong_competition","wrong_season","ambiguous_total",
    "duplicate_archive_names","duplicate_api_team","unknown_or_ambiguous_club","invalid_rank","inconsistent_ranks",
    "invalid_details","authentication_failed","access_denied","rate_limited","http_error",
    "validation_failed","network_error","invalid_payload"})

def safe_unknown_identity(pid,name,token):
    # Only bounded club identities; never raw provider bodies or credential-bearing URLs.
    if type(pid) is not int or not 0<pid<10**10:
        return None
    if (not isinstance(name,str) or not 1<=len(name)<=80 or not any(c.isalpha() for c in name)
            or not all(c.isalpha() or c.isdecimal() or c in " .-'’&()" for c in name)
            or (token and token.casefold() in name.casefold())):
        return {"provider_id":pid}
    return {"provider_id":pid,"name":name}

def sportmonks_unmatched(payload,local,spec,token):
    # Only disclose identities from the expected competition and season.
    data=payload.get("data") if isinstance(payload,dict) else None
    if not isinstance(data,list) or len(data)!=spec.size:
        return []
    by_name={r["team_name"]:r["team_id"] for r in local["standings"]}
    unknown=[]
    for row in data:
        if not isinstance(row,dict) or row.get("league_id")!=int(spec.code) or row.get("season_id")!=spec.provider_season_id:
            return []
        team=row.get("participant")
        if not isinstance(team,dict) or team.get("id")!=row.get("participant_id"):
            return []
        name=team.get("name")
        if len(sportmonks_name_matches(spec,by_name,row.get("participant_id"),name))!=1:
            identity=safe_unknown_identity(row.get("participant_id"),name,token)
            if identity is not None:
                unknown.append(identity)
    return unknown

def cached_failure(record,token):
    if not isinstance(record,dict) or not isinstance(record.get("reason"),str) or record["reason"] not in FAILURE_REASONS or record.get("stage") not in ("fetch","parse","compare"):
        return None
    clean={"stage":record["stage"],"reason":record["reason"]}
    code=record.get("http_status")
    if type(code) is int and 100<=code<=599:
        clean["http_status"]=code
    unknown=record.get("unmatched_clubs")
    if isinstance(unknown,list) and len(unknown)<=24:
        clean["unmatched_clubs"]=[x for r in unknown if isinstance(r,dict)
            if (x:=safe_unknown_identity(r.get("provider_id"),r.get("name"),token)) is not None]
    return clean

def enrich(report,now,token=None,fetch=None,reference=None,previous=None,spec=FRANCE):
    source=spec.source
    # Reuse a single daily attempt, even if an intermediate report is stale.
    # This cache is diagnostic only; compare again against the current archive.
    day=now.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()
    prior=(previous or {}).get(spec.cache_key) if isinstance(previous,dict) else None
    cached=False
    if isinstance(prior,dict) and prior.get("day")==day:
        try:
            observed=timestamp(prior.get("observed_at"))
            cached=bool(observed and observed<=now and observed.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()==day)
        except (ValueError,TypeError,AttributeError):
            pass
    if cached:
        report[spec.cache_key]=prior
    if report.get("status")!="fresh":
        return report
    local=(report.get("current_standings") or {}).get("leagues",{}).get(spec.league)
    result={"official":False,"admission_use":False,"observed_at":now.isoformat(),
            "archive_status":"unavailable","independent_api":{"status":"not_configured","source":source}}
    report[spec.report_key]=result
    if not local:
        return report
    try:
        stamp=timestamp(report["current_standings"]["as_of"])
        require(stamp and stamp<=now and now-stamp<=timedelta(hours=24),"stale_archive")
        validate(local["standings"],spec.size)
        result["archive_status"]="reconciled_internal_totals"
        if spec == FRANCE:
            historical=reference if reference is not None else json.loads(REFERENCE.read_text())
            result["flashscore_reference"]=historical_reference(local,historical,now)
    except (ValueError,TypeError,KeyError,AttributeError,OSError) as exc:
        # Never use a rejected table or a historical reference as current evidence.
        if spec == FRANCE:
            result["flashscore_reference"]={"status":"unavailable"}
    if result["archive_status"]!="reconciled_internal_totals" or not token:
        return report
    # A provider-wide quota exhaustion stops new requests for the Paris day.
    # Preserve existing cached comparisons; do not retry an exhausted token.
    def blocked(container):
        if spec.provider=="football_data":
            from .independent_calendar_v3 import provider_blocked
            if provider_blocked(container,now):
                return True
        return isinstance(container,dict) and any(
            isinstance(record,dict) and record.get("day")==day and record.get("rate_limited") is True
            for record in (container.get(item.cache_key) for item in (*SPECS,*ALTERNATIVE_SPECS,*SPORTMONKS_SPECS) if item.provider==spec.provider))
    if not cached and (blocked(report) or blocked(previous)):
        result["independent_api"]={"status":"unavailable","source":source,"reason":"provider_daily_rate_limit"}
        return report
    explicit=spec.provider=="football_data"
    stage="cache" if cached else "fetch"
    observed_at=prior["observed_at"] if cached else now.isoformat()
    if not cached:
        report[spec.cache_key]={"day":day,"observed_at":observed_at,
            "season":local["season"]}
    try:
        if cached:
            if prior.get("season")!=local["season"] or not isinstance(prior.get("rows"),list):
                result["independent_api"]={"status":"unavailable","source":source,"stage":"cache",
                    "reason":"daily_attempt_consumed","observed_at":observed_at,"cache_hit":True}
                failure=cached_failure(prior.get("failure"),token) if prior.get("season")==local["season"] else None
                if failure is not None:
                    result["independent_api"]["previous_failure"]=failure
                return report
            if spec.provider!="football_data":
                explicit=prior.get("season_explicitly_verified") is True
            rows=prior["rows"]
            rows=checked_ranks(rows,spec.size)
        else:
            quota={}
            try:
                provider_fetch={"football_data":fetch_api,"apifootball":fetch_apifootball,"sportmonks":fetch_sportmonks}[spec.provider]
                payload=fetch(token) if fetch is not None else provider_fetch(token,source,quota)
            finally:
                report[spec.cache_key]["quota"]=quota
                if quota.get("X-RequestsAvailable")==0 or quota.get("remaining")==0:
                    report[spec.cache_key]["rate_limited"]=True
            stage="parse"
            if spec.provider=="apifootball":
                rows,explicit=parse_apifootball(payload,local,spec)
            elif spec.provider=="sportmonks":
                rows,explicit=parse_sportmonks(payload,local,spec)
            else:
                rows=parse_api(payload,local,now,spec)
        stage="compare"
        check=compare(local["standings"],rows,spec.size)
        check.update(classify_differences(check,local,now,spec.league))
        if not cached:
            report[spec.cache_key]["rows"]=rows
            report[spec.cache_key]["season_explicitly_verified"]=explicit
        status="agrees" if not check["differences"] else "disagrees"
        if not explicit:
            status+="_season_unverified"
        result["independent_api"]={"status":status,"season_explicitly_verified":explicit,
            "source":source,"observed_at":observed_at,"checked_at":now.isoformat(),"cache_hit":cached,"source_updated_at":None,
            "may_be_delayed":True,"official":False,"admission_use":False,
            "quota":report[spec.cache_key].get("quota",{}),**check}
        # A newer completed-match count means recent form may be stale. This is
        # only a block; the secondary source never supplies a replacement result.
        ahead=set(check["reference_ahead_clubs"]) if spec.provider=="football_data" else set()
        for row in report.get("rows",[]):
            ident=row.get("research_identity",{})
            if ident.get("league_id")==spec.league and ident.get("season")==local["season"] and ahead.intersection(
                    (ident.get("home_team_id"),ident.get("away_team_id"))):
                row["history_refresh_required"]=True
                row["missing"]=list(dict.fromkeys([*(row.get("missing") or []),"recent_history_refresh"]))
    except HTTPError as exc:
        if not cached:
            report[spec.cache_key]["quota"]=safe_quota(exc.headers or {})
        if exc.code==429 and not cached:
            report[spec.cache_key]["rate_limited"]=True
        # Keep raw exceptions, bodies and headers out of public reports.
        result["independent_api"]={"status":"unavailable","source":source,"stage":stage,
            "reason":{401:"authentication_failed",403:"access_denied",429:"rate_limited"}.get(exc.code,"http_error"),
            "http_status":exc.code}
    except ValidationFailure as exc:
        # Only the fixed literals raised by require() may enter the report.
        reason=str(exc)
        result["independent_api"]={"status":"unavailable","source":source,"stage":stage,
            "reason":reason if reason in FAILURE_REASONS else "validation_failed"}
        if not cached and stage=="parse" and spec.provider=="sportmonks" and reason=="unknown_or_ambiguous_club":
            result["independent_api"]["unmatched_clubs"]=sportmonks_unmatched(payload,local,spec,token)
    except (URLError,OSError,TimeoutError):
        result["independent_api"]={"status":"unavailable","source":source,"stage":stage,"reason":"network_error"}
    except (ValueError,TypeError,KeyError,AttributeError):
        result["independent_api"]={"status":"unavailable","source":source,"stage":stage,"reason":"invalid_payload"}
    if not cached and result["independent_api"]["status"]=="unavailable":
        failure=cached_failure(result["independent_api"],token)
        if failure is not None:
            report[spec.cache_key]["failure"]=failure
    return report
