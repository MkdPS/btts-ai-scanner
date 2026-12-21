"""Season-specific Academy D2 routing only, never automatic TOP evidence.

The three additional rosters were reconciled club by club with the public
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
}
DOCUMENTARY_D2 = {lid: info['division'] for lid, info in DOCUMENTARY.items()}
REVIEW_D2 = LEGACY_D2 | DOCUMENTARY_D2
# The Dutch D2 catalogue candidate is a hold only: no D1 admission and no D2
# review routing before all 20 teams and the exact season rules are reconciled.
PENDING_D2 = {'l_49KZaB': 'nl.2'}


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
