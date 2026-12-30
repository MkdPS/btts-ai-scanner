"""One bounded read-only request per configured provider; never log secrets or payloads."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_BYTES = 1_000_000
PROVIDERS = {
    "football_data": "FOOTBALL_DATA_ORG_TOKEN",
    "apifootball": "APIFOOTBALL_API_KEY",
    "sportmonks": "SPORTMONKS_API_TOKEN",
}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def request_for(provider, token):
    headers = {"Accept": "application/json", "User-Agent": "FootballAI-Scanner/1.0"}
    if provider == "football_data":
        url = "https://api.football-data.org/v4/competitions/FL1/standings"
        headers["X-Auth-Token"] = token
    elif provider == "apifootball":
        url = "https://apiv3.apifootball.com/?" + urlencode({"action": "get_leagues", "APIkey": token})
    elif provider == "sportmonks":
        url = "https://api.sportmonks.com/v3/football/leagues?" + urlencode({"api_token": token})
    else:
        raise ValueError("unknown provider")
    return Request(url, headers=headers)

def safe_quota(headers):
    result = {}
    for key in ("X-RequestsAvailable", "X-RequestCounter-Reset", "Retry-After"):
        value = headers.get(key)
        if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 9:
            result[key] = int(value)
    return result

def summarize(provider, payload):
    if provider == "football_data":
        if not isinstance(payload, dict) or payload.get("competition", {}).get("code") != "FL1":
            return {"status": "unexpected_payload"}
        totals = [s for s in payload.get("standings", []) if s.get("type") == "TOTAL"]
        if len(totals) != 1 or not isinstance(totals[0].get("table"), list):
            return {"status": "unexpected_payload"}
        count = len(totals[0]["table"])
        return {"status": "response_ok" if count else "empty", "standing_rows": count}
    if provider == "apifootball":
        if isinstance(payload, dict) and ("error" in payload or "message" in payload):
            return {"status": "provider_error"}
        if not isinstance(payload, list) or not all(isinstance(r, dict) and "league_id" in r for r in payload):
            return {"status": "unexpected_payload"}
        return {"status": "response_ok" if payload else "empty", "league_count": len(payload)}
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        return {"status": "unexpected_payload"}
    rows = payload["data"]
    if not all(isinstance(r, dict) and type(r.get("id")) is int for r in rows):
        return {"status": "unexpected_payload"}
    pagination = payload.get("pagination") or {}
    return {"status": "response_ok" if rows else "empty", "league_count_first_page": len(rows),
            "has_more": pagination.get("has_more") if type(pagination.get("has_more")) is bool else None}

def probe(provider, token, opener=None):
    if not token or not token.strip():
        return {"status": "not_configured"}
    try:
        req = request_for(provider, token.strip())
        with (opener or build_opener(NoRedirect())).open(req, timeout=15) as response:
            quota = safe_quota(response.headers)
            if response.geturl() != req.full_url:
                return {"status": "redirect_rejected"}
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                return {"status": "oversized_response"}
            return {**summarize(provider, json.loads(raw)), "http_status": response.status, "quota": quota}
    except HTTPError as exc:
        # Never stringify HTTPError: query parameters may contain credentials.
        code = exc.code
        return {"status": {401: "authentication_failed", 403: "access_denied", 429: "rate_limited"}.get(code, "http_error"),
                "http_status": code, "quota": safe_quota(exc.headers or {})}
    except (URLError, OSError, TimeoutError):
        return {"status": "network_error"}
    except (ValueError, TypeError, KeyError, AttributeError):
        return {"status": "invalid_response"}

def main():
    report = {name: probe(name, os.environ.get(env)) for name, env in PROVIDERS.items()}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if all(row["status"] == "response_ok" for row in report.values()) else 1

if __name__ == "__main__":
    raise SystemExit(main())
