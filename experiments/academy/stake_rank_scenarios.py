"""Single-round point scenarios shared by official proof and diagnostics.

This computes possibilities, not probabilities. Adverse ties are counted
against the target to establish potential entry/survival; strict points
alone establish a possible loss. The callers separately validate sources.
"""
from collections import Counter


def calculate(points,target,fixtures):
    """Return rank bounds for 0/1/3 points or None for incomplete inputs."""
    try:
        if (target not in points or not all(type(v) is int for v in points.values())
                or not isinstance(fixtures,list)):
            return None
        clubs=[f[k] for f in fixtures for k in ("home_team_id","away_team_id")]
        if not set(clubs)<=set(points) or any(n!=1 for n in Counter(clubs).values()):
            return None
        own=[f for f in fixtures if target in (f["home_team_id"],f["away_team_id"])]
        if len(own)!=1 or own[0]["status"]!="not_started" or any(
                f["status"] not in ("finished","not_started") for f in fixtures):
            return None
        omitted=set(points)-set(clubs)
        p=points[target]
        if any(abs(points[i]-p)<=3 for i in omitted):
            return None
        def bounds(target_points):
            total=p+target_points
            strict_worst=adverse_best=sum(points[i]>p for i in omitted)
            pair={3:0,1:1,0:3}
            for f in fixtures:
                h,a=f["home_team_id"],f["away_team_id"]
                if target in (h,a):
                    opponent=a if target==h else h
                    v=points[opponent]+pair[target_points]
                    strict_worst+=int(v>total); adverse_best+=int(v>=total)
                elif f["status"]=="finished":
                    strict_worst+=int(points[h]>total)+int(points[a]>total)
                    adverse_best+=int(points[h]>=total)+int(points[a]>=total)
                else:
                    options=((3,0),(1,1),(0,3))
                    strict_worst+=max(int(points[h]+i>total)+int(points[a]+j>total) for i,j in options)
                    adverse_best+=min(int(points[h]+i>=total)+int(points[a]+j>=total) for i,j in options)
            return {"possible_worst_rank_without_tiebreak":strict_worst+1,
                    "possible_best_rank_even_with_adverse_ties":adverse_best+1}
        return {str(n):bounds(n) for n in (0,1,3)}
    except (KeyError,TypeError,AttributeError,ValueError):
        return None
