# iafri Status — B2B SaaS Uptime & Monitoring API

Live public status page and zero-dependency JSON/SVG monitoring API for the iafri B2B SaaS suite (`https://status.iafri.com`).

## Monitored Services

- **AgentShield Proxy** (`agentshield`) — `https://agentshield.iafri.com/`
- **CompetePulse** (`competepulse`) — `https://competepulse.iafri.com/`
- **ContractWatch** (`contractwatch`) — `https://contractwatch.iafri.com/`
- **HookForge** (`hookforge`) — `https://hookforge.iafri.com/`

## Features

- **Zero external dependencies:** Python 3 standard library + SQLite (WAL mode, 30-day retention).
- **Dual-path background prober:** Runs every 60s (and immediately on boot) against both local loopback and public HTTPS endpoints.
- **Automatic incident detection:** Opens incidents on downtime or edge degradation and resolves them automatically upon recovery.
- **Public Monitoring API (CORS `*`):**
  - `GET /` — Live dark-mode public status page with 30-bar sparklines and 30s auto-refresh.
  - `GET /api/status` — Overall status, per-service HTTP status, latency, P95 latency, 24h & 30d uptime %, and last 30 ticks.
  - `GET /api/uptime/<slug>` — Detailed check history and P50/P95/P99 latency metrics for a single service.
  - `GET /api/incidents` — Automatically detected ongoing and resolved incidents.
  - `GET /api/badge/<slug>.svg` and `GET /api/badge/all.svg` — Shields.io-style embeddable SVG status badges.
  - `GET /health` — Lightweight `{"ok": true}` health check.

## Quick Start

```bash
python3 -u server.py
```

### Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `STATUS_HOST` | `127.0.0.1` | Bind host |
| `STATUS_PORT` | `8795` | Bind port |
| `STATUS_DB_PATH` | `./status.db` | SQLite database file path |
| `STATUS_PROBE_INTERVAL` | `60` | Probe cadence in seconds |
| `STATUS_PROBE_PUBLIC` | `true` | Also probe public `https://` URLs |

## Tests

```bash
python3 -m unittest discover -s tests -v
```
