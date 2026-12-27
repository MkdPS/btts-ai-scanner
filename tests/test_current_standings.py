import unittest
from datetime import datetime, timedelta, timezone
from copy import deepcopy
from experiments.academy.current_standings import build

NOW=datetime(2026,12,27,6,tzinfo=timezone.utc)
LID='l_4WFCIZ'
SEASON='2026/2027'
SCOPE={'rows':[{'provider_id':LID,'status':'provider_candidate_with_matches','division':1}]}

def sample():
    games=[]
    for i,(h,a,g,b) in enumerate([('a','b',2,1),('c','d',1,1),('e','f',0,2)]):
        games.append(dict(id=str(i), league_id=LID, season=SEASON, country='ENG',
                          source_catalogue='PitchAPI /leagues', status='finished',date='2026-12-26',
                          home_team_id=h,away_team_id=a,score_home=g,score_away=b))
    cache={'generated_at':NOW.isoformat(),'leagues':{LID:dict(league_id=LID,season=SEASON,
        teams_count=6,matches_processed=3,league_name='Premier League',
        teams={t:dict(team_name=t.upper(),matches=1) for t in 'abcdef'})}}
    return games,cache

class CurrentStandingsTests(unittest.TestCase):
    def test_current_points_and_unknown_ties(self):
        games,cache=sample(); r=build(games,cache,SCOPE,NOW)
        assert r['status']=='reconstructed' and not r['official']
        assert r['leagues'][LID]['season']==SEASON
        rows={s['team_id']:s for s in r['leagues'][LID]['standings']}
        assert (rows['a']['points'],rows['a']['rank_min'],rows['a']['rank_max'])==(3,1,2)
        assert (rows['d']['points'],rows['d']['rank_min'],rows['d']['rank_max'])==(1,3,4)
        assert rows['f']['goal_difference']==2 and rows['b']['losses']==1

    def test_reject_stale_duplicate_incomplete_and_wrong_season(self):
        games,cache=sample()
        for changed in (games[:-1], [*games,games[0]], [dict(g,season='2025/2026') for g in games]):
            assert not build(changed,cache,SCOPE,NOW)['leagues']
        assert not build(games,cache,SCOPE,NOW+timedelta(days=2))['leagues']
        altered=deepcopy(cache); altered['leagues'][LID]['teams']['a']['matches']=2
        assert not build(games,altered,SCOPE,NOW)['leagues']

    def test_excluded_league_not_published_and_same_day_not_counted(self):
        games,cache=sample()
        assert not build(games,cache,{'rows':[dict(SCOPE['rows'][0],status='excluded_by_user')]},NOW)['leagues']
        assert not build([dict(g,date='2026-12-27') for g in games],cache,SCOPE,NOW)['leagues']

    def test_fixture_context_never_official(self):
        from experiments.academy.current_standings import fixture_context
        games,cache=sample()
        report=build(games,cache,SCOPE,NOW)
        row={'side':'home','research_identity':{'league_id':LID,'season':SEASON,'home_team_id':'a','away_team_id':'b'}}
        ctx=fixture_context(report,row)
        assert ctx['official'] is False and ctx['target']['points']==3 and ctx['opponent']['points']==0
        assert ctx['gap_above'] is None and ctx['gap_below']==2
        row['research_identity']['season']='2025/2026'
        assert fixture_context(report,row) is None
