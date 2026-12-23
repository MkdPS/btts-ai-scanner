"""Import archived market observations; URLs are not proof of verification."""
import json
import math
from datetime import date
from urllib.parse import urlparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def normalize(block, inherited_date=None):
    url = block.get("url") or block.get("source") or ""
    host = urlparse(url).hostname or ""
    valid_host = host in {"www.transfermarkt.com", "www.transfermarkt.fr", "www.transfermarkt.de", "www.transfermarkt.be"}
    stamp = block.get("date", inherited_date)
    try:
        valid_date = isinstance(stamp, str) and date.fromisoformat(stamp).isoformat() == stamp
    except ValueError:
        valid_date = False
    rows = block.get("rows", block.get("eur_m", []))
    observations = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            continue
        name, value = row
        if not isinstance(name, str) or not name.strip() or type(value) not in (int,float) or not math.isfinite(value) or value <= 0:
            continue
        observations.append({"club": name, "eur_m": value})
    return {"league": block.get("code") or block.get("league") or block.get("country"), "date": stamp, "url": url, "source_domain_valid": valid_host, "date_valid": valid_date, "observations": observations, "membership_verified": False, "source_verified": False, "certified": False, "activation": False}

def collect(root=ROOT):
    output = []
    for path in sorted((root / "docs").glob("*transfermarkt*.json")):
        data = json.loads(path.read_text())
        for block in data.get("observations", data.get("leagues", [])):
            if isinstance(block, dict):
                output.append(dict(normalize(block, data.get("date")), archive=path.name))
    return {"schema": "market-evidence-import-v1", "production_activation": False, "blocks": output}

if __name__ == "__main__":
    print(json.dumps(collect(), ensure_ascii=False, indent=2))
