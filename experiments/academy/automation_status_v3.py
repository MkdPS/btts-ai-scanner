"""Final-hour review and descriptive prospective performance, no extra requests."""
from datetime import datetime, timedelta

WINDOW = timedelta(minutes=60)
CUTOFF = timedelta(minutes=10)
COHORTS = (("team_goal",1),("team_goal",2),("ldem",1),("ldem",2))


def stamp(value):
    try:
        dt=datetime.fromisoformat(value.replace("Z","+00:00"))
        return dt if dt.tzinfo is not None else None
    except (AttributeError,TypeError,ValueError):
        return None


def in_window(kick, now):
    return bool(kick and CUTOFF < kick-now <= WINDOW)


def validate_rechecks(state):
    records=state.get("prematch_rechecks",{})
    if not isinstance(records,dict):
        raise ValueError("Invalid prematch recheck state; never reset")
    for key,record in records.items():
        row=state["observations"].get(key,{}).get("row",{})
        kick=stamp(row.get("kickoff_datetime_utc"))
        checked=stamp(record.get("checked_at")) if isinstance(record,dict) else None
        scan=stamp(record.get("scan_generated_at")) if isinstance(record,dict) else None
        if (not checked or not in_window(kick,checked)
                or (record.get("kickoff_datetime_utc"),record.get("research_identity")) !=
                   (row.get("kickoff_datetime_utc"),row.get("research_identity"))
                or record.get("status") not in ("verified","not_confirmed","fresh_scan_unavailable")
                or (record.get("status") in ("verified","not_confirmed") and
                    (not scan or not kick-WINDOW<=scan<=checked or checked-scan>timedelta(minutes=45)))
                or (record.get("status")=="fresh_scan_unavailable" and record.get("scan_generated_at") is not None)):
            raise ValueError("Invalid prematch recheck record; never reset")


def update_rechecks(state, work, active, fresh, now):
    """Reuse the actual strict result, never infer eligibility from elapsed time.
    No extra scan. Keep only the latest check per frozen observation.
    """
    validate_rechecks(state)
    observations=state["observations"]
    if not observations:
        return
    records=state.setdefault("prematch_rechecks",{})
    scan=stamp(work.get("scan_generated_at"))
    for key,p in observations.items():
        row=p["row"]
        kick=stamp(row.get("kickoff_datetime_utc"))
        if not in_window(kick,now):
            continue
        usable=bool(fresh and scan and kick-WINDOW<=scan<=now and now-scan<=timedelta(minutes=45))
        status=("verified" if key in active else "not_confirmed") if usable else "fresh_scan_unavailable"
        record=dict(status=status,checked_at=now.isoformat(),scan_generated_at=scan.isoformat() if usable else None,
                    kickoff_datetime_utc=row["kickoff_datetime_utc"],research_identity=row["research_identity"])
        previous=records.get(key)
        # Repeated publication of the identical scan and verdict is not a new check.
        if previous and (previous["status"],previous["scan_generated_at"])==(status,record["scan_generated_at"]):
            continue
        if previous and stamp(previous["checked_at"])>now:
            continue
        records[key]=record
    validate_rechecks(state)


def check_status(key, row, state, now):
    record=state.get("prematch_rechecks",{}).get(key)
    if record:
        return dict(status=record["status"],checked_at=record["checked_at"],
                    scan_generated_at=record["scan_generated_at"])
    kick=stamp(row.get("kickoff_datetime_utc"))
    return dict(status="awaiting_window" if kick and kick-now>WINDOW else
                       "awaiting_recheck" if in_window(kick,now) else "not_recorded",
                checked_at=None,scan_generated_at=None)


def _counts(rows):
    wins=sum(r.get("outcome") is True for r in rows)
    losses=sum(r.get("outcome") is False for r in rows)
    settled=wins+losses
    return dict(observed=len(rows),wins=wins,losses=losses,pending=len(rows)-settled,
                settled=settled,success_rate_percent=round(100*wins/settled,2) if settled else None)


def performance(rows):
    """Outcome tracking for admitted evidence, not bets.
    No ROI without a verified timestamped entry-odds feed for these markets.
    """
    cohorts=[]
    for method,division in COHORTS:
        items=[r for r in rows if (r.get("method"),r.get("division"))==(method,division)]
        verified=[r for r in items if (r.get("prematch_recheck") or {}).get("status")=="verified"]
        cohorts.append(dict(method=method,division=division,**_counts(items),
            final_hour_verified=_counts(verified),priced_settled=0,
            theoretical_roi_percent=None,odds_status="not_connected_for_v3_markets"))
    # Exclusive prospectively frozen direction groups. Legacy records without
    # a direction stay unknown; never infer or count a match in two groups.
    stake_cohorts=[]
    for division in (1,2):
        for direction in ("defend","gain","unknown"):
            items=[r for r in rows if r.get("method")=="ldem" and r.get("division")==division
                   and (r.get("stake_direction") if r.get("stake_direction") in ("defend","gain") else "unknown")==direction]
            verified=[r for r in items if (r.get("prematch_recheck") or {}).get("status")=="verified"]
            stake_cohorts.append(dict(method="ldem",division=division,stake_direction=direction,
                **_counts(items),final_hour_verified=_counts(verified),priced_settled=0,
                theoretical_roi_percent=None,odds_status="not_connected_for_v3_markets"))
    return dict(scope="prospective_research_only",cohorts=cohorts,ldem_stake_cohorts=stake_cohorts)
