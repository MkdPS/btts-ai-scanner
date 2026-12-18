"""Read-only, versioned prospective performance audit.

The legacy journal is preserved. An observation can enter this audit only with
a version, explicit time, a consistent decision, and a known kickoff. Older
snapshots use the recorded scan timestamp, not a proven publication timestamp.
"""
from collections import Counter, defaultdict
from datetime import datetime
from math import isfinite, sqrt

MARKETS = ("BTTS", "First Half Goal", "Late Goal", "Late Goal Timing")
LIVE_TYPES = {"Late Goal": "live_75_plus", "Late Goal Timing": "live_timing"}


def timestamp(value):
    """Reject date-only and timezone-naive timestamps."""
    if not isinstance(value, str) or "T" not in value:
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result if result.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _pair(value):
    if not isinstance(value, dict):
        return None
    a, b = value.get("home"), value.get("away")
    return (a, b) if _integer(a) and _integer(b) else None


def _valid_events(row, final):
    times = row.get("goal_times")
    if not isinstance(times, list) or len(times) != sum(final):
        return None
    parsed = []
    for event in times:
        if not isinstance(event, dict):
            return None
        minute, added = event.get("minute"), event.get("minute_added")
        if not _integer(minute) or not 1 <= minute <= 90 or not _integer(added):
            return None
        if added and minute not in (45, 90):
            return None
        parsed.append((minute, added))
    return sorted(parsed)


def _facts(row, market):
    """Use only a settled ledger entry, independently derive market result."""
    if row.get("status") not in ("settled", "won", "lost"):
        return None
    final = _pair(row.get("final_score"))
    settled = timestamp(row.get("settled_at"))
    if final is None or settled is None:
        return None
    times = _valid_events(row, final) if market != "BTTS" else None
    if market != "BTTS" and times is None:
        return None
    return (final, tuple(times) if times is not None else None, settled)


def _outcome(snapshot, final, times):
    market = snapshot["scanner"]
    if market == "BTTS":
        return final[0] > 0 and final[1] > 0
    if market == "First Half Goal":
        return any(m <= 45 for m, _ in times)
    return live_goal_after_observation(snapshot.get("observed_score"), snapshot.get("minute"),
                                       snapshot.get("stoppage_time_elapsed"), final, times)


def live_goal_after_observation(observed_score, minute, added, final, times):
    """Use the actually observed score to resolve a possible same-minute goal."""
    observed = _pair(observed_score)
    if (observed is None or not _integer(minute) or not 75 <= minute <= 90
            or not _integer(added) or (minute < 90 and added != 0)
            or any(a > b for a, b in zip(observed, final))
            or len(times) != sum(final)):
        return None
    cutoff = (minute, added)
    before = sum(t < cutoff for t in times)
    through = sum(t <= cutoff for t in times)
    if not before <= sum(observed) <= through:
        return None
    return sum(final) > sum(observed)


def _stats(outcomes):
    won = sum(value is True for value in outcomes)
    lost = sum(value is False for value in outcomes)
    pending = sum(value is None for value in outcomes)
    n = won + lost
    interval = None
    if n:
        p = won / n
        z = 1.959963984540054
        d = 1 + z*z/n
        center = (p + z*z/(2*n))/d
        radius = z*sqrt(p*(1-p)/n + z*z/(4*n*n))/d
        interval = [round(100*max(0,center-radius),2), round(100*min(1,center+radius),2)]
    return dict(observed=len(outcomes), won=won, lost=lost, unresolved=pending,
                decided=n, success_rate=round(100*won/n,2) if n else None,
                wilson_95=interval, minimum_sample_met=n >= 30)


def build_prospective_audit(database):
    """Compare first admissible observation, per match/market/version.

    A snapshot's decision is never reconstructed from a later result. A legacy
    evaluation/selection can supply kickoff and verified final facts, not a
    prediction version or decision. A conflicting kickoff/final result is
    quarantined. No ROI, calibration claim or staking inference is made here.
    """
    refs = defaultdict(list)
    exclusions = Counter()
    raw_post_kickoff = Counter()
    legacy_live = Counter()
    for field in ("evaluations", "selections"):
        rows=database.get(field)
        for row in rows if isinstance(rows,list) else []:
            if not isinstance(row, dict) or row.get("scanner") not in MARKETS or not row.get("match_id"):
                continue
            market = row["scanner"]
            refs[(str(row["match_id"]), market)].append(row)
            # Counts are evaluation and selection records separately, not matches.
            at = timestamp(row.get("evaluated_at") if field == "evaluations" else row.get("selected_at"))
            ko = timestamp(row.get("kickoff_datetime_utc"))
            if market not in LIVE_TYPES and at and ko and at >= ko:
                raw_post_kickoff[field] += 1
            if market in LIVE_TYPES and row.get("prediction_type") != LIVE_TYPES[market]:
                legacy_live[field] += 1

    candidates = []
    snapshots=database.get("model_snapshots")
    for snap in snapshots if isinstance(snapshots,list) else []:
        if not isinstance(snap, dict) or snap.get("scanner") not in MARKETS or not snap.get("match_id"):
            exclusions["invalid_snapshot"] += 1
            continue
        market = snap["scanner"]
        version = snap.get("model_version")
        score, threshold = snap.get("score"), snap.get("threshold")
        if not isinstance(version, str) or not version.strip():
            exclusions["missing_version"] += 1
            continue
        if (isinstance(score,bool) or not isinstance(score,(int,float)) or not isfinite(score)
                or not 0 <= score <= 100 or threshold != 75 or not isinstance(snap.get("selected"),bool)
                or snap["selected"] != (score >= threshold)):
            exclusions["invalid_decision"] += 1
            continue
        key = (str(snap["match_id"]), market)
        related = refs[key]
        kickoff_values = {ko for row in [snap,*related] if (ko:=timestamp(row.get("kickoff_datetime_utc")))}
        if len(kickoff_values) != 1:
            exclusions["unknown_or_conflicting_kickoff"] += 1
            continue
        kickoff = next(iter(kickoff_values))
        published = timestamp(snap.get("evaluated_at"))
        observed = timestamp(snap.get("observed_at"))
        if published is None or (snap.get("observed_at") is not None and observed is None):
            exclusions["unknown_observation_time"] += 1
            continue
        if observed is not None and observed > published:
            exclusions["inconsistent_observation_time"] += 1
            continue
        if market in LIVE_TYPES:
            if snap.get("prediction_type") != LIVE_TYPES[market] or observed is None or observed < kickoff:
                exclusions["unverified_live_observation"] += 1
                continue
            if (published-observed).total_seconds() > 90:
                exclusions["stale_live_observation"] += 1
                continue
            minute, added = snap.get("minute"), snap.get("stoppage_time_elapsed")
            if (not _integer(minute) or not 75 <= minute <= 90 or not _integer(added)
                    or (minute < 90 and added != 0) or _pair(snap.get("observed_score")) is None):
                exclusions["missing_live_clock_or_score"] += 1
                continue
        elif snap.get("prediction_type") not in (None, "pre_match") or published >= kickoff:
            exclusions["not_pre_match"] += 1
            continue
        candidates.append((published, key, version, snap, kickoff, related, observed is not None))
    # Do not let repeated observations in one match artificially inflate n.
    seen = set()
    grouped = defaultdict(lambda: {"selected": [], "rejected": [], "all": [], "legacy_scan_time": 0, "ambiguous_outcomes": 0})
    for published,key,version,snap,kickoff,related,exact in sorted(candidates,key=lambda x:x[0]):
        identity = (*key,version)
        if identity in seen:
            exclusions["later_observation_same_match_version"] += 1
            continue
        seen.add(identity)
        bucket = grouped[(key[1],version)]
        bucket["legacy_scan_time"] += int(not exact)
        facts = [fact for row in related if (fact:=_facts(row,key[1])) is not None and fact[2] > max(kickoff,published)]
        unique = {(f[0],f[1]) for f in facts}
        result = None
        if len(unique) == 1:
            final,times = next(iter(unique))
            result = _outcome(snap,final,times)
            if result is None:
                bucket["ambiguous_outcomes"] += 1
        elif len(unique) > 1:
            bucket["ambiguous_outcomes"] += 1
        bucket["all"].append(result)
        bucket["selected" if snap["selected"] else "rejected"].append(result)
    markets = {market:{} for market in MARKETS}
    for (market,version), bucket in grouped.items():
        selected, rejected, all_ = (_stats(bucket[name]) for name in ("selected","rejected","all"))
        gap = None
        if selected["decided"] and rejected["decided"]:
            gap = round(selected["success_rate"]-rejected["success_rate"],2)
        markets[market][version] = {
            "selected":selected,"below_threshold":rejected,"all":all_,
            "legacy_scan_time":bucket["legacy_scan_time"],
            "ambiguous_outcomes":bucket["ambiguous_outcomes"],
            "selected_minus_below_threshold_pp":gap,
        }
    return {
        "version":1,"updated_at":database.get("updated_at"),
        "markets":markets,"exclusions":dict(exclusions),
        "raw_post_kickoff_records":dict(raw_post_kickoff),
        "raw_nonlive_late_goal_records":dict(legacy_live),
        "note":"First admissible observation per match and model version; older timestamps mark scan time, not publication time. Live outcomes are measured from the captured scoreboard (publication delay at most 90 seconds), not a verified executable bet. Unresolved data are excluded from success rates. Wilson intervals are indicative; observations may be dependent.",
    }
