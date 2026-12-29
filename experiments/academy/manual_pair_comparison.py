"""Read-only lexical comparison of manual examples with V3 screening output.

A pair name match is not a verified fixture, pre-match selection or result.
Never feed these references into production admission, training or settlement.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ARCHIVE = Path(__file__).resolve().parents[2] / "docs/manual-team-goal-reference-pairs-2026-12-28.json"

def pair_key(names):
    if (not isinstance(names,list) or len(names)!=2
            or any(not isinstance(n,str) or not n.strip() or n!=n.strip() for n in names)
            or names[0]==names[1]):
        raise ValueError("Invalid pair labels")
    return tuple(sorted(names))

def compare(archive, report):
    if (archive.get("schema")!="academy-user-reference-pairs-v1"
            or archive.get("method")!="team_goal" or archive.get("activation") is not False):
        raise ValueError("Invalid reference archive")
    if report.get("protocol")!="academy-v3-prospective" or report.get("status")!="fresh":
        raise ValueError("Fresh V3 report required")
    found_ids=set()
    results=[]
    for row in archive["references"]:
        url=urlparse(row["source_url"])
        source_id=row["source_match_id"]
        if (url.scheme!="https" or url.netloc!="www.flashscore.fr" or not url.path.startswith("/match/football/")
                or parse_qs(url.query).get("mid")!=[source_id] or source_id in found_ids
                or not isinstance(source_id,str) or not source_id
                or row.get("status")!="unverified_user_reference"
                or any(k not in row or row[k] is not None for k in ("kickoff_datetime_utc","provider_match_id","division","target_team","result"))):
            raise ValueError("Invalid or already verified reference; use a separate identity review")
        found_ids.add(source_id)
        pair_key(row["source_labels"])
        key=pair_key(row["comparison_names"])
        matches={}
        for section in ("queue","rows"):
            for scan in report.get(section,[]):
                if scan.get("method")!="team_goal":
                    continue
                try:
                    candidate=pair_key([scan.get("home_team"),scan.get("away_team")])
                except ValueError:
                    continue
                if candidate!=key or not scan.get("match_id") or not scan.get("kickoff_datetime_utc"):
                    continue
                ident=(scan["match_id"],scan["kickoff_datetime_utc"],scan["home_team"],scan["away_team"])
                hit=matches.setdefault(ident,dict(match_id=ident[0],kickoff_datetime_utc=ident[1],home_team=ident[2],
                    away_team=ident[3],observations=[]))
                note=dict(section=section,side=scan.get("side"),missing=scan.get("missing",[]))
                if note not in hit["observations"]:
                    hit["observations"].append(note)
        results.append(dict(source_match_id=source_id,source_labels=row["source_labels"],
            status="possible_pair_only" if matches else "pair_not_observed",possible_fixtures=list(matches.values()),
            fixture_identity_verified=False,eligible_for_performance=False))
    return dict(schema="academy-manual-pair-comparison-v1",report_updated_at=report.get("updated_at"),
        references=len(results),possible_pair_matches=sum(x["status"]=="possible_pair_only" for x in results),
        confirmed_fixture_identity_count=0,eligible_for_performance=False,production_activation=False,rows=results)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",type=Path,required=True)
    parser.add_argument("--references",type=Path,default=ARCHIVE)
    args=parser.parse_args()
    print(json.dumps(compare(json.loads(args.references.read_text()),json.loads(args.report.read_text())),ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
