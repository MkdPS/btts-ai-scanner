"""Exact season-specific new D1 documentary worklists; never production mapping."""
from .d2_scope import SEASON, REVIEWED, CACHE_SOURCE

DOCUMENTARY = {
    'l_4QexZg': {
        'division': 'pt.1', 'country': 'POR',
        'roster_source': 'https://www.ligaportugal.pt/backoffice/assets/LP_Betclic2026_27_c30243d58d.pdf#page=1',
        'rules_sources': ['https://www.ligaportugal.pt/backoffice/assets/20260701_RC_2026_27_f53785bcd4.pdf'],
        'rules_note': 'Arts 17, 21–22: 18 teams, double round robin, bottom two directly relegated; 16th enters playoff against highest eligible D2 club after first two. No unverified UEFA berth proxy.',
        'matches_in_snapshot': 122,
        'roster': {
            't_2TePe3': ('Santa Clara','Santa Clara'),
            't_2JgxI7': ('Nacional','CD Nacional'),
            't_1TAfIz': ('Sporting CP','Sporting CP'),
            't_2S7UQI': ('Vitória de Guimarães','Vitória SC'),
            't_30Ofp1': ('Alverca','FC Alverca'),
            't_4JHbKY': ('Estrela da Amadora','Estrela Amadora'),
            't_4gF23N': ('Académico Viseu','Académico'),
            't_1r1ant': ('Rio Ave','Rio Ave FC'),
            't_0dVrhE': ('FC Porto','FC Porto'),
            't_0V3djZ': ('Estoril','Estoril Praia'),
            't_0LVHGt': ('Arouca','FC Arouca'),
            't_0t0HHy': ('Moreirense','Moreirense FC'),
            't_3cfbYN': ('Famalicão','FC Famalicão'),
            't_191XJT': ('Marítimo','Marítimo M.'),
            't_4M4lCK': ('Casa Pia AC','Casa Pia AC'),
            't_0Mzm1V': ('Benfica','SL Benfica'),
            't_0gXPER': ('Gil Vicente','Gil Vicente FC'),
            't_2kXart': ('Braga','SC Braga'),
        },
        'aggregate_goals_checked': False,
        'aggregate_validation_status': 'known_discrepancy',
        'aggregate_snapshot_source': CACHE_SOURCE,
        'aggregate_discrepancies': [{
            'team_id': 't_0Mzm1V', 'club': 'SL Benfica',
            'official_source': 'https://www.slbenfica.pt/pt-pt/agora/noticias/2026/12/14/futebol-cronica-benfica-sc-braga-14-jornada-liga-betclic',
            'corroborating_source': 'https://www.ligaportugal.pt/backoffice/assets/Rio_Ave_FC_SL_Benfica_Jornada_15_a3d7f08032.pdf#page=13',
            'official_as_of': '2026-12-14', 'official_matches': 14,
            'official_goals_for': 41, 'official_goals_against': 12,
            'provider_matches': 13, 'provider_goals_for_rate': 3.0, 'provider_goals_against_rate': 0.769,
            'provider_implied_goals_for': 39, 'provider_implied_goals_against': 10,
            'note': 'Unreconciled as-of snapshot 2026-12-21 02:57 UTC, before J15. Other clubs not independently checked. No inferred missing fixture or result.',
        }],
    },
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
            'rules_note':info['rules_note'] if valid else None,
            'aggregate_validation_status': (info.get('aggregate_validation_status', 'aggregate_matched' if info.get('aggregate_goals_checked') else 'not_checked') if valid else 'unverified_identity'),
            'aggregate_discrepancies': info.get('aggregate_discrepancies',[]) if valid else []}
