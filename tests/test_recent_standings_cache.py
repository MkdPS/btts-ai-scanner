import unittest
from datetime import datetime, timedelta, timezone
from experiments.academy.recent_standings_results import LEAGUE, reconcile_recent

NOW=datetime(2026,12,31,12,tzinfo=timezone.utc)
SEASON="2026/2027"


def inputs():
    local={f"t{i}":dict(played=10,goal_difference=0,points=10) for i in range(12)}
    official={i:dict(v) for i,v in local.items()}
    official["t0"].update(played=11,goal_difference=1,points=13)
    official["t1"].update(played=11,goal_difference=-1,points=10)
    teams={i:{"team_name":i} for i in local}
    cache={"leagues":{LEAGUE:{"teams":teams}}}
    payload=[dict(id="match1",date=NOW.date().isoformat(),season=SEASON,status="finished",
                 home_team_id="t0",away_team_id="t1",score_home=1,score_away=0)]
    return local,official,cache,payload


def run(data, now, fetch, prior=None, priority_since=None):
    local,official,cache,_=data
    attempt={}
    result=reconcile_recent(local,official,cache,{"as_of":now.isoformat(),"season":SEASON},
                            now,fetch,"test-token",previous=prior,attempt=attempt,priority_since=priority_since)
    return result,attempt


class RecentStandingsCacheTests(unittest.TestCase):
    def test_reuses_exact_result_and_preserves_observation_time(self):
        data=inputs()
        calls=[]
        def fetch(*args):
            calls.append(1)
            return data[3]
        first,cache=run(data,NOW,fetch)
        second,updated=run(data,NOW+timedelta(minutes=30),fetch,cache)
        assert first["status"]==second["status"]=="reconciled"
        assert len(calls)==1 and updated["cache_hit"] is True
        assert second["checked_at"]==first["checked_at"]
        # Tampered or inconsistent cache must be checked again, never accepted.
        broken={**cache,"results":[{**cache["results"][0],"score_home":2}]}
        result,_=run(data,NOW+timedelta(minutes=45),fetch,broken)
        assert result["status"]=="reconciled" and len(calls)==2


    def test_failed_attempt_cools_down_but_table_change_and_elapsed_time_retry(self):
        data=inputs()
        calls=[]
        def fetch(*args):
            calls.append(1)
            return []
        first,cache=run(data,NOW,fetch)
        assert first is None and cache["status"]=="unreconciled"
        second,same=run(data,NOW+timedelta(minutes=30),fetch,cache)
        assert second is None and same["cache_hit"] is True and len(calls)==1
        assert same["observed_at"]==cache["observed_at"]
        run(data,NOW+timedelta(hours=2),fetch,same)
        assert len(calls)==2
        data[1]["t0"]["goal_difference"]=2
        run(data,NOW+timedelta(minutes=35),fetch,cache)
        assert len(calls)==3


    def test_no_reuse_across_day(self):
        data=inputs()
        calls=[]
        def fetch(*args):
            calls.append(1)
            return data[3]
        _,cache=run(data,NOW,fetch)
        result,_=run(data,NOW+timedelta(days=1),fetch,cache)
        assert result is None and len(calls)==2

    def test_one_targeted_retry_in_last_hour(self):
        data=inputs()
        calls=[]
        def fetch(*args):
            calls.append(1)
            return []
        _,cache=run(data,NOW,fetch)
        priority=NOW+timedelta(minutes=15)
        _,retry=run(data,NOW+timedelta(minutes=20),fetch,cache,priority)
        assert len(calls)==2 and retry["cache_hit"] is False
        _,same=run(data,NOW+timedelta(minutes=40),fetch,retry,priority)
        assert len(calls)==2 and same["cache_hit"] is True
