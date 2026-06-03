from __future__ import annotations

import json
import logging
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from activity_tracker.config import AppConfig
from activity_tracker.db.storage import Storage
from activity_tracker.reports.daily_report import DailyReportGenerator
from activity_tracker.stats import recent_timeline, summarize_day

logger = logging.getLogger(__name__)

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Activity Tracker</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #0f1117;
      color: #e8eaed;
      padding: 2rem;
      max-width: 900px;
      margin: 0 auto;
    }
    h1 { font-size: 1.5rem; font-weight: 600; margin-bottom: 0.25rem; }
    .subtitle { color: #9aa0a6; font-size: 0.9rem; margin-bottom: 2rem; }
    .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 1rem; margin-bottom: 2rem; }
    .card {
      background: #1a1d27;
      border: 1px solid #2d3142;
      border-radius: 12px;
      padding: 1.25rem;
    }
    .card .label { color: #9aa0a6; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; }
    .card .value { font-size: 1.75rem; font-weight: 600; margin-top: 0.35rem; }
    section { margin-bottom: 2rem; }
    h2 { font-size: 1rem; font-weight: 600; margin-bottom: 0.75rem; color: #bdc1c6; }
    table { width: 100%; border-collapse: collapse; background: #1a1d27; border-radius: 12px; overflow: hidden; border: 1px solid #2d3142; }
    th, td { padding: 0.75rem 1rem; text-align: left; border-bottom: 1px solid #2d3142; }
    th { color: #9aa0a6; font-size: 0.75rem; text-transform: uppercase; }
    tr:last-child td { border-bottom: none; }
    .timeline { list-style: none; }
    .timeline li {
      padding: 0.65rem 1rem;
      background: #1a1d27;
      border: 1px solid #2d3142;
      border-radius: 8px;
      margin-bottom: 0.5rem;
      font-size: 0.9rem;
    }
    .timeline .time { color: #8ab4f8; font-weight: 500; }
    .timeline .idle { color: #9aa0a6; font-style: italic; }
    .badge {
      display: inline-block;
      padding: 0.2rem 0.5rem;
      border-radius: 6px;
      font-size: 0.7rem;
      font-weight: 600;
      margin-left: 0.5rem;
    }
    .badge.on { background: #1e3a2f; color: #81c995; }
    .badge.off { background: #3c2a2a; color: #f28b82; }
    .refresh { color: #8ab4f8; cursor: pointer; font-size: 0.85rem; border: none; background: none; }
    .refresh:hover { text-decoration: underline; }
  </style>
</head>
<body>
  <h1>Activity Tracker</h1>
  <p class="subtitle" id="date"></p>
  <p>Tracking: <span id="tracking-status" class="badge off">—</span>
    <button class="refresh" onclick="load()">Refresh</button></p>

  <div class="cards">
    <div class="card"><div class="label">Active</div><div class="value" id="active">—</div></div>
    <div class="card"><div class="label">Idle</div><div class="value" id="idle">—</div></div>
    <div class="card"><div class="label">Sessions</div><div class="value" id="sessions">—</div></div>
    <div class="card"><div class="label">Screenshots</div><div class="value" id="screenshots">—</div></div>
  </div>

  <section>
    <h2>Time by application</h2>
    <table>
      <thead><tr><th>Application</th><th>Time</th><th>Windows</th></tr></thead>
      <tbody id="apps"></tbody>
    </table>
  </section>

  <section>
    <h2>Recent activity</h2>
    <ul class="timeline" id="timeline"></ul>
  </section>

  <script>
    async function load() {
      const [stats, timeline, status] = await Promise.all([
        fetch('/api/stats').then(r => r.json()),
        fetch('/api/timeline').then(r => r.json()),
        fetch('/api/status').then(r => r.json()),
      ]);
      document.getElementById('date').textContent = stats.date;
      document.getElementById('active').textContent = stats.active_time;
      document.getElementById('idle').textContent = stats.idle_time;
      document.getElementById('sessions').textContent = stats.session_count;
      document.getElementById('screenshots').textContent = stats.screenshot_count;

      const badge = document.getElementById('tracking-status');
      badge.textContent = status.tracking ? 'On' : 'Off';
      badge.className = 'badge ' + (status.tracking ? 'on' : 'off');

      const appsBody = document.getElementById('apps');
      appsBody.innerHTML = stats.apps.length
        ? stats.apps.map(a => `<tr><td>${esc(a.name)}</td><td>${esc(a.duration)}</td><td>${esc(a.windows.join(', ') || '—')}</td></tr>`).join('')
        : '<tr><td colspan="3">No activity yet today. Start tracking from the menu bar.</td></tr>';

      const tl = document.getElementById('timeline');
      tl.innerHTML = timeline.length
        ? timeline.map(t => `<li><span class="time">${esc(t.start)}–${esc(t.end)}</span> (${esc(t.duration)}) <strong>${esc(t.app)}</strong>${t.idle ? ' <span class="idle">idle</span>' : ''}: ${esc(t.window)}</li>`).join('')
        : '<li>No sessions yet.</li>';
    }
    function esc(s) {
      const d = document.createElement('div');
      d.textContent = s;
      return d.innerHTML;
    }
    load();
    setInterval(load, 10000);
  </script>
</body>
</html>
"""


class DashboardServer:
    def __init__(
        self,
        config: AppConfig,
        *,
        port: int = 8765,
        is_tracking: callable[[], bool] | None = None,
    ) -> None:
        self.config = config
        self.port = port
        self.storage = Storage(config.db_path)
        self._is_tracking = is_tracking or (lambda: False)
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        handler = self._make_handler()
        for attempt in range(10):
            port = self.port + attempt
            try:
                self._server = ThreadingHTTPServer(("127.0.0.1", port), handler)
                self.port = port
                break
            except OSError as exc:
                if attempt == 9:
                    raise
                logger.debug("Port %s busy (%s), trying next", port, exc)

        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        logger.info("Dashboard at http://127.0.0.1:%s", self.port)

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def open_in_browser(self) -> None:
        webbrowser.open(self.url)

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        storage = self.storage
        config = self.config
        is_tracking = self._is_tracking

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                pass

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                if parsed.path in ("/", "/dashboard"):
                    self._respond_html(200, DASHBOARD_HTML)
                elif parsed.path == "/api/stats":
                    day = _parse_date(parsed.query)
                    stats = summarize_day(storage, day).to_dict()
                    self._respond_json(200, stats)
                elif parsed.path == "/api/timeline":
                    day = _parse_date(parsed.query)
                    items = recent_timeline(storage, day)
                    self._respond_json(200, items)
                elif parsed.path == "/api/status":
                    self._respond_json(200, {"tracking": is_tracking()})
                elif parsed.path == "/api/report":
                    day = _parse_date(parsed.query) or datetime.now()
                    text = DailyReportGenerator(storage).generate(day)
                    self._respond_text(200, text, "text/markdown")
                else:
                    self._respond_json(404, {"error": "not found"})

            def _respond_html(self, code: int, body: str) -> None:
                data = body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _respond_json(self, code: int, payload: dict | list) -> None:
                data = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _respond_text(self, code: int, body: str, content_type: str) -> None:
                data = body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        return Handler


def _parse_date(query: str) -> datetime | None:
    params = parse_qs(query)
    raw = params.get("date", [None])[0]
    if not raw:
        return None
    return datetime.strptime(raw, "%Y-%m-%d")
