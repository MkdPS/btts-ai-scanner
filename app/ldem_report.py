"""Read-only public report for isolated LDEM research."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import json
import time
import httpx

BASE=Path(__file__).resolve().parents[1]/"experiments"/"model_validation"
REPORT_URL="https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/ldem-validation-results/ldem_report.json"
_cache=(0.,None)

def read_json(path):
    try:
        value=json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value,dict) else None
    except (OSError,ValueError):return None

def load_report():
    global _cache
    historical=read_json(BASE/"ldem_2026-12-19.json")
    transfer=read_json(BASE/"ldem_period_transfer_2026-12-19.json")
    tick=time.monotonic()
    if tick-_cache[0]>60 or _cache[1] is None:
        try:
            response=httpx.get(REPORT_URL,timeout=5.,headers={"Cache-Control":"no-cache"})
            response.raise_for_status()
            raw=response.json()
            if isinstance(raw,dict) and raw.get("protocol")=="ldem-prospective-v1" and isinstance(raw.get("models"),dict):
                _cache=(tick,raw)
        except (httpx.HTTPError,ValueError):pass
    prospective=_cache[1]
    stale=True
    if isinstance(prospective,dict):
        try:
            dt=datetime.fromisoformat(prospective["updated_at"].replace("Z","+00:00"))
            stale=not timedelta(0)<=datetime.now(timezone.utc)-dt<=timedelta(hours=2)
        except (KeyError,ValueError,TypeError):pass
    return {"status":"ok" if historical else "historical_unavailable","historical":historical,"period_transfer":transfer,
            "prospective":prospective,"prospective_status":"waiting" if not prospective else "stale" if stale else "ok"}
