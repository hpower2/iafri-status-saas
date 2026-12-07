"""Core monitoring, SQLite persistence, metrics, incident detection, and SVG badges."""

from __future__ import annotations

import datetime as dt
import math
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape


RETENTION_DAYS = 30
RETENTION_SECONDS = RETENTION_DAYS * 86400


def log(msg: str) -> None:
    """Emit timestamped, unbuffered log line."""
    now = dt.datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] {msg}", flush=True)


def utc_iso(ts: Optional[float]) -> Optional[str]:
    if ts is None:
        return None
    return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class ServiceSpec:
    slug: str
    name: str
    description: str
    public_url: str
    local_url: str
    category: str


# 100% Pure Web2 B2B SaaS services only.
DEFAULT_SERVICES: Tuple[ServiceSpec, ...] = (
    ServiceSpec(
        slug="agentshield",
        name="AgentShield Proxy",
        description="AI agent security proxy, PII redaction, and guardrail enforcement.",
        public_url="https://agentshield.iafri.com/",
        local_url="http://127.0.0.1:8791/",
        category="AI Security",
    ),
    ServiceSpec(
        slug="competepulse",
        name="CompetePulse",
        description="Automated competitor intelligence, pricing alerts, and change tracking.",
        public_url="https://competepulse.iafri.com/",
        local_url="http://127.0.0.1:8792/",
        category="Market Intelligence",
    ),
    ServiceSpec(
        slug="contractwatch",
        name="ContractWatch",
        description="SaaS contract monitoring, SLA tracking, and renewal alerts.",
        public_url="https://contractwatch.iafri.com/",
        local_url="http://127.0.0.1:8793/",
        category="Legal Ops",
    ),
    ServiceSpec(
        slug="hookforge",
        name="HookForge",
        description="Reliable webhook delivery, replay, signature verification, and logs.",
        public_url="https://hookforge.iafri.com/",
        local_url="http://127.0.0.1:8794/",
        category="Developer Infrastructure",
    ),
)


def percentile(values: List[float], p: float) -> Optional[float]:
    """Compute linear-interpolated percentile p in [0, 100]."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(float(ordered[0]), 2)
    k = (len(ordered) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(float(ordered[int(k)]), 2)
    d0 = ordered[f] * (c - k)
    d1 = ordered[c] * (k - f)
    return round(float(d0 + d1), 2)


def http_probe(url: str, timeout: float = 5.0) -> Tuple[int, float, bool, Optional[str]]:
    """Probe an HTTP/HTTPS URL and return (status_code, latency_ms, ok, error)."""
    start = time.perf_counter()
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "User-Agent": "iafri-status-monitor/1.0 (+https://status.iafri.com)",
            "Accept": "text/html,application/json,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = int(getattr(resp, "status", 200))
            # Drain minimal body to ensure clean connection close
            resp.read(256)
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            ok = 200 <= code < 400
            err = None if ok else f"HTTP {code}"
            return code, latency_ms, ok, err
    except urllib.error.HTTPError as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        code = int(exc.code)
        return code, latency_ms, False, f"HTTP {code}"
    except Exception as exc:  # noqa: BLE001
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return 0, latency_ms, False, str(exc)[:200]


class StatusStore:
    """Thread-safe SQLite store for uptime checks and automatic incident tracking."""

    def __init__(
        self,
        db_path: str = "status.db",
        services: Tuple[ServiceSpec, ...] = DEFAULT_SERVICES,
        probe_fn: Callable[[str, float], Tuple[int, float, bool, Optional[str]]] = http_probe,
        check_public: bool = True,
        probe_timeout: float = 5.0,
    ) -> None:
        self.db_path = db_path
        self.services: Tuple[ServiceSpec, ...] = services
        self.service_map: Dict[str, ServiceSpec] = {s.slug: s for s in services}
        self.probe_fn = probe_fn
        self.check_public = check_public
        self.probe_timeout = probe_timeout
        self._lock = threading.RLock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS checks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    service_id TEXT NOT NULL,
                    status_code INTEGER NOT NULL,
                    latency_ms REAL NOT NULL,
                    ok INTEGER NOT NULL,
                    state TEXT NOT NULL DEFAULT 'operational',
                    local_status_code INTEGER,
                    local_latency_ms REAL,
                    local_ok INTEGER,
                    public_status_code INTEGER,
                    public_latency_ms REAL,
                    public_ok INTEGER,
                    error TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_checks_service_ts
                    ON checks (service_id, ts DESC);
                CREATE INDEX IF NOT EXISTS idx_checks_ts
                    ON checks (ts DESC);

                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    service_id TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at REAL NOT NULL,
                    resolved_at REAL,
                    last_error TEXT,
                    failed_checks INTEGER NOT NULL DEFAULT 1
                );
                CREATE INDEX IF NOT EXISTS idx_incidents_status_started
                    ON incidents (status, started_at DESC);
                """
            )

    def record_check(
        self,
        service_id: str,
        status_code: int,
        latency_ms: float,
        ok: bool,
        ts: Optional[float] = None,
        state: Optional[str] = None,
        local_status_code: Optional[int] = None,
        local_latency_ms: Optional[float] = None,
        local_ok: Optional[bool] = None,
        public_status_code: Optional[int] = None,
        public_latency_ms: Optional[float] = None,
        public_ok: Optional[bool] = None,
        error: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Insert a check record and update automatic incident state."""
        now = time.time() if ts is None else float(ts)
        computed_state = state or ("operational" if ok else "outage")
        ok_int = 1 if ok else 0

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO checks (
                    ts, service_id, status_code, latency_ms, ok, state,
                    local_status_code, local_latency_ms, local_ok,
                    public_status_code, public_latency_ms, public_ok, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    service_id,
                    int(status_code),
                    round(float(latency_ms), 2),
                    ok_int,
                    computed_state,
                    local_status_code,
                    local_latency_ms,
                    None if local_ok is None else (1 if local_ok else 0),
                    public_status_code,
                    public_latency_ms,
                    None if public_ok is None else (1 if public_ok else 0),
                    error,
                ),
            )
            self._update_incidents_locked(conn, service_id, computed_state, error, now)

        return {
            "ts": now,
            "iso": utc_iso(now),
            "service_id": service_id,
            "status_code": int(status_code),
            "latency_ms": round(float(latency_ms), 2),
            "ok": bool(ok),
            "state": computed_state,
            "error": error,
        }

    def _update_incidents_locked(
        self,
        conn: sqlite3.Connection,
        service_id: str,
        state: str,
        error: Optional[str],
        now: float,
    ) -> None:
        svc = self.service_map.get(service_id)
        svc_name = svc.name if svc else service_id
        active = conn.execute(
            """
            SELECT id, severity, failed_checks
            FROM incidents
            WHERE service_id = ? AND status = 'ongoing'
            ORDER BY started_at DESC
            LIMIT 1
            """,
            (service_id,),
        ).fetchone()

        if state == "operational":
            if active is not None:
                conn.execute(
                    """
                    UPDATE incidents
                    SET status = 'resolved', resolved_at = ?
                    WHERE id = ?
                    """,
                    (now, active["id"]),
                )
                log(f"INCIDENT RESOLVED: {svc_name} (incident #{active['id']})")
            return

        # state is 'degraded' or 'outage'
        severity = "outage" if state == "outage" else "degraded"
        if active is None:
            title = (
                f"{svc_name} service outage"
                if severity == "outage"
                else f"{svc_name} degraded edge connectivity"
            )
            cur = conn.execute(
                """
                INSERT INTO incidents (
                    service_id, severity, title, status, started_at, resolved_at, last_error, failed_checks
                ) VALUES (?, ?, ?, 'ongoing', ?, NULL, ?, 1)
                """,
                (service_id, severity, title, now, error or severity),
            )
            log(f"INCIDENT OPENED: {title} (incident #{cur.lastrowid}, error={error})")
        else:
            new_severity = "outage" if (active["severity"] == "outage" or severity == "outage") else "degraded"
            new_title = (
                f"{svc_name} service outage"
                if new_severity == "outage"
                else f"{svc_name} degraded edge connectivity"
            )
            conn.execute(
                """
                UPDATE incidents
                SET severity = ?, title = ?, last_error = ?, failed_checks = failed_checks + 1
                WHERE id = ?
                """,
                (new_severity, new_title, error or severity, active["id"]),
            )

    def prune_old_checks(self, now: Optional[float] = None) -> int:
        cutoff = (time.time() if now is None else float(now)) - RETENTION_SECONDS
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM checks WHERE ts < ?", (cutoff,))
            return cur.rowcount

    def probe_service(self, spec: ServiceSpec) -> Dict[str, Any]:
        """Run loopback + optional public probe for a single service and persist."""
        l_code, l_ms, l_ok, l_err = self.probe_fn(spec.local_url, self.probe_timeout)

        p_code: Optional[int] = None
        p_ms: Optional[float] = None
        p_ok: Optional[bool] = None
        p_err: Optional[str] = None
        if self.check_public and spec.public_url:
            p_code, p_ms, p_ok, p_err = self.probe_fn(spec.public_url, self.probe_timeout)

        if l_ok and (not self.check_public or p_ok):
            ok = True
            state = "operational"
            status_code = p_code if (self.check_public and p_code) else l_code
            latency_ms = l_ms
            error = None
        elif l_ok and self.check_public and not p_ok:
            ok = False
            state = "degraded"
            status_code = p_code or 0
            latency_ms = p_ms if p_ms is not None else l_ms
            error = f"Public check failed ({p_err}); loopback OK ({l_code}, {l_ms}ms)"
        else:
            ok = False
            state = "outage"
            status_code = l_code
            latency_ms = l_ms
            error = f"Loopback check failed ({l_err})"

        result = self.record_check(
            service_id=spec.slug,
            status_code=status_code,
            latency_ms=latency_ms,
            ok=ok,
            state=state,
            local_status_code=l_code,
            local_latency_ms=l_ms,
            local_ok=l_ok,
            public_status_code=p_code,
            public_latency_ms=p_ms,
            public_ok=p_ok,
            error=error,
        )
        return result

    def probe_all(self) -> List[Dict[str, Any]]:
        """Probe all registered SaaS services and prune expired history."""
        results: List[Dict[str, Any]] = []
        for spec in self.services:
            res = self.probe_service(spec)
            results.append(res)
            log(
                f"PROBE {spec.slug:<14} state={res['state']:<11} "
                f"http={res['status_code']:<3} latency={res['latency_ms']}ms"
                + (f" err={res['error']}" if res["error"] else "")
            )
        pruned = self.prune_old_checks()
        if pruned:
            log(f"PRUNE removed {pruned} check rows older than {RETENTION_DAYS}d")
        return results

    def _service_metrics_locked(
        self, conn: sqlite3.Connection, spec: ServiceSpec, now: float
    ) -> Dict[str, Any]:
        cutoff_24h = now - 86400
        cutoff_30d = now - RETENTION_SECONDS

        latest = conn.execute(
            """
            SELECT ts, status_code, latency_ms, ok, state,
                   local_status_code, local_latency_ms, local_ok,
                   public_status_code, public_latency_ms, public_ok, error
            FROM checks
            WHERE service_id = ?
            ORDER BY ts DESC
            LIMIT 1
            """,
            (spec.slug,),
        ).fetchone()

        rows_24h = conn.execute(
            """
            SELECT ok, latency_ms
            FROM checks
            WHERE service_id = ? AND ts >= ?
            """,
            (spec.slug, cutoff_24h),
        ).fetchall()

        rows_30d = conn.execute(
            """
            SELECT ok, latency_ms
            FROM checks
            WHERE service_id = ? AND ts >= ?
            """,
            (spec.slug, cutoff_30d),
        ).fetchall()

        ticks_rows = conn.execute(
            """
            SELECT ts, status_code, latency_ms, ok, state, error
            FROM checks
            WHERE service_id = ?
            ORDER BY ts DESC
            LIMIT 30
            """,
            (spec.slug,),
        ).fetchall()

        def calc_uptime(rows: List[sqlite3.Row]) -> float:
            if not rows:
                return 100.0
            ok_count = sum(1 for r in rows if r["ok"])
            return round((ok_count / len(rows)) * 100.0, 2)

        latencies_24h = [float(r["latency_ms"]) for r in rows_24h if r["latency_ms"] is not None]
        latencies_30d = [float(r["latency_ms"]) for r in rows_30d if r["latency_ms"] is not None]
        lat_source = latencies_24h if latencies_24h else latencies_30d

        recent_ticks = [
            {
                "ts": r["ts"],
                "iso": utc_iso(r["ts"]),
                "status_code": r["status_code"],
                "latency_ms": r["latency_ms"],
                "ok": bool(r["ok"]),
                "status": r["state"],
                "error": r["error"],
            }
            for r in reversed(ticks_rows)
        ]

        current_status = latest["state"] if latest else "operational"
        return {
            "id": spec.slug,
            "slug": spec.slug,
            "name": spec.name,
            "description": spec.description,
            "category": spec.category,
            "url": spec.public_url,
            "status": current_status,
            "http_status": latest["status_code"] if latest else None,
            "latency_ms": latest["latency_ms"] if latest else None,
            "local_latency_ms": latest["local_latency_ms"] if latest else None,
            "public_latency_ms": latest["public_latency_ms"] if latest else None,
            "p50_latency_ms": percentile(lat_source, 50),
            "p95_latency_ms": percentile(lat_source, 95),
            "p99_latency_ms": percentile(lat_source, 99),
            "uptime_24h_pct": calc_uptime(rows_24h),
            "uptime_30d_pct": calc_uptime(rows_30d),
            "checks_24h": len(rows_24h),
            "checks_30d": len(rows_30d),
            "last_checked": utc_iso(latest["ts"]) if latest else None,
            "last_error": latest["error"] if latest else None,
            "recent_ticks": recent_ticks,
        }

    def get_overall_status(self, now: Optional[float] = None) -> Dict[str, Any]:
        ts_now = time.time() if now is None else float(now)
        with self._lock, self._connect() as conn:
            services_data = [self._service_metrics_locked(conn, spec, ts_now) for spec in self.services]
            active_incidents = conn.execute(
                "SELECT COUNT(*) AS cnt FROM incidents WHERE status = 'ongoing'"
            ).fetchone()["cnt"]

        states = [s["status"] for s in services_data]
        if any(st == "outage" for st in states):
            overall = "outage"
        elif any(st == "degraded" for st in states):
            overall = "degraded"
        else:
            overall = "operational"

        uptime_24h = round(
            sum(s["uptime_24h_pct"] for s in services_data) / len(services_data), 2
        ) if services_data else 100.0
        uptime_30d = round(
            sum(s["uptime_30d_pct"] for s in services_data) / len(services_data), 2
        ) if services_data else 100.0

        return {
            "status": overall,
            "updated_at": utc_iso(ts_now),
            "services_total": len(services_data),
            "services_operational": sum(1 for s in services_data if s["status"] == "operational"),
            "uptime_24h_pct": uptime_24h,
            "uptime_30d_pct": uptime_30d,
            "active_incidents": int(active_incidents),
            "services": services_data,
        }

    def get_service_uptime(self, slug: str, limit: int = 120, now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        spec = self.service_map.get(slug)
        if not spec:
            return None
        ts_now = time.time() if now is None else float(now)
        limit = max(1, min(int(limit), 1000))

        with self._lock, self._connect() as conn:
            summary = self._service_metrics_locked(conn, spec, ts_now)
            history_rows = conn.execute(
                """
                SELECT ts, status_code, latency_ms, ok, state,
                       local_status_code, local_latency_ms,
                       public_status_code, public_latency_ms, error
                FROM checks
                WHERE service_id = ?
                ORDER BY ts DESC
                LIMIT ?
                """,
                (slug, limit),
            ).fetchall()

            all_lat_rows = conn.execute(
                """
                SELECT latency_ms
                FROM checks
                WHERE service_id = ? AND ts >= ?
                """,
                (slug, ts_now - RETENTION_SECONDS),
            ).fetchall()

        all_lats = [float(r["latency_ms"]) for r in all_lat_rows if r["latency_ms"] is not None]
        history = [
            {
                "ts": r["ts"],
                "iso": utc_iso(r["ts"]),
                "status_code": r["status_code"],
                "latency_ms": r["latency_ms"],
                "ok": bool(r["ok"]),
                "status": r["state"],
                "local_status_code": r["local_status_code"],
                "local_latency_ms": r["local_latency_ms"],
                "public_status_code": r["public_status_code"],
                "public_latency_ms": r["public_latency_ms"],
                "error": r["error"],
            }
            for r in reversed(history_rows)
        ]

        return {
            "service": {
                "id": spec.slug,
                "slug": spec.slug,
                "name": spec.name,
                "description": spec.description,
                "category": spec.category,
                "url": spec.public_url,
            },
            "status": summary["status"],
            "http_status": summary["http_status"],
            "last_checked": summary["last_checked"],
            "uptime_24h_pct": summary["uptime_24h_pct"],
            "uptime_30d_pct": summary["uptime_30d_pct"],
            "latency": {
                "latest_ms": summary["latency_ms"],
                "p50_ms": percentile(all_lats, 50),
                "p95_ms": percentile(all_lats, 95),
                "p99_ms": percentile(all_lats, 99),
                "avg_ms": round(sum(all_lats) / len(all_lats), 2) if all_lats else None,
                "min_ms": round(min(all_lats), 2) if all_lats else None,
                "max_ms": round(max(all_lats), 2) if all_lats else None,
            },
            "total_checks_30d": len(all_lats),
            "history": history,
        }

    def get_incidents(self, limit: int = 50) -> Dict[str, Any]:
        limit = max(1, min(int(limit), 200))
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, service_id, severity, title, status,
                       started_at, resolved_at, last_error, failed_checks
                FROM incidents
                ORDER BY started_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        items = []
        for r in rows:
            svc = self.service_map.get(r["service_id"])
            duration_sec: Optional[int] = None
            if r["resolved_at"] is not None:
                duration_sec = max(0, int(round(r["resolved_at"] - r["started_at"])))
            items.append(
                {
                    "id": r["id"],
                    "service_id": r["service_id"],
                    "service_name": svc.name if svc else r["service_id"],
                    "severity": r["severity"],
                    "title": r["title"],
                    "status": r["status"],
                    "started_at": utc_iso(r["started_at"]),
                    "resolved_at": utc_iso(r["resolved_at"]),
                    "duration_seconds": duration_sec,
                    "last_error": r["last_error"],
                    "failed_checks": r["failed_checks"],
                }
            )

        return {
            "active_count": sum(1 for i in items if i["status"] == "ongoing"),
            "total_count": len(items),
            "incidents": items,
        }


def render_badge_svg(label: str, status: str, uptime_pct: float) -> str:
    """Render a crisp shields.io-style flat SVG status badge."""
    status_lower = (status or "operational").lower()
    if status_lower == "operational":
        color = "#10b981"  # emerald-500
    elif status_lower == "degraded":
        color = "#f59e0b"  # amber-500
    else:
        color = "#ef4444"  # red-500

    value = f"{status_lower} · {uptime_pct:.2f}%"
    safe_label = xml_escape(label)
    safe_value = xml_escape(value)

    # Approximate character widths for Verdana 11px
    label_w = max(56, len(label) * 7 + 16)
    value_w = max(92, len(value) * 7 + 16)
    total_w = label_w + value_w
    label_x = label_w / 2.0
    value_x = label_w + (value_w / 2.0)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="20" role="img" '
        f'aria-label="{safe_label}: {safe_value}">'
        f"<title>{safe_label}: {safe_value}</title>"
        '<linearGradient id="s" x2="0" y2="100%">'
        '<stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
        '<stop offset="1" stop-opacity=".1"/>'
        "</linearGradient>"
        f'<clipPath id="r"><rect width="{total_w}" height="20" rx="3" fill="#fff"/></clipPath>'
        '<g clip-path="url(#r)">'
        f'<rect width="{label_w}" height="20" fill="#18181b"/>'
        f'<rect x="{label_w}" width="{value_w}" height="20" fill="{color}"/>'
        f'<rect width="{total_w}" height="20" fill="url(#s)"/>'
        "</g>"
        '<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
        'text-rendering="geometricPrecision" font-size="11">'
        f'<text aria-hidden="true" x="{label_x:.1f}" y="15" fill="#010101" fill-opacity=".3">{safe_label}</text>'
        f'<text x="{label_x:.1f}" y="14" fill="#fff">{safe_label}</text>'
        f'<text aria-hidden="true" x="{value_x:.1f}" y="15" fill="#010101" fill-opacity=".3">{safe_value}</text>'
        f'<text x="{value_x:.1f}" y="14" fill="#fff">{safe_value}</text>'
        "</g>"
        "</svg>"
    )
