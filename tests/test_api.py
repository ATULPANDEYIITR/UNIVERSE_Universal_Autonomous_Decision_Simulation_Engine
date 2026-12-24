import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from universe_engine.api import UniverseHTTPServer, UniverseRequestHandler


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = UniverseHTTPServer(("127.0.0.1", 0), UniverseRequestHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def _post(self, path, payload):
        request = Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return urlopen(request, timeout=3)

    def test_health_endpoint_and_security_headers(self):
        with urlopen(f"{self.base_url}/api/health", timeout=3) as response:
            payload = json.load(response)
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(payload["version"], "1.1.0")
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])

    def test_dashboard_is_served(self):
        with urlopen(self.base_url, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("UNIVERSE", response.read().decode("utf-8"))

    def test_dashboard_serves_advanced_assets(self):
        expected = {
            "/assets/app.js": "api/validate",
            "/assets/styles.css": ".scenario-toolbar",
            "/favicon.svg": "<svg",
        }
        for route, marker in expected.items():
            with self.subTest(route=route), urlopen(f"{self.base_url}{route}", timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(marker, response.read().decode("utf-8"))

    def test_valid_simulation_request_includes_tail_metrics(self):
        payload = {
            "scenario": {
                "name": "API test",
                "alternatives": [
                    {"id": "a", "name": "A", "expected_value": 2, "volatility": 0},
                    {"id": "b", "name": "B", "expected_value": 3, "volatility": 0},
                ],
                "agents": [{"id": "agent", "name": "Agent", "strategy": "expected_value"}],
            },
            "iterations": 10,
            "seed": 2,
        }
        with self._post("/api/simulate", payload) as response:
            result = json.load(response)["result"]
        self.assertEqual(result["iterations"], 10)
        self.assertEqual(result["agents"][0]["average_reward"], 3)
        self.assertIn("expected_shortfall_05", result["agents"][0])

    def test_scenario_validation_returns_normalized_defaults(self):
        payload = {
            "scenario": {
                "name": "Import validation",
                "alternatives": [
                    {"id": "a", "name": "A", "expected_value": 2},
                    {"id": "b", "name": "B", "expected_value": 3, "distribution": "uniform"},
                ],
                "agents": [{"id": "agent", "name": "Agent", "strategy": "cvar_robust"}],
            }
        }
        with self._post("/api/validate", payload) as response:
            result = json.load(response)
        self.assertTrue(result["valid"])
        self.assertEqual(result["scenario"]["loss_threshold"], 0)
        self.assertEqual(result["scenario"]["alternatives"][0]["distribution"], "normal")
        self.assertEqual(result["scenario"]["agents"][0]["strategy"], "cvar_robust")

    def test_scenario_validation_rejects_invalid_input(self):
        payload = {"scenario": {"name": "Bad", "alternatives": [], "agents": []}}
        with self.assertRaises(HTTPError) as caught:
            self._post("/api/validate", payload)
        self.assertEqual(caught.exception.code, 422)

    def test_malformed_json_returns_client_error(self):
        request = Request(
            f"{self.base_url}/api/simulate",
            data=b"{invalid",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 400)
        self.assertIn("valid UTF-8 JSON", caught.exception.read().decode("utf-8"))

    def test_invalid_scenario_returns_unprocessable_entity(self):
        payload = {"scenario": {"name": "Bad", "alternatives": [], "agents": []}}
        with self.assertRaises(HTTPError) as caught:
            self._post("/api/simulate", payload)
        self.assertEqual(caught.exception.code, 422)

    def test_oversized_request_is_rejected_before_reading_body(self):
        request = Request(
            f"{self.base_url}/api/simulate",
            data=b"x",
            headers={"Content-Type": "application/json", "Content-Length": "1048577"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 413)

    def test_unknown_route_returns_not_found(self):
        with self.assertRaises(HTTPError) as caught:
            urlopen(f"{self.base_url}/not-a-route", timeout=3)
        self.assertEqual(caught.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
