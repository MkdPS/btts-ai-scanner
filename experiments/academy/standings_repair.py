"""Reviewed standings-only supplement. Never inject into the provider archive."""
from datetime import datetime, timezone

LEAGUE = "l_4QexZg"
SEASON = "2026/2027"
VERIFIED_AT = datetime(2026, 12, 27, 5, 56, tzinfo=timezone.utc)
SOURCES = (
    "https://diadejogo.pt/liga/calendario",
    "https://www.bdfutbol.com/t/tpor2026-27.html",
    "https://www.rtp.pt/noticias/desporto/1a-liga/nacional/calendario",
    "https://www.ligaportugal.pt/news/28235/estoril-praia-fc-famalicao-to-kick-off-the-202627-liga-portugal-betclic-season",
)
# Date, existing PitchAPI team identities (not match IDs), names, final score.
RESULTS = (
    ("2026-08-07", "t_0V3djZ", "Estoril", "t_3cfbYN", "Famalicão", 1, 1),
    ("2026-08-08", "t_191XJT", "Marítimo", "t_4M4lCK", "Casa Pia AC", 1, 0),
    ("2026-08-08", "t_2S7UQI", "Vitória de Guimarães", "t_0LVHGt", "Arouca", 0, 1),
    ("2026-08-08", "t_4JHbKY", "Estrela da Amadora", "t_1TAfIz", "Sporting CP", 2, 2),
    ("2026-08-09", "t_0dVrhE", "FC Porto", "t_30Ofp1", "Alverca", 2, 0),
    ("2026-08-09", "t_0Mzm1V", "Benfica", "t_4gF23N", "Académico Viseu", 2, 2),
    ("2026-08-09", "t_0t0HHy", "Moreirense", "t_2kXart", "Braga", 2, 2),
    ("2026-08-09", "t_0gXPER", "Gil Vicente", "t_1r1ant", "Rio Ave", 1, 0),
)

SC_LEAGUE = "l_1LMdEO"
SC_VERIFIED_AT = datetime(2026, 12, 27, 12, 5, tzinfo=timezone.utc)
SC_SOURCES = (
    "https://spfl.co.uk/videos?pl=PLGfJRL-9Z9gY&v=pCBnDZdvx4Y",
    "https://www.soccerbase.com/teams/team.sd?teamTabs=results&team_id=512",
    "https://spfl.co.uk/league/premiership/table",
    "https://www.flashscore.fr/classement/O03ldAOr/KEufRGVb/#/KEufRGVb/classements/global/",
)
SC_RESULTS = (
    ("2026-08-03", "t_3k7Fcc", "Celtic", "t_2tSgyi", "Dundee FC", 1, 0),
)


# RFEF concluded the interrupted round-12 match with its 2–2 score.
# This supplement repairs standings only; the raw archive and form stay untouched.
ES2_LEAGUE = "l_3kyHLd"
ES2_VERIFIED_AT = datetime(2027, 1, 1, 20, 48, tzinfo=timezone.utc)
ES2_SOURCES = (
    "https://rfef.es/sites/default/files/sanciones/Resolucion_TFE_AND_2D.pdf?cb=44121d44#page=1",
    "https://www.laliga.com/laliga-hypermotion/resultados/2026-27/jornada-12",
    "https://www.laliga.com/es-FR/partido/temporada-2026-2027-laliga-hypermotion-cd-tenerife-fc-andorra-12",
    "https://www.laliga.com/laliga-hypermotion/clasificacion",
)
ES2_RESULTS = (
    ("2026-11-02", "t_0xIzhj", "Tenerife", "t_4HU7yw", "FC Andorra", 2, 2),
)


def reconcile(lid, season, teams, games, now, cutoff):
    """Return additional results and an audit, or raise on any ambiguity.

    The same home/away pairing is unique in the Portuguese and Spanish regular seasons.
    A later provider backfill supersedes the supplement only if date and score
    agree. No synthetic match identity is generated.
    """
    if (lid, season) == (LEAGUE, SEASON):
        results, verified_at, sources, unique_pair = RESULTS, VERIFIED_AT, SOURCES, True
    elif (lid, season) == (SC_LEAGUE, SEASON):
        # Scotland permits repeated home/away pairings. Match the exact date.
        results, verified_at, sources, unique_pair = SC_RESULTS, SC_VERIFIED_AT, SC_SOURCES, False
    elif (lid, season) == (ES2_LEAGUE, SEASON):
        results, verified_at, sources, unique_pair = ES2_RESULTS, ES2_VERIFIED_AT, ES2_SOURCES, True
    else:
        return [], None
    if now < verified_at:
        raise ValueError("review_not_yet_available")
    additional, confirmed = [], 0
    for day, h, hn, a, an, gf, ga in results:
        if day > cutoff or teams.get(h, {}).get("team_name") != hn or teams.get(a, {}).get("team_name") != an:
            raise ValueError("supplement_identity_or_date_mismatch")
        found = [g for g in games if (g["home_team_id"], g["away_team_id"]) == (h, a) and (unique_pair or g["date"]==day)]
        if found:
            if len(found) != 1 or (found[0]["date"], found[0]["score_home"], found[0]["score_away"]) != (day, gf, ga):
                raise ValueError("supplement_provider_conflict")
            confirmed += 1
            continue
        if any(g["date"] == day and {h, a}.intersection((g["home_team_id"], g["away_team_id"])) for g in games):
            raise ValueError("supplement_team_date_conflict")
        additional.append(dict(date=day, home_team_id=h, away_team_id=a, score_home=gf, score_away=ga))
    return additional, {
        "verified_at": verified_at.isoformat(), "sources": list(sources),
        "supplemented_matches": len(additional), "provider_confirmed_matches": confirmed,
        "scope": "standings_only", **({"issue": "https://github.com/MkdPS/btts-ai-scanner/issues/89"} if lid == LEAGUE else {}),
    }
