"""Exact season-specific new D1 documentary worklists; never production mapping."""
from .d2_scope import SEASON, REVIEWED, CACHE_SOURCE

DOCUMENTARY = {
    'l_49Zmno': {
        'division': 'dk.1', 'country': 'DEN',
        'roster_source': 'https://dbu.dk/resultater/hold/18052_506118/stilling',
        'rules_sources': ['https://cms.divisionsforeningen.dk/assets/9594e52f-ba79-4e16-bb11-44e7f89e2344'],
        'rules_note': 'Rule 5.3: 22 rounds then championship and survival groups of six, 10 rounds with all points/goals carried. Final 11–12 relegated; rank 7 normally contests the final UEFA berth via a playoff (cup exception). No single league-rank proxy for Champions League or TOP.',
        'matches_in_snapshot': 102,
        'roster': {
            't_4eVDVk': ('Viborg','Viborg'),
            't_0CWBdu': ('OB','OB'),
            't_0rrO78': ('AGF','AGF'),
            't_4Mrl3A': ('Brøndby IF','Brøndby IF'),
            't_3W62M7': ('Sønderjyske','Sønderjyske Fodbold'),
            't_0b9L5I': ('FC Midtjylland','FC Midtjylland'),
            't_4eCFHQ': ('FC København','F.C. København'),
            't_0tDIZ5': ('Lyngby','Lyngby BK'),
            't_4POeZG': ('AC Horsens','AC Horsens'),
            't_4L4qT5': ('Nordsjælland','FC Nordsjælland'),
            't_4EBz7e': ('Randers FC','Randers FC'),
            't_3rFzZU': ('Silkeborg','Silkeborg IF'),
        },
        # Match counts and integer aggregate goals agree with 17-round DBU table.
        # This is not a match-by-match or event-timing independent audit.
        'aggregate_goals_checked': True,
        'aggregate_snapshot_source': CACHE_SOURCE,
        # exact team ID: (official matches, goals for, against; provider rounded rates)
        'aggregate_comparison': {
            't_4eVDVk': (17,28,15,1.647,0.882), 't_0CWBdu': (17,22,23,1.294,1.353),
            't_0rrO78': (17,26,24,1.529,1.412), 't_4Mrl3A': (17,26,26,1.529,1.529),
            't_3W62M7': (17,21,38,1.235,2.235), 't_0b9L5I': (17,34,18,2,1.059),
            't_4eCFHQ': (17,31,19,1.824,1.118), 't_0tDIZ5': (17,22,35,1.294,2.059),
            't_4POeZG': (17,28,27,1.647,1.588), 't_4L4qT5': (17,32,20,1.882,1.176),
            't_4EBz7e': (17,17,29,1,1.706), 't_3rFzZU': (17,20,33,1.176,1.941),
        },
    },
}
DOCUMENTARY_D1 = {lid:info['division'] for lid,info in DOCUMENTARY.items()}

def review_scope(identity, day):
    """Known new D1 leagues stay documentary-only, even for an unmatched identity."""
    info=DOCUMENTARY.get(identity.get('league_id'))
    if info is None:
        return None
    h,a=identity.get('home_team_id'),identity.get('away_team_id')
    valid=(identity.get('season')==SEASON and REVIEWED<=day<'2027-07-01'
           and h!=a and h in info['roster'] and a in info['roster'])
    return {'status':'documentary_only' if valid else 'unverified_identity',
            'division':info['division'], 'season':SEASON,
            'reviewed_date':REVIEWED, 'source_url':info['roster_source'],
            'rules_sources':info['rules_sources'] if valid else [],
            'rules_note':info['rules_note'] if valid else None}
