"""Season-specific expert-approved Flashscore zones, not official regulations.

28 Dec 2026: project owner explicitly vouches for the displayed Ligue 1
qualification/relegation legend; the rendered 2026/27 table labels ranks
1-3, 4, 5, 6, 16, 17-18. Cup/UEFA redistribution may change these zones.
This approval does not certify standings, fixtures, tie-breaks or selection.
"""
LEAGUE="l_3FJFUl"
SEASON="2026/2027"
SOURCE="https://www.flashscore.fr/football/france/ligue-1/classement/CQF28KxR/classements/global/"
APPROVAL_DATE="2026-12-28"
BASIS="user_approved_flashscore_zones_2026_12_28"


def approved_rules(league,season,division,now):
    if (league,season,division)!=(LEAGUE,SEASON,1) or now.date().isoformat()<APPROVAL_DATE:
        return None
    return dict(rules_source=SOURCE,rules_basis=BASIS,
                boundaries=[dict(rank=rank,kind=kind) for rank,kind in (
                    (1,"title"),(3,"champions_league"),(4,"champions_league"),
                    (5,"europa"),(6,"conference"),(15,"survival"),(16,"playoff"))])


def matches_approval(snapshot,now):
    rules=approved_rules(snapshot.get("league_id"),snapshot.get("season"),snapshot.get("division"),now)
    return bool(rules and all(snapshot.get(k)==v for k,v in rules.items())
                and isinstance(snapshot.get("standings"),list) and len(snapshot["standings"])==18)
