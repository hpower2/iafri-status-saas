"""Unit and integration tests for iafri-status-saas."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from monitor import DEFAULT_SERVICES, RETENTION_SECONDS, StatusStore, percentile, render_badge_svg
from server import StatusHTTPServer


class TestMonitorCore(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_status.db")

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_pure_web2_service_registry(self) -> None:
        slugs = [s.slug for s in DEFAULT_SERVICES]
        self.assertEqual(slugs, ["agentshield", "competepulse", "contractwatch", "hookforge"])
        for svc in DEFAULT_SERVICES:
            self.assertNotIn("x402", svc.slug.lower())
            self.assertNotIn("x402", svc.public_url.lower())
            self.assertNotIn("crypto", svc.description.lower())

    def test_percentile_p50_p95_p99(self) -> None:
        self.assertIsNone(percentile([], 95))
        self.assertEqual(percentile([42.5], 95), 42.5)
        samples = [float(i) for i in range(1, 101)]  # 1..100
        self.assertEqual(percentile(samples, 50), 50.5)
        self.assertEqual(percentile(samples, 95), 95.05)
        self.assertEqual(percentile(samples, 99), 99.01)

    def test_incident_detection_and_resolution(self) -> None:
        store = StatusStore(db_path=self.db_path, check_public=False)
        t0 = time.time() - 300

        # Healthy check
        store.record_check("hookforge", 200, 12.0, True, ts=t0, state="operational")
        self.assertEqual(store.get_incidents()["total_count"], 0)

        # Degraded check opens incident
        store.record_check("hookforge", 502, 120.0, False, ts=t0 + 60, state="degraded", error="Public 502")
        inc = store.get_incidents()
        self.assertEqual(inc["active_count"], 1)
        self.assertEqual(inc["incidents"][0]["severity"], "degraded")
        self.assertEqual(inc["incidents"][0]["status"], "ongoing")
        self.assertEqual(inc["incidents"][0]["failed_checks"], 1)

        # Escalates to outage on loopback failure
        store.record_check("hookforge", 0, 5000.0, False, ts=t0 + 120, state="outage", error="Connection refused")
        inc = store.get_incidents()
        self.assertEqual(inc["active_count"], 1)
        self.assertEqual(inc["incidents"][0]["severity"], "outage")
        self.assertEqual(inc["incidents"][0]["failed_checks"], 2)

        # Recovery resolves incident
        store.record_check("hookforge", 200, 10.5, True, ts=t0 + 180, state="operational")
        inc = store.get_incidents()
        self.assertEqual(inc["active_count"], 0)
        self.assertEqual(inc["total_count"], 1)
        self.assertEqual(inc["incidents"][0]["status"], "resolved")
        self.assertEqual(inc["incidents"][0]["duration_seconds"], 120)

    def test_dual_path_prober(self) -> None:
        responses = {
            "http://127.0.0.1:8791/": (200, 1.5, True, None),
            "https://agentshield.iafri.com/": (200, 42.0, True, None),
            "http://127.0.0.1:8792/": (200, 2.0, True, None),
            "https://competepulse.iafri.com/": (502, 80.0, False, "HTTP 502"),
            "http://127.0.0.1:8793/": (0, 5000.0, False, "Connection refused"),
            "https://contractwatch.iafri.com/": (502, 100.0, False, "HTTP 502"),
            "http://127.0.0.1:8794/": (200, 1.2, True, None),
            "https://hookforge.iafri.com/": (200, 35.0, True, None),
        }

        def fake_probe(url: str, _timeout: float):
            return responses[url]

        store = StatusStore(db_path=self.db_path, probe_fn=fake_probe, check_public=True)
        store.probe_all()
        overall = store.get_overall_status()
        self.assertEqual(overall["status"], "outage")
        by_slug = {s["slug"]: s for s in overall["services"]}
        self.assertEqual(by_slug["agentshield"]["status"], "operational")
        self.assertEqual(by_slug["competepulse"]["status"], "degraded")
        self.assertEqual(by_slug["contractwatch"]["status"], "outage")
        self.assertEqual(by_slug["hookforge"]["status"], "operational")
        self.assertEqual(overall["active_incidents"], 2)

    def test_prune_30d_retention(self) -> None:
        store = StatusStore(db_path=self.db_path, check_public=False)
        now = time.time()
        store.record_check("agentshield", 200, 5.0, True, ts=now - RETENTION_SECONDS - 100)
        store.record_check("agentshield", 200, 6.0, True, ts=now - 60)
        removed = store.prune_old_checks(now=now)
        self.assertEqual(removed, 1)
        data = store.get_service_uptime("agentshield", now=now)
        self.assertEqual(data["total_checks_30d"], 1)

    def test_svg_badge_rendering(self) -> None:
        for status, expected_color in [("operational", "#10b981"), ("degraded", "#f59e0b"), ("outage", "#ef4444")]:
            svg = render_badge_svg("hookforge", status, 99.98)
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn(expected_color, svg)
            self.assertIn(f"{status} · 99.98%", svg)


class TestHTTPIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "http_status.db")
        self.store = StatusStore(db_path=self.db_path, check_public=False)
        now = time.time()
        for idx, lat in enumerate([10.0, 12.0, 14.0, 18.0, 22.0, 30.0, 40.0, 55.0, 80.0, 100.0]):
            ts = now - (10 - idx) * 60
            for svc in DEFAULT_SERVICES:
                self.store.record_check(svc.slug, 200, lat, True, ts=ts, state="operational")

        self.httpd = StatusHTTPServer(("127.0.0.1", 0), self.store)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmpdir.cleanup()

    def _get(self, path: str):
        req = urllib.request.Request(self.base + path, method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, dict(resp.headers.items()), resp.read().decode("utf-8")

    def test_health(self) -> None:
        code, headers, body = self._get("/health")
        self.assertEqual(code, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        self.assertEqual(json.loads(body), {"ok": True})

    def test_status_page_html(self) -> None:
        code, headers, body = self._get("/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", headers.get("Content-Type", ""))
        self.assertIn("All Systems Operational", body)
        self.assertIn("AgentShield Proxy", body)
        self.assertIn("CompetePulse", body)
        self.assertIn("ContractWatch", body)
        self.assertIn("HookForge", body)
        self.assertIn("curl https://status.iafri.com/api/status", body)
        self.assertNotIn("x402", body.lower())

    def test_api_status(self) -> None:
        code, headers, body = self._get("/api/status")
        self.assertEqual(code, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        data = json.loads(body)
        self.assertEqual(data["status"], "operational")
        self.assertEqual(data["services_total"], 4)
        self.assertEqual(data["services_operational"], 4)
        self.assertEqual(data["uptime_24h_pct"], 100.0)
        self.assertEqual(data["uptime_30d_pct"], 100.0)
        self.assertEqual(len(data["services"]), 4)
        hf = next(s for s in data["services"] if s["slug"] == "hookforge")
        self.assertEqual(hf["http_status"], 200)
        self.assertEqual(hf["p95_latency_ms"], 91.0)
        self.assertEqual(len(hf["recent_ticks"]), 10)
        self.assertIsNotNone(hf["last_checked"])

    def test_api_uptime_and_404(self) -> None:
        code, headers, body = self._get("/api/uptime/hookforge")
        self.assertEqual(code, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        data = json.loads(body)
        self.assertEqual(data["service"]["slug"], "hookforge")
        self.assertEqual(data["latency"]["p50_ms"], 26.0)
        self.assertEqual(data["latency"]["p95_ms"], 91.0)
        self.assertEqual(data["latency"]["p99_ms"], 98.2)
        self.assertEqual(len(data["history"]), 10)

        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/uptime/doesnotexist")
        self.assertEqual(ctx.exception.code, 404)

    def test_api_incidents(self) -> None:
        code, headers, body = self._get("/api/incidents")
        self.assertEqual(code, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        data = json.loads(body)
        self.assertEqual(data["active_count"], 0)
        self.assertEqual(data["incidents"], [])

    def test_api_badges(self) -> None:
        for path in ["/api/badge/all.svg", "/api/badge/agentshield.svg", "/api/badge/hookforge.svg"]:
            code, headers, body = self._get(path)
            self.assertEqual(code, 200)
            self.assertIn("image/svg+xml", headers.get("Content-Type", ""))
            self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
            root = ET.fromstring(body)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn("operational · 100.00%", body)

        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/badge/unknown.svg")
        self.assertEqual(ctx.exception.code, 404)

    def test_cors_preflight(self) -> None:
        req = urllib.request.Request(self.base + "/api/status", method="OPTIONS")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 204)
            self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "*")


if __name__ == "__main__":
    unittest.main()
