"""Fresh independently reconciled LFP rank evidence, for opponent profile only.

Observation time is not the source's unpublished update time. No kickoff,
sporting boundary, official context snapshot or stake is certified here.
"""
from datetime import timedelta
from .france_standings_crosscheck import LEAGUE, validate
from app.prospective_audit import timestamp

SOURCE="https://ligue1.com/fr/calendar/ligue1"
FIELDS=("played","points","wins","draws","losses")
ARCHIVE_FIELDS=("team_id","played","points","wins","draws","losses","goals_for",
                "goals_against","goal_difference","administrative_delta","rank_min","rank_max")


def freeze(row, table, local, archive_stamp, observed_at):
    if row.get("method")!="team_goal" or row.get("structural_admission") is not True:
        return None
    return dict(schema="academy-lfp-opponent-rank-v1",scope="opponent_rank_only",source=SOURCE,
                observed_at=observed_at.isoformat(),source_updated_at=None,archive_as_of=archive_stamp.isoformat(),
                research_identity=dict(row["research_identity"]),match_id=row.get("match_id"),
                standings=[dict(t) for t in table],
                archive_standings=[{k:t[k] for k in ARCHIVE_FIELDS} for t in local["standings"]])


def verify(row, opposing_side, now):
    """Recalculate all 18 comparisons from frozen source/archived rows."""
    try:
        e=row["france_opponent_rank_evidence"]
        ident=row["research_identity"]
        if (row.get("method")!="team_goal" or row.get("division")!=1 or
                row.get("structural_admission") is not True or row.get("history_refresh_required") is True
                or ident["league_id"]!=LEAGUE or opposing_side not in ("home","away")
                or opposing_side==row["side"] or e["research_identity"]!=ident or e["match_id"]!=row["match_id"]
                or e["schema"]!="academy-lfp-opponent-rank-v1" or e["scope"]!="opponent_rank_only"
                or e["source"]!=SOURCE or e["source_updated_at"] is not None):
            return None
        observed=timestamp(e["observed_at"]); archive=timestamp(e["archive_as_of"])
        p=row["current_points"]
        if (not observed or not archive or not archive<=observed<=now or
                archive.date()!=now.date() or observed.date()!=now.date()
                or now-archive>timedelta(hours=24) or timestamp(p["as_of"])!=archive):
            return None
        reference=validate(e["archive_standings"])
        table=e["standings"];roster=row["context_roster_ids"]
        if (not isinstance(table,list) or len(table)!=18 or len(roster)!=18 or len(set(roster))!=18
                or set(reference)!=set(roster) or {t["team_id"] for t in table}!=set(roster)
                or [t["rank"] for t in table]!=list(range(1,19))
                or [t["points"] for t in table]!=sorted((t["points"] for t in table),reverse=True)):
            return None
        for t in table:
            a=reference[t["team_id"]]
            if (type(t["rank"]) is not int or any(type(t[k]) is not int or t[k]!=a[k] for k in FIELDS)
                or type(a["rank_min"]) is not int or type(a["rank_max"]) is not int
                or not 1<=a["rank_min"]<=t["rank"]<=a["rank_max"]<=18):
                return None
        target_id=ident[row["side"]+"_team_id"]; tid=ident[opposing_side+"_team_id"]
        for key,team_id in (("target",target_id),("opponent",tid)):
            if any(p[key].get(k)!=reference[team_id][k] for k in ARCHIVE_FIELDS):
                return None
        a=reference[tid]; t=next(t for t in table if t["team_id"]==tid)
        # Keep the more conservative archive tie interval: a tie spanning
        # the upper/lower-half boundary never counts as clear lower half.
        return dict(rank_min=a["rank_min"],rank_max=a["rank_max"],official_rank=t["rank"],league_size=18,
                    source=SOURCE,as_of=e["observed_at"],source_updated_at=None,
                    archive_as_of=e["archive_as_of"],basis="official_observation_reconciled_rank_only")
    except (ValueError,TypeError,KeyError,AttributeError,StopIteration):
        return None
