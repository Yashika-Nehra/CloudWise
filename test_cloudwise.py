import json
import os
import sqlite3
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import engine
import server


def workload(**changes):
    data = dict(workload="web", sensitivity="low", control="balanced", location="flexible",
                users=50, storage=100, transfer=50, traffic=[70]*24, simulation_model="PaaS")
    data.update(changes)
    return data


class EngineTests(unittest.TestCase):
    def test_rate_card(self):
        result = engine.estimate(workload())
        costs = {c["model"]:c for c in result["costs"]}
        self.assertEqual(result["service"], "PaaS")
        self.assertEqual(result["deployment"], "Public")
        self.assertEqual(costs["PaaS"]["compute"], 4320)
        self.assertEqual(costs["PaaS"]["total"], 4770)
        self.assertEqual(costs["SaaS"]["total"], 7500)
        self.assertEqual(costs["On-demand IaaS"]["compute"], 2880)
        self.assertAlmostEqual(costs["On-premise"]["total"], 240000/36+3000)

    def test_delay_and_breaches(self):
        result = engine.estimate(workload(traffic=[0,400,400]+[0]*21))
        sim = result["simulation"]
        self.assertEqual(sim["rows"][1]["instances"], 1)
        self.assertEqual(sim["rows"][2]["instances"], 4)
        self.assertEqual(sim["sla_breach_hours"], [1])
        self.assertGreater(sim["monthly_scaling_savings"], 0)

    def test_recommendations(self):
        for location, expected in [("campus","Private"),("shared","Hybrid"),("community","Community")]:
            result = engine.estimate(workload(control="full",location=location))
            self.assertEqual(result["service"], "IaaS")
            self.assertEqual(result["deployment"], expected)
        self.assertEqual(engine.estimate(workload(control="managed",workload="business"))["service"], "SaaS")

    def test_invalid_inputs(self):
        for data in [workload(traffic=[1]*23), workload(users=0), workload(storage=-1), workload(traffic=[float("nan")]*24)]:
            with self.assertRaises(ValueError):
                engine.estimate(data)


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.tmp.name) / "test.db"
        cls.connection = patch.multiple(server, DB_PATH=cls.db, DATABASE_URL="")
        cls.connection.start()
        server.initialize()
        cls.http = ThreadingHTTPServer(("127.0.0.1",0), server.Handler)
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:" + str(cls.http.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join()
        cls.connection.stop()
        cls.tmp.cleanup()

    def request(self, path, data=None):
        req = Request(self.base+path, data=json.dumps(data).encode() if data is not None else None,
                      headers={"Accept":"application/json","Content-Type":"application/json"})
        with urlopen(req, timeout=5) as response:
            return json.load(response)

    def test_health(self):
        with patch.dict(os.environ, {"ROLL_NO":"TEST", "APP_COMMIT":"test-commit"}):
            health = self.request("/health")
        self.assertEqual(health["roll_no"], "TEST")
        self.assertEqual(health["problem"], 2)
        self.assertIn("commit", health)

    def test_estimate_and_scenario(self):
        data = workload()
        self.assertEqual(self.request("/api/estimate", data)["service"], "PaaS")
        saved = self.request("/scenario", data)
        loaded = self.request("/scenario/"+saved["id"])
        self.assertEqual(loaded["data"], data)

    def test_invalid_request(self):
        with self.assertRaises(HTTPError) as error:
            self.request("/api/estimate", workload(traffic=[]))
        self.assertEqual(error.exception.code, 400)

    def test_frontend_assets(self):
        for path in ["/", "/app.js", "/style.css", "/rules"]:
            with urlopen(self.base+path, timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertGreater(len(response.read()), 20)


if __name__ == "__main__":
    unittest.main()
