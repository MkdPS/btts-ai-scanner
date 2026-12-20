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
    if t not in (1,2,3) or row["top_level"] != t or o is None or o <= t:
        raise ValueError("status / disparity unsupported")
    if row["side"] == "away" and t == 3:
        raise ValueError("TOP3 away excluded")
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
        output.append(dict(row,status=status))
    output.sort(key=lambda x: instant(x["kickoff_utc"]))
    wins=sum(r["status"]=="won" for r in output); losses=sum(r["status"]=="lost" for r in output)
    return dict(schema=SCHEMA,method=METHOD,mode="experimental_source_review",production_selections=0,
        entries=output,upcoming=sum(r["status"]=="upcoming" for r in output),
        pending=sum(r["status"]=="pending" for r in output),won=wins,lost=losses,
        rate_pct=round(100*wins/(wins+losses),2) if wins+losses else None,
        note="Sélections expérimentales enregistrées avant match, vérifiées sur sources. Aucun taux prédit; aucun pari automatique.")


if __name__ == "__main__":
    import sys
    from pathlib import Path
    print(json.dumps(build_report(json.loads(Path(sys.argv[1]).read_text())),ensure_ascii=False,indent=2))
