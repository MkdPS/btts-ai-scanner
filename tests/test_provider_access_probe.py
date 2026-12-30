import io
import json
import unittest
from urllib.error import HTTPError
from experiments.academy import provider_access_probe as p

class Response(io.BytesIO):
    status = 200
    headers = {"X-RequestsAvailable": "9", "X-RequestCounter-Reset": "30", "Retry-After": "secret"}
    def __init__(self, req, data):
        super().__init__(json.dumps(data).encode())
        self.url = req.full_url
    def geturl(self):
        return self.url

class Opener:
    def __init__(self, data=None, code=None):
        self.data, self.code, self.calls = data, code, 0
    def open(self, req, timeout):
        self.calls += 1
        if self.code:
            raise HTTPError(req.full_url, self.code, "secret", {"Retry-After": "60"}, None)
        return Response(req, self.data)

class ProviderAccessTests(unittest.TestCase):
    def test_not_configured(self):
        o = Opener()
        self.assertEqual(p.probe("football_data", None, o), {"status": "not_configured"})
        self.assertEqual(o.calls, 0)

    def test_football_data(self):
        o = Opener({"competition":{"code":"FL1"},"standings":[{"type":"TOTAL","table":[{}]}]})
        r = p.probe("football_data", "secret", o)
        self.assertEqual(r["status"], "response_ok")
        self.assertEqual(r["standing_rows"], 1)
        self.assertEqual(r["quota"], {"X-RequestsAvailable":9,"X-RequestCounter-Reset":30})
        self.assertNotIn("secret", json.dumps(r))
        self.assertEqual(o.calls, 1)

    def test_other_providers(self):
        for name, data, key in [
            ("apifootball", [{"league_id":"1"}], "league_count"),
            ("sportmonks", {"data":[{"id":1}],"pagination":{"has_more":True}}, "league_count_first_page"),
        ]:
            with self.subTest(name=name):
                self.assertEqual(p.probe(name, "secret", Opener(data))[key], 1)

    def test_http_errors_do_not_leak_or_retry(self):
        for code, status in [(401,"authentication_failed"),(403,"access_denied"),(429,"rate_limited")]:
            o = Opener(code=code)
            r = p.probe("apifootball", "secret", o)
            self.assertEqual(r["status"], status)
            self.assertNotIn("secret", json.dumps(r))
            self.assertEqual(o.calls, 1)

    def test_provider_error_200(self):
        self.assertEqual(p.probe("apifootball", "secret", Opener({"error":1,"message":"secret"}))["status"],"provider_error")

    def test_wrong_competition(self):
        self.assertEqual(p.probe("football_data","secret",Opener({"competition":{"code":"PL"}}))["status"],"unexpected_payload")
