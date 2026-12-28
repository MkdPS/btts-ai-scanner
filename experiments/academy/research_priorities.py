"""User-directed priority research worklist, independent of production scope.

Archived mappings and evidence remain intact. Nothing in this module
certifies a league or authorizes a match. Paused work can be resumed on
explicit instruction, after checking evidence freshness and availability.
"""
# Priority research only; this is not the separately approved global scanner scope.
PRIORITY = frozenset({('CH', 1), ('BE', 1)})
EXCLUDED_RESEARCH = frozenset({('CH', 2), ('TR', 2), ('AT', 2), ('SC', 2), ('GR', 2),
                               ('PT', 2), ('BE', 2), ('NL', 2), ('DK', 2)})
DECISION_DATE = '2026-12-28'
PORTUGAL_D2_ROSTER_REVIEWED = '2026-12-21'

def research_status(country, division):
    key = country, division
    if key in EXCLUDED_RESEARCH:
        return 'excluded_by_user'
    if key in PRIORITY:
        return 'priority'
    # Retained archival queue: no active priority research without explicit instruction.
    return 'queued_for_review'

# Exact official names from round 1, season 2026/27. No guessed provider IDs.
PORTUGAL_D2 = {
    'season': '2026/2027',
    'roster_source': 'https://www.ligaportugal.pt/backoffice/assets/LP_Meu_Super2026_27_6dcb8a64f7.pdf#page=1',
    'rules_sources': ['https://www.ligaportugal.pt/backoffice/assets/20260701_RC_2026_27_f53785bcd4.pdf'],
    'rules_note': ('Arts 22, 25–26, 31 and reserve regulation arts 7, 9: 18 teams, top two eligible clubs directly '
                   'promoted; next eligible senior club plays D1 16th. Bottom two relegated, 16th in D3 playoff. '
                   'B teams cannot promote to D1 or share the senior team division; forced relegation applies '
                   'if senior team falls to D2. Licensing and exceptional provisions apply.'),
    'roster': ['AFS', 'Sporting CP B', 'SL Benfica B', 'Leixões SC', 'GD Chaves',
               'A. Académica', 'SC Farense', 'SCU Torreense', 'CD Feirense', 'FC Felgueiras',
               'L. Lourosa FC', 'FC Porto B', 'FC Penafiel', 'Portimonense', 'CD Tondela',
               'Amarante F. C.', 'FC Vizela', 'U. Leiria'],
    'reserve_teams': ['Sporting CP B','SL Benfica B','FC Porto B'],
    'provider_mapping_status': 'not_identified_in_dated_cache',
    'provider_id': None,
    'aggregate_validation_status': 'not_independently_reconciled',
    'alternative_source_candidate': {
        'status': 'official_public_sample_only',
        'source_url': 'https://www.ligaportugal.pt/equipa/424/fc-porto-b',
        'corroborating_source': 'https://www.ligaportugal.pt/noticias/29394/nota-de-imprensa',
        'sample': {'match': 'GD Chaves – FC Porto B', 'round': 14, 'completion_date': '2026-12-15',
                   'score': [0,1], 'goal': 'Duarte Cunha 90+4',
                   'note': 'Match interrupted by fog on December 14; resumed December 15. Do not duplicate.'},
        'limitations': 'One official public result and goal time; no complete automated history, stable access, or reuse permission verified.'
    },
}

def unmapped_roster_review(country, division):
    if (country, division) != ('PT', 2):
        return None
    d = PORTUGAL_D2
    return dict(season=d['season'], reviewed=PORTUGAL_D2_ROSTER_REVIEWED, teams=len(d['roster']),
                source=d['roster_source'], rules_sources=d['rules_sources'], rules_note=d['rules_note'],
                reserve_teams=len(d['reserve_teams']), official_roster=d['roster'],
                provider_mapping_status=d['provider_mapping_status'],
                aggregate_validation_status=d['aggregate_validation_status'],
                alternative_source_candidate=d['alternative_source_candidate'])
