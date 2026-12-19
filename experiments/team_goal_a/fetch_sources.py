"""Reproduce the audited open-data snapshot; fail on a changed source hash."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

COMMIT="254520874b77d916d77ce64888e7889963b4efc6"
ROOT=f"https://raw.githubusercontent.com/openfootball/football.json/{COMMIT}/"

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    manifest=json.loads(args.manifest.read_text())
    for item in manifest["coverage"]:
        if "sha256_canonical" not in item:
            continue
        year=int(item["season"]);division=item["division"]
        if division not in {f"{country}.{level}" for country in ("en","fr","de","es","it") for level in (1,2)}:
            raise ValueError("unexpected division")
        season=f"{year}-{str(year+1)[-2:]}"
        with urlopen(ROOT+f"{season}/{division}.json",timeout=30) as resp:
            raw=resp.read(3_000_001)
        if len(raw)>3_000_000:raise ValueError("oversize source")
        data=json.loads(raw)
        digest=hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
        if digest!=item["sha256_canonical"]:raise ValueError(f"source mismatch {season}/{division}")
        (args.output/f"{season}_{division}.json").write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")

if __name__=="__main__":
    main()
