#!/usr/bin/env python3
"""iafri Status — Pure-Web2 B2B SaaS Uptime & Monitoring API + Live Public Status Page."""

from __future__ import annotations

import json
import os
import signal
import sys
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional, Tuple

from monitor import DEFAULT_SERVICES, StatusStore, log, render_badge_svg
from ui import render_status_page


class ProberThread(threading.Thread):
    """Background daemon thread probing all monitored SaaS services on an interval."""

    def __init__(self, store: StatusStore, interval_seconds: float = 60.0) -> None:
        super().__init__(name="status-prober", daemon=True)
        self.store = store
        self.interval_seconds = max(5.0, float(interval_seconds))
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        log(f"PROBER thread started (interval={self.interval_seconds:.0f}s)")
        while not self._stop_event.wait(self.interval_seconds):
            try:
                self.store.probe_all()
            except Exception as exc:  # noqa: BLE001
                log(f"PROBER cycle error: {exc}")
        log("PROBER thread stopped")


class StatusHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address: Tuple[str, int], store: StatusStore) -> None:
        self.store = store
        super().__init__(server_address, StatusRequestHandler)


class StatusRequestHandler(BaseHTTPRequestHandler):
    server: StatusHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        log(f"HTTP {self.address_string()} - {format % args}")

    def _send_bytes(
        self,
        body: bytes,
        status: int = HTTPStatus.OK,
        content_type: str = "application/json; charset=utf-8",
        cors: bool = True,
        cache_control: str = "no-cache, max-age=0",
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        if cors:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(raw, status=status, content_type="application/json; charset=utf-8", cors=True)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send_bytes(b"", status=HTTPStatus.NO_CONTENT, content_type="text/plain", cors=True)

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/health":
            self._send_json({"ok": True})
            return

        if path == "/":
            status_data = self.server.store.get_overall_status()
            inc_data = self.server.store.get_incidents(limit=20)
            html = render_status_page(status_data, inc_data).encode("utf-8")
            self._send_bytes(
                html,
                status=HTTPStatus.OK,
                content_type="text/html; charset=utf-8",
                cors=False,
                cache_control="no-cache, max-age=15",
            )
            return

        if path == "/api/status":
            self._send_json(self.server.store.get_overall_status())
            return

        if path == "/api/incidents":
            limit = int(qs.get("limit", ["50"])[0]) if qs.get("limit", [""])[0].isdigit() else 50
            self._send_json(self.server.store.get_incidents(limit=limit))
            return

        if path.startswith("/api/uptime/"):
            slug = path[len("/api/uptime/") :].strip("/")
            limit = int(qs.get("limit", ["120"])[0]) if qs.get("limit", [""])[0].isdigit() else 120
            data = self.server.store.get_service_uptime(slug, limit=limit)
            if data is None:
                self._send_json({"error": "service_not_found", "slug": slug}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json(data)
            return

        if path.startswith("/api/badge/") and path.endswith(".svg"):
            slug = path[len("/api/badge/") : -len(".svg")].strip("/")
            overall = self.server.store.get_overall_status()
            if slug == "all":
                svg = render_badge_svg("iafri status", overall["status"], overall["uptime_30d_pct"])
                self._send_bytes(
                    svg.encode("utf-8"),
                    status=HTTPStatus.OK,
                    content_type="image/svg+xml; charset=utf-8",
                    cors=True,
                    cache_control="no-cache, max-age=30",
                )
                return

            matched = next((s for s in overall["services"] if s["slug"] == slug), None)
            if matched is None:
                self._send_json({"error": "service_not_found", "slug": slug}, status=HTTPStatus.NOT_FOUND)
                return

            svg = render_badge_svg(matched["slug"], matched["status"], matched["uptime_30d_pct"])
            self._send_bytes(
                svg.encode("utf-8"),
                status=HTTPStatus.OK,
                content_type="image/svg+xml; charset=utf-8",
                cors=True,
                cache_control="no-cache, max-age=30",
            )
            return

        self._send_json({"error": "not_found", "path": path}, status=HTTPStatus.NOT_FOUND)


def create_app(
    host: str = "127.0.0.1",
    port: int = 8795,
    db_path: str = "status.db",
    probe_interval: float = 60.0,
    check_public: bool = True,
    initial_probe: bool = True,
) -> Tuple[StatusHTTPServer, ProberThread, StatusStore]:
    store = StatusStore(db_path=db_path, services=DEFAULT_SERVICES, check_public=check_public)
    if initial_probe:
        log("STARTUP running initial health probe across all 4 B2B SaaS services...")
        store.probe_all()
    httpd = StatusHTTPServer((host, port), store)
    prober = ProberThread(store, interval_seconds=probe_interval)
    return httpd, prober, store


def main() -> None:
    host = os.environ.get("STATUS_HOST", "127.0.0.1")
    port = int(os.environ.get("STATUS_PORT", "8795"))
    db_path = os.environ.get("STATUS_DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "status.db"))
    probe_interval = float(os.environ.get("STATUS_PROBE_INTERVAL", "60"))
    check_public = os.environ.get("STATUS_PROBE_PUBLIC", "true").lower() in ("1", "true", "yes")

    log(f"BOOT iafri-status-saas host={host} port={port} db={db_path} interval={probe_interval}s check_public={check_public}")
    httpd, prober, _store = create_app(
        host=host,
        port=port,
        db_path=db_path,
        probe_interval=probe_interval,
        check_public=check_public,
        initial_probe=True,
    )
    prober.start()

    def _shutdown(signum: int, _frame: Optional[Any]) -> None:
        log(f"SIGNAL {signum} received, shutting down cleanly...")
        prober.stop()
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    log(f"READY listening on http://{host}:{port}/")
    try:
        httpd.serve_forever()
    finally:
        prober.stop()
        httpd.server_close()
        log("EXIT server closed")


if __name__ == "__main__":
    main()
