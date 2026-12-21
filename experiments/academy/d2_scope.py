"""Season-specific Academy D2 routing only, never automatic TOP evidence.

The four additional rosters were reconciled club by club with the public
official league sources on 2026-12-21. The source cache's complete-event flag
is not independent fixture or event verification. A separate dossier is still
needed for every club and match. Do not extend the legacy production mapping.
"""
from app.team_goal_evidence import DIVISIONS

LEGACY_D2 = {lid: code for lid, code in DIVISIONS.items() if code.endswith('.2')}
SEASON = '2026/2027'
REVIEWED = '2026-12-21'
CACHE_SOURCE = 'https://github.com/MkdPS/btts-ai-scanner/blob/59d5ece77dd0c041c7099cf2ed2db718ea3d11c9/data/history.json'

# Explicit aliases, never fuzzy matching; provider ID -> (provider name, official name).
DOCUMENTARY = {
    'l_1rPvVD': {
        'division': 'dk.2', 'country': 'DEN',
        'roster_source': 'https://www.dbu.dk/resultater/pulje/507530/stilling',
        'rules_sources': ['https://cms.divisionsforeningen.dk/assets/9594e52f-ba79-4e16-bb11-44e7f89e2344'],
        'rules_note': 'Rule 5.4: 22 rounds then six-team groups (10 rounds); final ranks 1–2 direct, 11–12 down. No separate promotion barrage.',
        'matches_in_snapshot': 102,
        'roster': {
            't_0IweBQ': ('Vejle Boldklub', 'Vejle Boldklub'), 't_38McNU': ('AB', 'AB'),
            't_21argw': ('AaB', 'AaB'), 't_4ffmoq': ('Hillerød', 'Hillerød Fodbold'),
            't_1rAWxV': ('Hvidovre', 'Hvidovre'), 't_3uP0kJ': ('Vendsyssel', 'Vendsyssel FF'),
            't_1FibhV': ('Esbjerg', 'Esbjerg fB'), 't_0n2j5f': ('Kolding', 'Kolding IF'),
            't_2y8zLm': ('Fredericia', 'FC Fredericia'), 't_06m7pk': ('HB Køge', 'HB Køge'),
            't_21vRfD': ('Hobro', 'Hobro IK'), 't_2Bxdda': ('Aarhus Fremad', 'Aarhus Fremad'),
        },
    },
    'l_4auCPk': {
        'division': 'ch.2', 'country': 'SUI',
        'roster_source': 'https://sfl.ch/de/calendar/spielplan-challengeleague?week=17',
        'rules_sources': ['https://sfl.ch/la-swiss-football-league',
                          'https://sfl.ch/articles/le-club-de-challenge-league-jouera-a-domicile-au-match-aller-du-barrage'],
        'rules_note': '36 rounds; champion directly promoted, second plays D1 11th, tenth relegated; licence required.',
        'matches_in_snapshot': 90,
        'roster': {
            't_3wOoHp': ('Rapperswil-Jona', 'FC Rapperswil-Jona'), 't_3Xhvtm': ('Wil', 'FC Wil 1900'),
            't_3kC4HE': ('Stade-Lausanne-Ouchy', 'FC Stade-Lausanne-Ouchy'), 't_26mVwo': ('Stade Nyonnais', 'FC Stade Nyonnais'),
            't_4MO3yE': ('Xamax', 'Neuchâtel Xamax FCS'), 't_0UrzZ1': ('Kriens', 'SC Kriens'),
            't_3g5OvX': ('Winterthur', 'FC Winterthur'), 't_1d1W6m': ('Yverdon', 'Yverdon Sport FC'),
            't_4BGMbD': ('Etoile Carouge', 'Etoile Carouge FC'), 't_30mNMn': ('Aarau', 'FC Aarau'),
        },
    },
    'l_1pQOHK': {
        'division': 'be.2', 'country': 'BEL',
        'roster_source': 'https://www.proleague.be/fr/cpl-ranking',
        'rules_sources': ['https://www.proleague.be/fr/informations/calendrier-2026-2027-un-duel-de-nouveaux-venus-pour-lancer-la-challenger-pro-league',
                          'https://www.proleague.be/fr/informations/nouveau-format-sans-quota-pour-les-u23-pour-la-challenger-pro-league'],
        'rules_note': 'Champion direct, ranks 2–5 playoff for second ticket, 14–15 relegated. June 2026 announcement supersedes assumption based on 2025 U23 quota. Exact reserve-to-D1 eligibility still needs independent verification.',
        'matches_in_snapshot': 105,
        'roster': {
            't_02U64L': ('Sporting Hasselt', 'Sporting Hasselt'), 't_1XQ7N5': ('FCV Dender EH', 'FCV Dender EH'),
            't_2eN5Dl': ('RFC Seraing', 'RFC Seraing'), 't_30c0tV': ('KSC Lokeren', 'KSC Lokeren'),
            't_1Ko6yX': ('Eupen', 'KAS Eupen'), 't_48QCy0': ('Genk U23', 'Jong Genk'),
            't_3aFEjz': ('Patro Eisden', 'Patro Eisden Maasmechelen'), 't_1TnQ04': ('Anderlecht Futures', 'RSCA Futures'),
            't_3pRuvD': ('Virton', 'Royal Excelsior Virton'), 't_26f7I5': ('K. Lierse SK', 'K. Lierse S.K.'),
            't_2JfyiO': ('Beerschot', 'K. Beerschot VA'), 't_1ekXAt': ('Gent U23', 'Jong KAA Gent'),
            't_09FJQM': ('FC Liège', 'RFC Liège'), 't_1t8HAJ': ('Francs Borains', 'Royal Francs Borains'),
            't_3BwcTq': ('Club Brugge NXT', 'Club NXT'),
        },
        'reserve_ids': ['t_48QCy0','t_1TnQ04','t_1ekXAt','t_3BwcTq'],
    },
    'l_49KZaB': {
        'division': 'nl.2', 'country': 'NED',
        'roster_source': 'https://keukenkampioendivisie.nl/nieuws/heracles-almelo-kroont-zich-tot-periodekampioen-nac-breda-grijpt-tweede-play-offticket',
        'rules_sources': [
            'https://www.knvb.nl/downloads/bestand/30190/promotie--en-degradatieregeling-betaald-voetbal-seizoen-2026-27',
            'https://www.knvb.nl/downloads/bestand/30197/reglement-play-off-promotie-degradatie-2026-27',
            'https://www.knvb.nl/downloads/bestand/30189/pd-beloftenteams-in-1e-en-2e-divisie-en-o21-divisie-1-mannen-2026-27',
        ],
        'rules_note': 'Two highest eligible senior teams promote directly; four period winners and two remaining eligible senior teams enter playoffs with D1 rank 16. Reserves may win the title but cannot promote or enter promotion playoffs; no ordinary sporting relegation of senior first teams (administrative/licensing risks not covered). Separate conditional reserve relegation rules apply.',
        'matches_in_snapshot': 200,
        'roster': {
            't_4dDiSY': ('VVV', 'VVV-Venlo'), 't_1L1Qfc': ('Heracles', 'Heracles Almelo'),
            't_0bRDMy': ('TOP Oss', 'TOP Oss'), 't_0BHTxv': ('NAC Breda', 'NAC Breda'),
            't_47mgEA': ('Vitesse', 'Vitesse'), 't_1DTYDe': ('RKC Waalwijk', 'RKC Waalwijk'),
            't_1FX8vv': ('FC Emmen', 'FC Emmen'), 't_2Piii7': ('Roda JC', 'Roda JC Kerkrade'),
            't_3TAtsz': ('Dordrecht', 'FC Dordrecht'), 't_0y7ALv': ('Ajax II', 'Jong Ajax'),
            't_1bkoP4': ('Den Bosch', 'FC Den Bosch'), 't_1WdjLM': ('Almere City FC', 'Almere City FC'),
            't_11HpMV': ('Helmond Sport', 'Helmond Sport'), 't_1tTa2K': ('De Graafschap', 'De Graafschap'),
            't_4Q3nr6': ('MVV', 'MVV Maastricht'), 't_0euF44': ('Utrecht II', 'Jong FC Utrecht'),
            't_3aIN36': ('PSV II', 'Jong PSV'), 't_2iAXol': ('FC Volendam', 'FC Volendam'),
            't_4KzYeQ': ('AZ II', 'Jong AZ'), 't_1D5YEN': ('Eindhoven', 'FC Eindhoven'),
        },
        'reserve_ids': ['t_0y7ALv', 't_0euF44', 't_3aIN36', 't_4KzYeQ'],
    },
}
DOCUMENTARY_D2 = {lid: info['division'] for lid, info in DOCUMENTARY.items()}
REVIEW_D2 = LEGACY_D2 | DOCUMENTARY_D2
PENDING_D2 = {}


def review_scope(identity, day):
    """Return a review route, not a selection authorization."""
    lid = identity.get('league_id')
    if lid in LEGACY_D2:
        return 'existing_protocol'
    info = DOCUMENTARY.get(lid)
    if not info or identity.get('season') != SEASON or day < REVIEWED:
        return None
    h, a = identity.get('home_team_id'), identity.get('away_team_id')
    if h == a or h not in info['roster'] or a not in info['roster']:
        return None
    return 'documentary_only'

def target_constraints(identity, side, day):
    """Season-specific negative evidence, never present or historical TOP assignment."""
    if (identity.get('league_id') != 'l_49KZaB' or side not in ('home', 'away')
            or review_scope(identity, day) != 'documentary_only'
            or day >= '2027-07-01'):
        return None
    info = DOCUMENTARY['l_49KZaB']
    reserve = identity[side + '_team_id'] in info['reserve_ids']
    return {
        'status': 'negative_rules_only',
        'reserve': reserve,
        'promotion_eligible': False if reserve else None,
        'promotion_playoff_eligible': False if reserve else None,
        'blocked_current_protocol_levels': ['TOP1', 'TOP2', 'TOP3'] if reserve else [],
        'ordinary_sporting_survival_stake_available': None if reserve else False,
        'source_url': info['rules_sources'][0],
    }
