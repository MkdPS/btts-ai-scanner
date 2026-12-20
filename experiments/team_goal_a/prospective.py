"""Independent, source-reviewed prospective register. No production picks.

This validates the dossier structure and chronology; it does not fetch or certify
the external evidence itself. A reviewer must verify each cited source before
appending a match to the durable register. No model probabilities are inferred.
"""
from datetime import datetime, date, timezone
from urllib.parse import urlparse
import json

SCHEMA = "team-goal-a-prospective-v1"
BRANCH_URL = "https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/top-a-results/prospective.json"
STAKE_KINDS = {"title", "champions_league", "europa", "conference", "survival", "europe"}
RIGHTS = {"ucl", "uel", "uecl", "none"}
METHOD = "team-goal-A-1"
TOP4_METHOD = "team-goal-A-top4-1"


def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    return dt.astimezone(timezone.utc)


def source(value):
    url = urlparse(value)
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("HTTPS source required")
    return value


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing text")
    return value


def number(value, lower=0):
    if type(value) is not int or value < lower:
        raise ValueError("invalid integer")
    return value


def history(values, year, observed):
    if len(values) != 5 or [r["season"] for r in values] != list(range(year-5, year)):
        raise ValueError("exact five preceding completed seasons required")
    for row in values:
        number(row["division"],1)
        number(row["rank"],1)
        if row["right"] not in RIGHTS or type(row["title_attested"]) is not bool:
            raise ValueError("invalid season right")
        if row["division"] != 1 and (row["right"] != "none" or row["title_attested"]):
            raise ValueError("second tier not a European qualification")
        source(row["source"])
        source(row["rank_source"])
        if date.fromisoformat(row["available_date"]) > observed.date():
            raise ValueError("history evidence after observation")
    return values


def structural_level(rows):
    if sum(r["title_attested"] for r in rows) >= 4:
        return 1
    if sum(r["right"] == "ucl" for r in rows) >= 4:
        return 2
    if sum(r["right"] in {"uel","uecl"} for r in rows) >= 4:
        return 3
    if sum(r["division"] >= 2 for r in rows) >= 4:
        return 4
    if sum(r["right"] != "none" for r in rows) <= 1 and all(r["division"] == 1 for r in rows):
        return 4
    return None


def verified_maintenance(rows, observed):
    """Positive evidence, not the legacy rank-band 4."""
    count = 0
    for r in rows:
        if r.get("maintenance_attested") is True:
            if r["division"] != 1 or r["right"] != "none" or r["title_attested"]:
                raise ValueError("invalid maintenance evidence")
            text(r["maintenance_reason"]); source(r["maintenance_source"])
            if date.fromisoformat(r["maintenance_as_of"]) > observed.date():
                raise ValueError("future maintenance evidence")
            count += 1
    return count >= 4


def context_snapshot(row):
    """Optional pre-observation source dossier. Missing data stay unmeasured.

    No contextual filter changes eligibility or historical A-1 settlement.
    Each previous match must have been completed before the observation day.
    The review must certify returned scores, identity and level source.
    """
    from .context_features import Goal, Observation, profile, known_level, sequence, four_directions
    ctx = row.get("context_history")
    if ctx is None:
        return None
    observed = instant(row["observed_at"])
    cutoff = observed.date()
    if instant(ctx["verified_at"]) > observed:
        raise ValueError("context after observation")
    def parse(values):
        if not isinstance(values,list) or len(values)>20:
            raise ValueError("max 20 source-reviewed league matches")
        out=[]
        for m in values:
            day=date.fromisoformat(m["day"])
            if day>=cutoff or m["competition_type"]!="league" or m["status"]!="finished":
                raise ValueError("context not strictly historical league")
            source(m["source"]); text(m["match_id"]);text(m["opponent"])
            if m["venue"] not in ("home","away"):
                raise ValueError("invalid historical venue")
            level=m.get("opponent_level")
            if level is not None:
                if not known_level(level):raise ValueError("invalid opponent level")
                source(m["level_source"])
                if date.fromisoformat(m["level_as_of"])>=day:
                    raise ValueError("future opponent level")
            g=number(m["scored"]); c=number(m["conceded"])
            hs=m.get("ht_scored");hc=m.get("ht_conceded")
            if hs is not None and number(hs)>g or hc is not None and number(hc)>c:
                raise ValueError("invalid halftime")
            events=m.get("goals")
            if events is not None:
                source(m["event_source"])
                if m.get("goal_order_verified") is not True:
                    raise ValueError("goal sequence must be sourced")
                events=tuple(Goal(e["side"],e["period"],e["minute"],e.get("kind","unknown")) for e in events)
            o=Observation(m["match_id"],day,m["venue"],m["opponent"],level,g,c,hs,hc,events)
            if events is not None and sequence(o) is None:
                raise ValueError("context goal sequence does not reconcile")
            out.append(o)
        if len({m.match_id for m in out})!=len(out) or len({m.day for m in out})!=len(out):
            raise ValueError("duplicate historical observation")
        return out
    t,o=parse(ctx["target"]),parse(ctx["opponent"])
    target_level=row["top_level"]
    opponent_level=structural_level(row["opponent_history"])
    side=row["side"]; other="away" if side=="home" else "home"
    windows={}
    for w in (5,10,20):
        tp=profile(t,cutoff,opponent_level,w,side)
        op=profile(o,cutoff,target_level,w,other)
        windows[str(w)]=dict(target=tp,opponent=op,directions=four_directions(tp,op))
    return dict(version="context-v1",windows=windows,verified_at=ctx["verified_at"],
                note="Indicateurs descriptifs pré-match, sans score prédictif.")


def validate_entry(row):
    for k in ("id","league","country","home","away","target","opponent","reason"):
        text(row[k])
    if row["home"] == row["away"] or row["side"] not in ("home","away"):
        raise ValueError("invalid match identity")
    if row["target"] != row[row["side"]] or row["opponent"] != row["away" if row["side"] == "home" else "home"]:
        raise ValueError("wrong team or side")
    if row["competition_type"] != "league" or row["division"] != 1:
        raise ValueError("only top-flight version A; lower-tier variant not approved")
    year = number(row["season"],2000)
    kickoff, observed = instant(row["kickoff_utc"]), instant(row["observed_at"])
    if observed >= kickoff or not year <= kickoff.year <= year+1:
        raise ValueError("not a prospective observation")
    source(row["fixture_source"])
    if (kickoff-observed).days > 7:
        raise ValueError("outside forward window")
    target_hist = history(row["target_history"],year,observed)
    opp_hist = history(row["opponent_history"],year,observed)
    t,o = structural_level(target_hist),structural_level(opp_hist)
    method = row.get("method_version", METHOD)
    if method == METHOD:
        if t not in (1,2,3) or row["top_level"] != t or o is None or o <= t:
            raise ValueError("status / disparity unsupported")
        if row["side"] == "away" and t == 3:
            raise ValueError("TOP3 away excluded")
    elif method == TOP4_METHOD:
        # Distinct experimental cohort, never infer maintenance from rank band.
        if (row["side"]!="home" or row["top_level"]!=4 or t!=4 or o!=4
            or not verified_maintenance(target_hist,observed)):
            raise ValueError("TOP4 maintenance / home unsupported")
        disparity=row["disparity"]
        text(disparity["reason"]); source(disparity["source"])
        if date.fromisoformat(disparity["as_of"])>observed.date():
            raise ValueError("future disparity")
        stronger=sum(a["division"]<b["division"] or
            (a["division"]==b["division"] and a["rank"]<b["rank"])
            for a,b in zip(target_hist,opp_hist))
        if stronger<4:
            raise ValueError("TOP4 structural advantage not established in four seasons")
    else:
        raise ValueError("unsupported method version")
    previous = row["previous"]
    if previous["competition_type"] != "league" or previous["side"] not in ("home","away") or previous["side"] == row["side"]:
        raise ValueError("opposite venue previous league match required")
    if not date.fromisoformat(previous["date"]) <= observed.date() or date.fromisoformat(previous["date"]) < date(year,7,1):
        raise ValueError("invalid previous date")
    text(previous["opponent"]);source(previous["source"])
    goals, conceded = number(previous["scored"]),number(previous["conceded"])
    if goals > conceded:
        raise ValueError("previous win")
    stake = row["stake"]
    if stake["kind"] not in STAKE_KINDS:
        raise ValueError("missing sporting stake")
    text(stake["reason"]);source(stake["source"])
    if date.fromisoformat(stake["as_of"]) > observed.date():
        raise ValueError("future stake")
    defence = row["defence"]
    sample, conceded_games = number(defence["sample"],1),number(defence["conceded_games"])
    if conceded_games > sample or conceded_games == 0:
        raise ValueError("invalid defensive recurrence")
    text(defence["reason"]);source(defence["source"])
    if date.fromisoformat(defence["as_of"]) > observed.date():
        raise ValueError("future defensive stats")
    # Defensive context is evidence, not an invented model threshold.
    if "result" in row and row["result"] is not None:
        result = row["result"]
        if instant(result["observed_at"]) <= kickoff:
            raise ValueError("result before kickoff")
        if result["status"] != "finished":
            raise ValueError("only official final result can settle")
        source(result["source"])
        g,c = number(result["target_goals"]),number(result["opponent_goals"])
        if result.get("target_ht_goals") is not None and number(result["target_ht_goals"]) > g:
            raise ValueError("invalid HT result")
    context_snapshot(row)
    return row


def build_report(register, now=None):
    if register.get("schema") != SCHEMA or register.get("method") != METHOD:
        raise ValueError("unsupported prospective register")
    now = now or datetime.now(timezone.utc)
    rows = register["entries"]
    ids, fixtures, output = set(),set(),[]
    for row in rows:
        validate_entry(row)
        key = (row["country"],row["league"],row["kickoff_utc"],row["home"],row["away"],row["target"])
        if row["id"] in ids or key in fixtures:
            raise ValueError("duplicate observation")
        ids.add(row["id"]);fixtures.add(key)
        if instant(row["observed_at"]) > now:
            raise ValueError("observation in future")
        result = row.get("result")
        if result and instant(result["observed_at"]) > now:
            raise ValueError("result recorded in future")
        status = "won" if result and result["target_goals"] > 0 else "lost" if result else "upcoming" if instant(row["kickoff_utc"]) > now else "pending"
        context=context_snapshot(row)
        output.append(dict(row,status=status,method_version=row.get("method_version",METHOD),context=context))
    output.sort(key=lambda x: instant(x["kickoff_utc"]))
    def cohort(method):
        items=[r for r in output if r["method_version"]==method]
        wins=sum(r["status"]=="won" for r in items); losses=sum(r["status"]=="lost" for r in items)
        return dict(n=len(items),upcoming=sum(r["status"]=="upcoming" for r in items),
                    pending=sum(r["status"]=="pending" for r in items),won=wins,lost=losses,
                    rate_pct=round(100*wins/(wins+losses),2) if wins+losses else None)
    a1=cohort(METHOD); top4=cohort(TOP4_METHOD)
    return dict(schema=SCHEMA,method=METHOD,mode="experimental_source_review",production_selections=0,
        entries=output,upcoming=a1["upcoming"]+top4["upcoming"],
        pending=a1["pending"]+top4["pending"],won=a1["won"],lost=a1["lost"],
        rate_pct=a1["rate_pct"],cohorts={METHOD:a1,TOP4_METHOD:top4},
        note="Sélections expérimentales enregistrées avant match, vérifiées sur sources. Aucun taux prédit; aucun pari automatique.")


if __name__ == "__main__":
    import sys
    from pathlib import Path
    print(json.dumps(build_report(json.loads(Path(sys.argv[1]).read_text())),ensure_ascii=False,indent=2))
