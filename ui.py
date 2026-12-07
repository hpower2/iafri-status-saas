"""Dark obsidian Linear/Stripe-grade public status page HTML/CSS/JS."""

from __future__ import annotations

import json
from typing import Any, Dict


def render_status_page(initial_status: Dict[str, Any], initial_incidents: Dict[str, Any]) -> str:
    """Render the live public status page with initial hydrated payload."""
    boot_json = json.dumps(
        {"status": initial_status, "incidents": initial_incidents},
        separators=(",", ":"),
    ).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>iafri Status — Real-Time B2B SaaS Uptime &amp; Monitoring</title>
  <meta name="description" content="Live operational status, latency metrics, and public monitoring API for iafri B2B SaaS products: AgentShield Proxy, CompetePulse, ContractWatch, and HookForge." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg: #07080a;
      --bg-elevated: #0d0f14;
      --bg-card: rgba(17, 19, 25, 0.78);
      --border: rgba(255, 255, 255, 0.08);
      --border-strong: rgba(255, 255, 255, 0.14);
      --text: #f4f4f5;
      --text-muted: #9ca3af;
      --text-dim: #6b7280;
      --emerald: #10b981;
      --emerald-soft: rgba(16, 185, 129, 0.14);
      --emerald-border: rgba(16, 185, 129, 0.32);
      --amber: #f59e0b;
      --amber-soft: rgba(245, 158, 11, 0.14);
      --amber-border: rgba(245, 158, 11, 0.34);
      --red: #ef4444;
      --red-soft: rgba(239, 68, 68, 0.14);
      --red-border: rgba(239, 68, 68, 0.34);
      --indigo: #6366f1;
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      background: var(--bg);
      color: var(--text);
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      -webkit-font-smoothing: antialiased;
      min-height: 100vh;
      line-height: 1.5;
    }}

    body {{
      background-image:
        radial-gradient(ellipse 80% 50% at 50% -15%, rgba(16, 185, 129, 0.12), transparent 65%),
        radial-gradient(ellipse 50% 35% at 85% 15%, rgba(99, 102, 241, 0.08), transparent 60%);
    }}

    .mono {{ font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace; }}

    .container {{
      max-width: 980px;
      margin: 0 auto;
      padding: 28px 20px 72px;
    }}

    /* Header */
    .topbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding-bottom: 24px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 28px;
      flex-wrap: wrap;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
      text-decoration: none;
      color: var(--text);
    }}
    .brand-mark {{
      width: 34px;
      height: 34px;
      border-radius: 9px;
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.22), rgba(99, 102, 241, 0.22));
      border: 1px solid rgba(16, 185, 129, 0.35);
      display: grid;
      place-items: center;
      box-shadow: 0 0 24px rgba(16, 185, 129, 0.15);
    }}
    .brand-title {{
      font-size: 16px;
      font-weight: 600;
      letter-spacing: -0.02em;
    }}
    .brand-sub {{
      font-size: 12px;
      color: var(--text-dim);
    }}
    .topbar-meta {{
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 12px;
      color: var(--text-muted);
    }}
    .pill-live {{
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 5px 10px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--border);
    }}
    .dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--emerald);
      box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.65);
      animation: pulse 2.2s infinite;
    }}
    .dot.degraded {{ background: var(--amber); animation: none; }}
    .dot.outage {{ background: var(--red); animation: none; }}
    @keyframes pulse {{
      0% {{ box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.55); }}
      70% {{ box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }}
      100% {{ box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }}
    }}

    /* Hero Status Banner */
    .hero-banner {{
      border-radius: 16px;
      padding: 26px 28px;
      border: 1px solid var(--emerald-border);
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.14) 0%, rgba(13, 15, 20, 0.85) 70%);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 20px;
      margin-bottom: 22px;
      flex-wrap: wrap;
      box-shadow: 0 12px 40px rgba(0, 0, 0, 0.35);
    }}
    .hero-banner.degraded {{
      border-color: var(--amber-border);
      background: linear-gradient(135deg, rgba(245, 158, 11, 0.14) 0%, rgba(13, 15, 20, 0.88) 70%);
    }}
    .hero-banner.outage {{
      border-color: var(--red-border);
      background: linear-gradient(135deg, rgba(239, 68, 68, 0.16) 0%, rgba(13, 15, 20, 0.88) 70%);
    }}
    .hero-left {{
      display: flex;
      align-items: center;
      gap: 16px;
    }}
    .hero-icon {{
      width: 44px;
      height: 44px;
      border-radius: 12px;
      display: grid;
      place-items: center;
      background: var(--emerald-soft);
      border: 1px solid var(--emerald-border);
      color: var(--emerald);
      flex-shrink: 0;
    }}
    .hero-banner.degraded .hero-icon {{
      background: var(--amber-soft);
      border-color: var(--amber-border);
      color: var(--amber);
    }}
    .hero-banner.outage .hero-icon {{
      background: var(--red-soft);
      border-color: var(--red-border);
      color: var(--red);
    }}
    .hero-title {{
      font-size: 22px;
      font-weight: 700;
      letter-spacing: -0.025em;
    }}
    .hero-sub {{
      font-size: 13px;
      color: var(--text-muted);
      margin-top: 2px;
    }}
    .hero-badge-wrap {{
      display: flex;
      align-items: center;
      gap: 10px;
    }}

    /* Summary Strip */
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
      margin-bottom: 28px;
    }}
    @media (max-width: 720px) {{
      .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }}
    }}
    .kpi {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
    }}
    .kpi-label {{
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-dim);
      margin-bottom: 4px;
    }}
    .kpi-value {{
      font-size: 20px;
      font-weight: 600;
      letter-spacing: -0.02em;
    }}

    /* Section Header */
    .section-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 14px;
    }}
    .section-title {{
      font-size: 14px;
      font-weight: 600;
      color: var(--text);
      letter-spacing: -0.01em;
    }}
    .section-hint {{
      font-size: 12px;
      color: var(--text-dim);
    }}

    /* Service Cards */
    .services-grid {{
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 14px;
      margin-bottom: 28px;
    }}
    @media (max-width: 760px) {{
      .services-grid {{ grid-template-columns: 1fr; }}
    }}
    .service-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 20px;
      transition: border-color 0.18s ease, transform 0.18s ease;
    }}
    .service-card:hover {{
      border-color: var(--border-strong);
      transform: translateY(-1px);
    }}
    .svc-top {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 8px;
    }}
    .svc-name {{
      font-size: 15px;
      font-weight: 600;
      letter-spacing: -0.01em;
    }}
    .svc-cat {{
      font-size: 11px;
      color: var(--text-dim);
      margin-top: 2px;
    }}
    .status-pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      font-weight: 600;
      padding: 4px 10px;
      border-radius: 999px;
      text-transform: capitalize;
      white-space: nowrap;
    }}
    .status-pill.operational {{
      color: #34d399;
      background: var(--emerald-soft);
      border: 1px solid var(--emerald-border);
    }}
    .status-pill.degraded {{
      color: #fbbf24;
      background: var(--amber-soft);
      border: 1px solid var(--amber-border);
    }}
    .status-pill.outage {{
      color: #f87171;
      background: var(--red-soft);
      border: 1px solid var(--red-border);
    }}
    .svc-desc {{
      font-size: 12.5px;
      color: var(--text-muted);
      margin-bottom: 14px;
      min-height: 36px;
    }}

    /* 30-bar sparkline */
    .sparkline-wrap {{
      margin-bottom: 14px;
    }}
    .sparkline {{
      display: grid;
      grid-template-columns: repeat(30, 1fr);
      gap: 3px;
      height: 28px;
      align-items: end;
    }}
    .bar {{
      height: 100%;
      border-radius: 2px;
      background: rgba(255, 255, 255, 0.06);
      position: relative;
      transition: opacity 0.15s ease, transform 0.15s ease;
    }}
    .bar.ok {{ background: linear-gradient(180deg, #34d399, #10b981); }}
    .bar.degraded {{ background: linear-gradient(180deg, #fbbf24, #d97706); }}
    .bar.outage {{ background: linear-gradient(180deg, #f87171, #dc2626); }}
    .bar:hover {{ opacity: 0.82; transform: scaleY(1.06); }}
    .spark-legend {{
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: var(--text-dim);
      margin-top: 6px;
    }}

    .svc-metrics {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
      font-size: 12px;
    }}
    .metric-pair {{
      display: flex;
      gap: 14px;
      color: var(--text-muted);
    }}
    .metric-pair strong {{
      color: var(--text);
      font-weight: 600;
    }}
    .try-link {{
      color: #34d399;
      text-decoration: none;
      font-weight: 500;
      font-size: 12px;
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 4px 9px;
      border-radius: 7px;
      background: rgba(16, 185, 129, 0.08);
      border: 1px solid rgba(16, 185, 129, 0.22);
      transition: background 0.15s ease, border-color 0.15s ease;
    }}
    .try-link:hover {{
      background: rgba(16, 185, 129, 0.16);
      border-color: rgba(16, 185, 129, 0.45);
    }}

    /* Incidents */
    .panel {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 20px;
      margin-bottom: 22px;
    }}
    .incident-empty {{
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 13px;
      color: var(--text-muted);
    }}
    .incident-item {{
      padding: 12px 0;
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }}
    .incident-item:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .incident-item:first-child {{ padding-top: 0; }}

    /* Collapsible Public API */
    details.api-panel {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      overflow: hidden;
    }}
    details.api-panel summary {{
      list-style: none;
      cursor: pointer;
      padding: 16px 20px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 14px;
      font-weight: 600;
      user-select: none;
    }}
    details.api-panel summary::-webkit-details-marker {{ display: none; }}
    .api-body {{
      padding: 0 20px 20px;
      border-top: 1px solid var(--border);
    }}
    .api-intro {{
      font-size: 12.5px;
      color: var(--text-muted);
      margin: 14px 0;
    }}
    .snippet {{
      background: #060709;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 11px 14px;
      margin-bottom: 10px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      overflow-x: auto;
    }}
    .snippet code {{
      font-size: 12px;
      color: #d1d5db;
      white-space: nowrap;
    }}
    .copy-btn {{
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid var(--border);
      color: var(--text-muted);
      border-radius: 6px;
      padding: 4px 9px;
      font-size: 11px;
      cursor: pointer;
      flex-shrink: 0;
    }}
    .copy-btn:hover {{
      color: var(--text);
      border-color: var(--border-strong);
    }}

    footer {{
      margin-top: 36px;
      padding-top: 20px;
      border-top: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      font-size: 12px;
      color: var(--text-dim);
    }}
    footer a {{
      color: var(--text-muted);
      text-decoration: none;
    }}
    footer a:hover {{ color: var(--text); }}
  </style>
</head>
<body>
  <div class="container">
    <header class="topbar">
      <a class="brand" href="/">
        <div class="brand-mark" aria-hidden="true">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#34d399" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline>
          </svg>
        </div>
        <div>
          <div class="brand-title">iafri Status</div>
          <div class="brand-sub">B2B SaaS Infrastructure &amp; Uptime</div>
        </div>
      </a>
      <div class="topbar-meta">
        <span class="pill-live">
          <span id="live-dot" class="dot"></span>
          <span id="refresh-label" class="mono">Auto-refresh 30s</span>
        </span>
        <span id="updated-at" class="mono">—</span>
      </div>
    </header>

    <section id="hero-banner" class="hero-banner">
      <div class="hero-left">
        <div id="hero-icon" class="hero-icon" aria-hidden="true">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
            <path d="M20 6L9 17l-5-5"></path>
          </svg>
        </div>
        <div>
          <h1 id="hero-title" class="hero-title">All Systems Operational</h1>
          <p id="hero-sub" class="hero-sub">Continuous 60-second health telemetry across all iafri B2B SaaS services.</p>
        </div>
      </div>
      <div class="hero-badge-wrap">
        <a href="/api/badge/all.svg" target="_blank" rel="noopener">
          <img id="overall-badge" src="/api/badge/all.svg" alt="Overall Status Badge" height="20" />
        </a>
      </div>
    </section>

    <section class="kpi-grid">
      <div class="kpi">
        <div class="kpi-label">Services Online</div>
        <div id="kpi-online" class="kpi-value mono">4 / 4</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">30-Day Uptime</div>
        <div id="kpi-uptime" class="kpi-value mono">100.00%</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Avg P95 Latency</div>
        <div id="kpi-p95" class="kpi-value mono">—</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Active Incidents</div>
        <div id="kpi-incidents" class="kpi-value mono">0</div>
      </div>
    </section>

    <div class="section-head">
      <h2 class="section-title">Monitored Services</h2>
      <span class="section-hint">Last 30 health checks per service</span>
    </div>
    <section id="services-grid" class="services-grid"></section>

    <div class="section-head">
      <h2 class="section-title">Recent Incidents</h2>
      <span class="section-hint">Automatic anomaly &amp; downtime detection</span>
    </div>
    <section id="incidents-panel" class="panel"></section>

    <details class="api-panel">
      <summary>
        <span>Public Monitoring API &amp; Embeddable Badges</span>
        <span class="mono" style="font-size:12px;color:var(--text-dim);">CORS * · JSON / SVG ▾</span>
      </summary>
      <div class="api-body">
        <p class="api-intro">
          Integrate live uptime telemetry directly into your dashboards, Slack alerts, or GitHub READMEs. No API key required.
        </p>
        <div class="snippet">
          <code class="mono">curl https://status.iafri.com/api/status</code>
          <button class="copy-btn" data-copy="curl https://status.iafri.com/api/status">Copy</button>
        </div>
        <div class="snippet">
          <code class="mono">curl https://status.iafri.com/api/uptime/hookforge</code>
          <button class="copy-btn" data-copy="curl https://status.iafri.com/api/uptime/hookforge">Copy</button>
        </div>
        <div class="snippet">
          <code class="mono">curl https://status.iafri.com/api/incidents</code>
          <button class="copy-btn" data-copy="curl https://status.iafri.com/api/incidents">Copy</button>
        </div>
        <div class="snippet">
          <code class="mono">![iafri Status](https://status.iafri.com/api/badge/all.svg)</code>
          <button class="copy-btn" data-copy="![iafri Status](https://status.iafri.com/api/badge/all.svg)">Copy</button>
        </div>
      </div>
    </details>

    <footer>
      <span>&copy; 2026 iafri B2B SaaS Suite &middot; Pure-Web2 Infrastructure Telemetry</span>
      <div style="display:flex;gap:14px;">
        <a href="/api/status">JSON API</a>
        <a href="/api/incidents">Incidents</a>
        <a href="/api/badge/all.svg">SVG Badge</a>
        <a href="/health">Health</a>
      </div>
    </footer>
  </div>

  <script id="boot-data" type="application/json">{boot_json}</script>
  <script>
    (function () {{
      const boot = JSON.parse(document.getElementById('boot-data').textContent);

      function esc(str) {{
        return String(str == null ? '' : str)
          .replace(/&/g, '&amp;')
          .replace(/</g, '&lt;')
          .replace(/>/g, '&gt;')
          .replace(/"/g, '&quot;');
      }}

      function fmtMs(v) {{
        if (v == null) return '—';
        return Number(v).toFixed(1) + ' ms';
      }}

      function renderStatus(data, incData) {{
        const overall = data.status || 'operational';
        const banner = document.getElementById('hero-banner');
        const dot = document.getElementById('live-dot');
        banner.className = 'hero-banner ' + (overall === 'operational' ? '' : overall);
        dot.className = 'dot ' + (overall === 'operational' ? '' : overall);

        const titleMap = {{
          operational: 'All Systems Operational',
          degraded: 'Partial System Degradation',
          outage: 'Service Outage Detected'
        }};
        document.getElementById('hero-title').textContent = titleMap[overall] || 'All Systems Operational';
        document.getElementById('updated-at').textContent = data.updated_at ? 'Updated ' + data.updated_at : '—';

        const svcs = data.services || [];
        document.getElementById('kpi-online').textContent = (data.services_operational ?? svcs.length) + ' / ' + (data.services_total ?? svcs.length);
        document.getElementById('kpi-uptime').textContent = Number(data.uptime_30d_pct ?? 100).toFixed(2) + '%';

        const p95s = svcs.map(s => s.p95_latency_ms).filter(v => v != null);
        const avgP95 = p95s.length ? (p95s.reduce((a, b) => a + b, 0) / p95s.length) : null;
        document.getElementById('kpi-p95').textContent = fmtMs(avgP95);
        document.getElementById('kpi-incidents').textContent = String(data.active_incidents ?? 0);

        const grid = document.getElementById('services-grid');
        grid.innerHTML = svcs.map(s => {{
          const ticks = s.recent_ticks || [];
          const padCount = Math.max(0, 30 - ticks.length);
          let bars = '';
          for (let i = 0; i < padCount; i++) {{
            bars += '<div class="bar" title="No data yet"></div>';
          }}
          for (const t of ticks.slice(-30)) {{
            const cls = t.ok ? 'ok' : (t.status === 'degraded' ? 'degraded' : 'outage');
            const tip = `${{t.iso || ''}} · HTTP ${{t.status_code}} · ${{t.latency_ms}}ms`;
            bars += `<div class="bar ${{cls}}" title="${{esc(tip)}}"></div>`;
          }}
          return `
            <article class="service-card">
              <div class="svc-top">
                <div>
                  <div class="svc-name">${{esc(s.name)}}</div>
                  <div class="svc-cat">${{esc(s.category || 'SaaS')}}</div>
                </div>
                <span class="status-pill ${{esc(s.status)}}">${{esc(s.status)}}</span>
              </div>
              <p class="svc-desc">${{esc(s.description)}}</p>
              <div class="sparkline-wrap">
                <div class="sparkline">${{bars}}</div>
                <div class="spark-legend mono">
                  <span>30 checks ago</span>
                  <span>${{Number(s.uptime_30d_pct ?? 100).toFixed(2)}}% uptime</span>
                  <span>Now</span>
                </div>
              </div>
              <div class="svc-metrics">
                <div class="metric-pair mono">
                  <span>Latency <strong>${{fmtMs(s.latency_ms)}}</strong></span>
                  <span>P95 <strong>${{fmtMs(s.p95_latency_ms)}}</strong></span>
                </div>
                <a class="try-link" href="${{esc(s.url)}}" target="_blank" rel="noopener">Try Free &rarr;</a>
              </div>
            </article>
          `;
        }}).join('');

        const incPanel = document.getElementById('incidents-panel');
        const incidents = (incData && incData.incidents) ? incData.incidents : [];
        if (!incidents.length) {{
          incPanel.innerHTML = `
            <div class="incident-empty">
              <span class="dot"></span>
              <span>No incidents detected. All monitored B2B SaaS endpoints are healthy.</span>
            </div>
          `;
        }} else {{
          incPanel.innerHTML = incidents.slice(0, 10).map(inc => `
            <div class="incident-item">
              <div>
                <div style="font-weight:600;font-size:13.5px;">${{esc(inc.title)}}</div>
                <div style="font-size:12px;color:var(--text-muted);margin-top:2px;">
                  ${{esc(inc.service_name)}} &middot; ${{esc(inc.last_error || inc.severity)}}
                </div>
              </div>
              <div class="mono" style="text-align:right;font-size:11.5px;color:var(--text-dim);">
                <span class="status-pill ${{inc.status === 'resolved' ? 'operational' : inc.severity}}">${{esc(inc.status)}}</span>
                <div style="margin-top:4px;">${{esc(inc.started_at)}}</div>
              </div>
            </div>
          `).join('');
        }}
      }}

      renderStatus(boot.status, boot.incidents);

      document.querySelectorAll('.copy-btn').forEach(btn => {{
        btn.addEventListener('click', () => {{
          const text = btn.getAttribute('data-copy');
          if (navigator.clipboard && text) {{
            navigator.clipboard.writeText(text).then(() => {{
              btn.textContent = 'Copied';
              setTimeout(() => {{ btn.textContent = 'Copy'; }}, 1500);
            }});
          }}
        }});
      }});

      let countdown = 30;
      async function refresh() {{
        try {{
          const [sRes, iRes] = await Promise.all([
            fetch('/api/status', {{ cache: 'no-store' }}),
            fetch('/api/incidents', {{ cache: 'no-store' }})
          ]);
          if (sRes.ok && iRes.ok) {{
            const sData = await sRes.json();
            const iData = await iRes.json();
            renderStatus(sData, iData);
            const badge = document.getElementById('overall-badge');
            if (badge) badge.src = '/api/badge/all.svg?t=' + Date.now();
          }}
        }} catch (_) {{
          // Ignore transient refresh errors
        }}
      }}

      setInterval(() => {{
        countdown -= 1;
        if (countdown <= 0) {{
          countdown = 30;
          refresh();
        }}
        const lbl = document.getElementById('refresh-label');
        if (lbl) lbl.textContent = 'Refresh in ' + countdown + 's';
      }}, 1000);
    }})();
  </script>
</body>
</html>
"""
