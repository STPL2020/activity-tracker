from __future__ import annotations

import json
import logging
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from activity_tracker.config import AppConfig, FirewallConfig, save_firewall_config
from activity_tracker.db.storage import Storage
from activity_tracker.reports.daily_report import DailyReportGenerator
from activity_tracker.reports.period_report import MonthlyReportGenerator, WeeklyReportGenerator
from activity_tracker.stats import detailed_day_activity, recent_timeline, summarize_day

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
      max-width: 1100px;
      margin: 0 auto;
    }
    h1 { font-size: 1.5rem; font-weight: 600; margin-bottom: 0.25rem; }
    .subtitle { color: #9aa0a6; font-size: 0.9rem; margin-bottom: 1.5rem; }
    .tabs {
      display: flex;
      gap: 0.5rem;
      margin-bottom: 1.5rem;
      border-bottom: 1px solid #2d3142;
      padding-bottom: 0.5rem;
    }
    .tab {
      padding: 0.5rem 1rem;
      border: none;
      background: transparent;
      color: #9aa0a6;
      font-size: 0.9rem;
      cursor: pointer;
      border-radius: 8px 8px 0 0;
    }
    .tab.active { color: #8ab4f8; background: #1a1d27; font-weight: 600; }
    .tab:hover:not(.active) { color: #e8eaed; }
    .panel { display: none; }
    .panel.active { display: block; }
    .toolbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.75rem;
      margin-bottom: 1.5rem;
    }
    .toolbar label { color: #9aa0a6; font-size: 0.85rem; }
    .toolbar input, .toolbar select {
      background: #1a1d27;
      border: 1px solid #2d3142;
      color: #e8eaed;
      padding: 0.4rem 0.6rem;
      border-radius: 8px;
      font-size: 0.9rem;
    }
    .btn {
      background: #2d4a7a;
      color: #e8eaed;
      border: none;
      padding: 0.45rem 0.9rem;
      border-radius: 8px;
      font-size: 0.85rem;
      cursor: pointer;
    }
    .btn:hover { background: #3d5a8a; }
    .btn.secondary { background: #2d3142; }
    .btn.secondary:hover { background: #3d4152; }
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
    tr.clickable { cursor: pointer; }
    tr.clickable:hover td { background: #222633; }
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
    .badge.type-daily { background: #1e2a3a; color: #8ab4f8; }
    .badge.type-weekly { background: #2a1e3a; color: #c58af8; }
    .badge.type-monthly { background: #1e3a2a; color: #81c995; }
    .refresh { color: #8ab4f8; cursor: pointer; font-size: 0.85rem; border: none; background: none; }
    .refresh:hover { text-decoration: underline; }
    .report-layout { display: grid; grid-template-columns: 280px 1fr; gap: 1rem; }
    @media (max-width: 700px) { .report-layout { grid-template-columns: 1fr; } }
    .report-list {
      background: #1a1d27;
      border: 1px solid #2d3142;
      border-radius: 12px;
      max-height: 480px;
      overflow-y: auto;
    }
    .report-list .item {
      padding: 0.75rem 1rem;
      border-bottom: 1px solid #2d3142;
      cursor: pointer;
      font-size: 0.85rem;
    }
    .report-list .item:hover, .report-list .item.selected { background: #222633; }
    .report-list .item:last-child { border-bottom: none; }
    .report-list .item .name { font-weight: 500; margin-bottom: 0.2rem; }
    .report-list .item .meta { color: #9aa0a6; font-size: 0.75rem; }
    .report-preview {
      background: #1a1d27;
      border: 1px solid #2d3142;
      border-radius: 12px;
      padding: 1.25rem;
      min-height: 320px;
      max-height: 480px;
      overflow-y: auto;
      white-space: pre-wrap;
      font-size: 0.85rem;
      line-height: 1.5;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .report-preview h1, .report-preview h2 { font-family: inherit; white-space: normal; margin: 1rem 0 0.5rem; }
    .report-preview h1 { font-size: 1.1rem; color: #e8eaed; }
    .report-preview h2 { font-size: 0.95rem; color: #bdc1c6; }
    .status-msg { color: #81c995; font-size: 0.85rem; margin-top: 0.5rem; min-height: 1.2rem; }
    .status-msg.error { color: #f28b82; }
    .empty { color: #9aa0a6; padding: 1rem; font-size: 0.9rem; }
    .aw-section { margin-bottom: 2rem; }
    .aw-timeline-wrap {
      background: #1a1d27;
      border: 1px solid #2d3142;
      border-radius: 12px;
      padding: 1rem 1rem 0.5rem;
      overflow-x: auto;
    }
    .aw-timeline-axis {
      display: flex;
      justify-content: space-between;
      color: #6b7280;
      font-size: 0.7rem;
      margin-bottom: 0.35rem;
      padding: 0 2px;
    }
    .aw-timeline-track {
      position: relative;
      height: 36px;
      background: #12141c;
      border-radius: 6px;
      min-width: 720px;
    }
    .aw-block {
      position: absolute;
      top: 4px;
      height: 28px;
      border-radius: 4px;
      min-width: 2px;
      cursor: default;
      opacity: 0.92;
    }
    .aw-block:hover { opacity: 1; z-index: 2; outline: 1px solid #fff3; }
    .aw-tooltip {
      position: fixed;
      display: none;
      background: #2d3142;
      border: 1px solid #4a4f63;
      border-radius: 8px;
      padding: 0.5rem 0.75rem;
      font-size: 0.8rem;
      max-width: 320px;
      z-index: 100;
      pointer-events: none;
      line-height: 1.4;
    }
    .category-grid { display: grid; gap: 0.65rem; }
    .category-row {
      display: grid;
      grid-template-columns: 120px 1fr 70px 48px;
      align-items: center;
      gap: 0.75rem;
      font-size: 0.85rem;
    }
    .category-bar-bg {
      height: 10px;
      background: #12141c;
      border-radius: 5px;
      overflow: hidden;
    }
    .category-bar-fill { height: 100%; border-radius: 5px; }
    .hourly-chart {
      display: flex;
      align-items: flex-end;
      gap: 3px;
      height: 100px;
      padding: 0.5rem 0;
    }
    .hourly-bar-wrap {
      flex: 1;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 4px;
      min-width: 0;
    }
    .hourly-bar {
      width: 100%;
      max-width: 28px;
      border-radius: 3px 3px 0 0;
      background: #5b9bd5;
      min-height: 2px;
    }
    .hourly-bar.idle { background: #495057; opacity: 0.5; }
    .hourly-label { font-size: 0.65rem; color: #6b7280; }
    .dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
    .event-filter {
      background: #1a1d27;
      border: 1px solid #2d3142;
      color: #e8eaed;
      padding: 0.4rem 0.6rem;
      border-radius: 8px;
      font-size: 0.85rem;
      width: 100%;
      max-width: 280px;
      margin-bottom: 0.75rem;
    }
    .event-log { max-height: 420px; overflow-y: auto; }
    .sub-tabs {
      display: flex;
      gap: 0.35rem;
      margin-bottom: 1rem;
    }
    .sub-tab {
      padding: 0.35rem 0.75rem;
      border: 1px solid #2d3142;
      background: transparent;
      color: #9aa0a6;
      border-radius: 6px;
      font-size: 0.8rem;
      cursor: pointer;
    }
    .sub-tab.active { background: #2d3142; color: #e8eaed; }
    .detail-panel { display: none; }
    .detail-panel.active { display: block; }
    .two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }
    @media (max-width: 800px) { .two-col { grid-template-columns: 1fr; } .category-row { grid-template-columns: 90px 1fr 60px 40px; } }
    .firewall-form { background: #1a1d27; border: 1px solid #2d3142; border-radius: 12px; padding: 1.25rem; }
    .firewall-form label { display: block; color: #9aa0a6; font-size: 0.8rem; margin-bottom: 0.35rem; }
    .firewall-form .row { margin-bottom: 1rem; }
    .firewall-form input[type="text"], .firewall-form select {
      width: 100%;
      background: #12141c;
      border: 1px solid #2d3142;
      color: #e8eaed;
      padding: 0.45rem 0.6rem;
      border-radius: 8px;
      font-size: 0.9rem;
    }
    .firewall-form .inline { display: flex; align-items: center; gap: 0.5rem; }
    .firewall-form .inline input[type="checkbox"] { width: auto; }
    .tag-list { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.5rem; min-height: 2rem; }
    .tag {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      background: #2d3142;
      border-radius: 999px;
      padding: 0.25rem 0.6rem;
      font-size: 0.8rem;
    }
    .tag button {
      border: none;
      background: transparent;
      color: #f28b82;
      cursor: pointer;
      font-size: 0.9rem;
      line-height: 1;
      padding: 0;
    }
    .add-row { display: flex; gap: 0.5rem; margin-top: 0.35rem; }
    .add-row input { flex: 1; }
    .hint { color: #6b7280; font-size: 0.8rem; margin-top: 0.35rem; line-height: 1.4; }
  </style>
</head>
<body>
  <h1>Activity Tracker</h1>
  <p class="subtitle">Dashboard &amp; reports</p>

  <nav class="tabs">
    <button class="tab active" data-tab="dashboard">Dashboard</button>
    <button class="tab" data-tab="reports">Reports</button>
    <button class="tab" data-tab="firewall">Firewall</button>
  </nav>

  <div id="panel-dashboard" class="panel active">
    <div class="toolbar">
      <label for="dash-date">Date</label>
      <input type="date" id="dash-date">
      <button class="btn secondary" onclick="loadDashboard()">Load</button>
      <span>Tracking: <span id="tracking-status" class="badge off">—</span></span>
      <button class="refresh" onclick="loadDashboard()">Refresh</button>
    </div>

    <div class="cards">
      <div class="card"><div class="label">Active</div><div class="value" id="active">—</div></div>
      <div class="card"><div class="label">Idle / AFK</div><div class="value" id="idle">—</div></div>
      <div class="card"><div class="label">Sessions</div><div class="value" id="sessions">—</div></div>
      <div class="card"><div class="label">Screenshots</div><div class="value" id="screenshots">—</div></div>
    </div>

    <section class="aw-section">
      <h2>Day timeline</h2>
      <div class="aw-timeline-wrap">
        <div class="aw-timeline-axis" id="timeline-axis"></div>
        <div class="aw-timeline-track" id="aw-timeline"></div>
      </div>
    </section>

    <div class="two-col">
      <section class="aw-section">
        <h2>Categories</h2>
        <div class="category-grid" id="categories"></div>
      </section>
      <section class="aw-section">
        <h2>Hourly activity</h2>
        <div class="hourly-chart" id="hourly-chart"></div>
      </section>
    </div>

    <div class="sub-tabs">
      <button class="sub-tab active" data-detail="apps">Applications</button>
      <button class="sub-tab" data-detail="titles">Window titles</button>
      <button class="sub-tab" data-detail="projects">Projects</button>
      <button class="sub-tab" data-detail="events">Event log</button>
    </div>

    <div id="detail-apps" class="detail-panel active">
      <section>
        <table>
          <thead><tr><th></th><th>Application</th><th>Category</th><th>Time</th><th>Sessions</th></tr></thead>
          <tbody id="apps-detailed"></tbody>
        </table>
      </section>
    </div>

    <div id="detail-titles" class="detail-panel">
      <section>
        <table>
          <thead><tr><th>Application</th><th>Window title</th><th>Time</th></tr></thead>
          <tbody id="top-titles"></tbody>
        </table>
      </section>
    </div>

    <div id="detail-projects" class="detail-panel">
      <section>
        <table>
          <thead><tr><th>Project / workspace</th><th>Time</th></tr></thead>
          <tbody id="top-projects"></tbody>
        </table>
      </section>
    </div>

    <div id="detail-events" class="detail-panel">
      <input type="text" class="event-filter" id="event-filter" placeholder="Filter by app, title, or category…">
      <div class="event-log">
        <table>
          <thead><tr><th>Start</th><th>End</th><th>Duration</th><th>App</th><th>Title</th><th>Category</th></tr></thead>
          <tbody id="event-log"></tbody>
        </table>
      </div>
    </div>
  </div>

  <div id="aw-tooltip" class="aw-tooltip"></div>

  <div id="panel-reports" class="panel">
    <div class="toolbar">
      <label for="report-type">Report type</label>
      <select id="report-type">
        <option value="daily">Daily</option>
        <option value="weekly">Weekly (smart)</option>
        <option value="monthly">Monthly (smart)</option>
      </select>
      <label for="report-date">Date</label>
      <input type="date" id="report-date">
      <button class="btn" onclick="previewReport()">Preview</button>
      <button class="btn secondary" onclick="generateReport()">Generate &amp; Save</button>
    </div>
    <p class="status-msg" id="report-status"></p>

    <div class="report-layout">
      <div>
        <h2>Saved reports</h2>
        <div class="report-list" id="report-list"><div class="empty">Loading…</div></div>
      </div>
      <div>
        <h2>Preview</h2>
        <div class="report-preview" id="report-preview">Select a report or click Preview to generate one.</div>
      </div>
    </div>
  </div>

  <div id="panel-firewall" class="panel">
    <p class="hint" style="margin-bottom:1rem">
      Block distracting apps and websites while tracking is on. Changes apply on the next Start Tracking.
      System-wide domain blocking (hosts file) prompts for your Mac password once when tracking starts.
    </p>
    <div class="firewall-form">
      <div class="row inline">
        <input type="checkbox" id="fw-enabled">
        <label for="fw-enabled" style="margin:0">Enable focus firewall during tracking</label>
        <span style="margin-left:auto">Status: <span id="fw-active" class="badge off">—</span></span>
      </div>

      <div class="two-col">
        <div class="row">
          <label>Blocked applications</label>
          <div class="tag-list" id="fw-apps"></div>
          <div class="add-row">
            <input type="text" id="fw-app-input" placeholder="e.g. Spotify">
            <button class="btn secondary" onclick="addFirewallItem('apps')">Add</button>
          </div>
          <p class="hint">Matched by app name (case-insensitive). Hidden or quit when focused.</p>
        </div>

        <div class="row">
          <label>Blocked domains</label>
          <div class="tag-list" id="fw-domains"></div>
          <div class="add-row">
            <input type="text" id="fw-domain-input" placeholder="e.g. youtube.com">
            <button class="btn secondary" onclick="addFirewallItem('domains')">Add</button>
          </div>
          <p class="hint">Checks the browser tab URL (not just the title). Also enable hosts blocking for network-level block.</p>
        </div>
      </div>

      <div class="two-col">
        <div class="row">
          <label for="fw-action">When a blocked app is focused</label>
          <select id="fw-action">
            <option value="hide">Hide app</option>
            <option value="quit">Quit app</option>
          </select>
        </div>
        <div class="row">
          <label for="fw-fallback">Switch to app after block</label>
          <input type="text" id="fw-fallback" placeholder="Finder">
        </div>
      </div>

      <div class="row inline">
        <input type="checkbox" id="fw-hosts">
        <label for="fw-hosts" style="margin:0">Also block domains in /etc/hosts (system-wide, requires admin)</label>
      </div>

      <div style="margin-top:1rem; display:flex; gap:0.5rem; align-items:center;">
        <button class="btn" onclick="saveFirewall()">Save firewall rules</button>
        <p class="status-msg" id="fw-status"></p>
      </div>
    </div>
  </div>

  <script>
    const today = new Date().toISOString().slice(0, 10);
    document.getElementById('dash-date').value = today;
    document.getElementById('report-date').value = today;

    document.querySelectorAll('.tab').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById('panel-' + btn.dataset.tab).classList.add('active');
        if (btn.dataset.tab === 'reports') loadReportList();
        if (btn.dataset.tab === 'firewall') loadFirewall();
      });
    });

    document.querySelectorAll('.sub-tab').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.sub-tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.detail-panel').forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById('detail-' + btn.dataset.detail).classList.add('active');
      });
    });

    let activityEvents = [];
    let firewallState = {
      enabled: false,
      blocked_apps: [],
      blocked_domains: [],
      app_action: 'hide',
      block_domains_in_hosts: false,
      fallback_app: 'Finder',
      active: false,
    };
    const tooltip = document.getElementById('aw-tooltip');

    function esc(s) {
      const d = document.createElement('div');
      d.textContent = s;
      return d.innerHTML;
    }

    function dashDateQuery() {
      const d = document.getElementById('dash-date').value;
      return d ? `?date=${d}` : '';
    }

    async function loadDashboard() {
      const [stats, detail, status] = await Promise.all([
        fetch('/api/stats' + dashDateQuery()).then(r => r.json()),
        fetch('/api/activity/detail' + dashDateQuery()).then(r => r.json()),
        fetch('/api/status').then(r => r.json()),
      ]);
      document.getElementById('active').textContent = stats.active_time;
      document.getElementById('idle').textContent = stats.idle_time;
      document.getElementById('sessions').textContent = stats.session_count;
      document.getElementById('screenshots').textContent = stats.screenshot_count;

      const badge = document.getElementById('tracking-status');
      badge.textContent = status.tracking ? 'On' : 'Off';
      badge.className = 'badge ' + (status.tracking ? 'on' : 'off');

      if (status.firewall) {
        const fwBadge = document.getElementById('fw-active');
        if (fwBadge) {
          const on = status.firewall.active;
          fwBadge.textContent = on ? 'Active' : (status.firewall.enabled ? 'Ready' : 'Off');
          fwBadge.className = 'badge ' + (on ? 'on' : 'off');
        }
      }

      renderDayTimeline(detail.timeline_blocks || []);
      renderCategories(detail.categories || []);
      renderHourlyChart(detail.hourly || []);

      const appsBody = document.getElementById('apps-detailed');
      appsBody.innerHTML = (detail.apps_detailed || []).length
        ? detail.apps_detailed.map(a => `<tr>
            <td><span class="dot" style="background:${esc(a.color)}"></span></td>
            <td>${esc(a.app)}</td>
            <td>${esc(a.category)}</td>
            <td>${esc(a.duration)}</td>
            <td>${a.session_count}</td>
          </tr>`).join('')
        : '<tr><td colspan="5">No activity for this date.</td></tr>';

      const titlesBody = document.getElementById('top-titles');
      titlesBody.innerHTML = (detail.top_titles || []).length
        ? detail.top_titles.map(t => `<tr><td>${esc(t.app)}</td><td>${esc(t.title)}</td><td>${esc(t.duration)}</td></tr>`).join('')
        : '<tr><td colspan="3">No window titles recorded.</td></tr>';

      const projectsBody = document.getElementById('top-projects');
      projectsBody.innerHTML = (detail.top_projects || []).length
        ? detail.top_projects.map(p => `<tr><td>${esc(p.project)}</td><td>${esc(p.duration)}</td></tr>`).join('')
        : '<tr><td colspan="2">No projects detected (IDE workspace hints).</td></tr>';

      activityEvents = detail.events || [];
      renderEventLog(activityEvents);
    }

    function renderDayTimeline(blocks) {
      const track = document.getElementById('aw-timeline');
      const axis = document.getElementById('timeline-axis');
      axis.innerHTML = ['00:00','06:00','12:00','18:00','24:00'].map(t => `<span>${t}</span>`).join('');
      if (!blocks.length) {
        track.innerHTML = '<div class="empty" style="padding:0.5rem">No activity blocks for this day.</div>';
        return;
      }
      track.innerHTML = blocks.map((b, i) => {
        const left = (b.start_minutes / 1440) * 100;
        const width = Math.max(((b.end_minutes - b.start_minutes) / 1440) * 100, 0.15);
        const label = b.idle ? 'AFK' : (b.title ? `${b.app}: ${b.title}` : b.app);
        return `<div class="aw-block" data-idx="${i}" style="left:${left}%;width:${width}%;background:${esc(b.color)}"
          title="${esc(label)}"></div>`;
      }).join('');

      track.querySelectorAll('.aw-block').forEach(el => {
        const b = blocks[Number(el.dataset.idx)];
        el.addEventListener('mouseenter', e => {
          tooltip.innerHTML = `<strong>${esc(b.start)}–${esc(b.end)}</strong> (${esc(b.duration)})<br>
            <span style="color:${esc(b.color)}">●</span> ${esc(b.category)}<br>
            <strong>${esc(b.app)}</strong>${b.title ? '<br>' + esc(b.title) : ''}${b.project ? '<br><em>' + esc(b.project) + '</em>' : ''}`;
          tooltip.style.display = 'block';
        });
        el.addEventListener('mousemove', e => {
          tooltip.style.left = (e.clientX + 12) + 'px';
          tooltip.style.top = (e.clientY + 12) + 'px';
        });
        el.addEventListener('mouseleave', () => { tooltip.style.display = 'none'; });
      });
    }

    function renderCategories(categories) {
      const el = document.getElementById('categories');
      if (!categories.length) {
        el.innerHTML = '<div class="empty">No categories yet.</div>';
        return;
      }
      const max = Math.max(...categories.map(c => c.seconds));
      el.innerHTML = categories.map(c => {
        const pct = max ? (c.seconds / max) * 100 : 0;
        return `<div class="category-row">
          <span><span class="dot" style="background:${esc(c.color)}"></span>${esc(c.name)}</span>
          <div class="category-bar-bg"><div class="category-bar-fill" style="width:${pct}%;background:${esc(c.color)}"></div></div>
          <span>${esc(c.duration)}</span>
          <span style="color:#6b7280">${c.percent}%</span>
        </div>`;
      }).join('');
    }

    function renderHourlyChart(hourly) {
      const el = document.getElementById('hourly-chart');
      if (!hourly.length) {
        el.innerHTML = '<div class="empty">No hourly data.</div>';
        return;
      }
      const maxTotal = Math.max(...hourly.map(h => h.active_seconds + h.idle_seconds), 1);
      el.innerHTML = hourly.map(h => {
        const total = h.active_seconds + h.idle_seconds;
        const hPct = (total / maxTotal) * 100;
        const activePct = total ? (h.active_seconds / total) * 100 : 100;
        return `<div class="hourly-bar-wrap">
          <div class="hourly-bar" style="height:${hPct}%;background:linear-gradient(to top,#495057 0%,#495057 ${100-activePct}%,#5b9bd5 ${100-activePct}%,#5b9bd5 100%)"></div>
          <span class="hourly-label">${h.label.replace(':00','')}</span>
        </div>`;
      }).join('');
    }

    function renderEventLog(events) {
      const filter = (document.getElementById('event-filter').value || '').toLowerCase();
      const filtered = filter
        ? events.filter(e => [e.app, e.title, e.project, e.category].join(' ').toLowerCase().includes(filter))
        : events;
      const body = document.getElementById('event-log');
      body.innerHTML = filtered.length
        ? filtered.map(e => `<tr>
            <td>${esc(e.start)}</td><td>${esc(e.end)}</td><td>${esc(e.duration)}</td>
            <td>${esc(e.app)}</td><td>${esc(e.title || '—')}</td>
            <td><span class="dot" style="background:${esc(e.color)}"></span>${esc(e.category)}</td>
          </tr>`).join('')
        : '<tr><td colspan="6">No matching events.</td></tr>';
    }

    document.getElementById('event-filter').addEventListener('input', () => renderEventLog(activityEvents));

    function reportParams() {
      return {
        type: document.getElementById('report-type').value,
        date: document.getElementById('report-date').value || today,
      };
    }

    function setReportStatus(msg, isError) {
      const el = document.getElementById('report-status');
      el.textContent = msg;
      el.className = 'status-msg' + (isError ? ' error' : '');
    }

    function renderMarkdownPreview(text) {
      const el = document.getElementById('report-preview');
      let html = esc(text);
      html = html.replace(/^# (.+)$/gm, '<h1>$1</h1>');
      html = html.replace(/^## (.+)$/gm, '<h2>$1</h2>');
      html = html.replace(/\\*\\*(.+?)\\*\\*/g, '<strong>$1</strong>');
      html = html.replace(/^- (.+)$/gm, '• $1');
      el.innerHTML = html;
    }

    async function previewReport() {
      const { type, date } = reportParams();
      setReportStatus('Generating preview…');
      try {
        const res = await fetch(`/api/report?type=${type}&date=${date}`);
        if (!res.ok) throw new Error('Failed to generate preview');
        const text = await res.text();
        renderMarkdownPreview(text);
        setReportStatus(`Preview for ${type} report (${date})`);
      } catch (e) {
        setReportStatus(e.message, true);
      }
    }

    async function generateReport() {
      const { type, date } = reportParams();
      setReportStatus('Saving report…');
      try {
        const res = await fetch('/api/reports/generate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ type, date }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Failed to save report');
        renderMarkdownPreview(data.content);
        setReportStatus(`Saved: ${data.filename}`);
        loadReportList(data.filename);
      } catch (e) {
        setReportStatus(e.message, true);
      }
    }

    async function loadReportList(selectName) {
      const list = document.getElementById('report-list');
      try {
        const reports = await fetch('/api/reports/list').then(r => r.json());
        if (!reports.length) {
          list.innerHTML = '<div class="empty">No saved reports yet. Generate one above.</div>';
          return;
        }
        list.innerHTML = reports.map(r => `
          <div class="item${selectName === r.name ? ' selected' : ''}" data-name="${esc(r.name)}" onclick="viewReport('${esc(r.name)}')">
            <div class="name">${esc(r.name)} <span class="badge type-${esc(r.type)}">${esc(r.type)}</span></div>
            <div class="meta">${esc(r.modified)} · ${esc(r.size)}</div>
          </div>
        `).join('');
        if (selectName) viewReport(selectName);
      } catch (e) {
        list.innerHTML = '<div class="empty">Could not load reports.</div>';
      }
    }

    async function viewReport(name) {
      document.querySelectorAll('.report-list .item').forEach(el => {
        el.classList.toggle('selected', el.dataset.name === name);
      });
      try {
        const res = await fetch('/api/reports/content?name=' + encodeURIComponent(name));
        const data = await res.json();
        if (!res.ok) throw new Error(data.error);
        renderMarkdownPreview(data.content);
        setReportStatus(`Viewing: ${name}`);
      } catch (e) {
        setReportStatus(e.message, true);
      }
    }

    function renderFirewallTags() {
      const appsEl = document.getElementById('fw-apps');
      const domainsEl = document.getElementById('fw-domains');
      appsEl.innerHTML = firewallState.blocked_apps.map((item, idx) =>
        `<span class="tag">${esc(item)}<button type="button" onclick="removeFirewallItem('apps', ${idx})" title="Remove">×</button></span>`
      ).join('') || '<span class="hint">No blocked apps</span>';
      domainsEl.innerHTML = firewallState.blocked_domains.map((item, idx) =>
        `<span class="tag">${esc(item)}<button type="button" onclick="removeFirewallItem('domains', ${idx})" title="Remove">×</button></span>`
      ).join('') || '<span class="hint">No blocked domains</span>';
    }

    function readFirewallForm() {
      return {
        enabled: document.getElementById('fw-enabled').checked,
        blocked_apps: [...firewallState.blocked_apps],
        blocked_domains: [...firewallState.blocked_domains],
        app_action: document.getElementById('fw-action').value,
        block_domains_in_hosts: document.getElementById('fw-hosts').checked,
        fallback_app: document.getElementById('fw-fallback').value.trim() || 'Finder',
      };
    }

    function fillFirewallForm(data) {
      firewallState = {
        enabled: !!data.enabled,
        blocked_apps: data.blocked_apps || [],
        blocked_domains: data.blocked_domains || [],
        app_action: data.app_action || 'hide',
        block_domains_in_hosts: !!data.block_domains_in_hosts,
        fallback_app: data.fallback_app || 'Finder',
        active: !!data.active,
      };
      document.getElementById('fw-enabled').checked = firewallState.enabled;
      document.getElementById('fw-action').value = firewallState.app_action;
      document.getElementById('fw-hosts').checked = firewallState.block_domains_in_hosts;
      document.getElementById('fw-fallback').value = firewallState.fallback_app;
      const fwBadge = document.getElementById('fw-active');
      fwBadge.textContent = firewallState.active ? 'Active' : (firewallState.enabled ? 'Ready' : 'Off');
      fwBadge.className = 'badge ' + (firewallState.active ? 'on' : 'off');
      renderFirewallTags();
    }

    async function loadFirewall() {
      try {
        const data = await fetch('/api/firewall').then(r => r.json());
        fillFirewallForm(data);
      } catch (e) {
        document.getElementById('fw-status').textContent = 'Could not load firewall settings.';
        document.getElementById('fw-status').className = 'status-msg error';
      }
    }

    function addFirewallItem(kind) {
      const input = document.getElementById(kind === 'apps' ? 'fw-app-input' : 'fw-domain-input');
      const value = input.value.trim();
      if (!value) return;
      const key = kind === 'apps' ? 'blocked_apps' : 'blocked_domains';
      const normalized = kind === 'domains' ? value.toLowerCase().replace(/^https?:\\/\\//, '').split('/')[0] : value;
      if (!firewallState[key].includes(normalized)) {
        firewallState[key].push(normalized);
        renderFirewallTags();
      }
      input.value = '';
    }

    function removeFirewallItem(kind, index) {
      const key = kind === 'apps' ? 'blocked_apps' : 'blocked_domains';
      firewallState[key].splice(index, 1);
      renderFirewallTags();
    }

    function setFirewallStatus(msg, isError) {
      const el = document.getElementById('fw-status');
      el.textContent = msg;
      el.className = 'status-msg' + (isError ? ' error' : '');
    }

    async function saveFirewall() {
      setFirewallStatus('Saving…');
      try {
        const payload = readFirewallForm();
        const res = await fetch('/api/firewall', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Save failed');
        fillFirewallForm(data);
        setFirewallStatus('Saved. Rules applied immediately.');
      } catch (e) {
        setFirewallStatus(e.message, true);
      }
    }

    document.getElementById('fw-app-input').addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); addFirewallItem('apps'); }
    });
    document.getElementById('fw-domain-input').addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); addFirewallItem('domains'); }
    });

    loadDashboard();
    setInterval(loadDashboard, 10000);
  </script>
</body>
</html>
"""


def _report_type_from_filename(name: str) -> str:
    if name.startswith("report_monthly_"):
        return "monthly"
    if name.startswith("report_weekly_"):
        return "weekly"
    return "daily"


def _generate_report(storage: Storage, report_type: str, day: datetime) -> str:
    if report_type == "weekly":
        return WeeklyReportGenerator(storage).generate(day)
    if report_type == "monthly":
        return MonthlyReportGenerator(storage).generate(day)
    return DailyReportGenerator(storage).generate(day)


def _write_report(storage: Storage, output_dir: Path, report_type: str, day: datetime) -> Path:
    if report_type == "weekly":
        return WeeklyReportGenerator(storage).write_report(output_dir, day)
    if report_type == "monthly":
        return MonthlyReportGenerator(storage).write_report(output_dir, day)
    return DailyReportGenerator(storage).write_report(output_dir, day)


def _list_reports(output_dir: Path) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    reports = []
    for path in sorted(output_dir.glob("report_*.md"), key=lambda p: p.stat().st_mtime, reverse=True):
        stat = path.stat()
        reports.append(
            {
                "name": path.name,
                "type": _report_type_from_filename(path.name),
                "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
                "size": _format_size(stat.st_size),
            }
        )
    return reports


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    return f"{num_bytes // 1024} KB"


class DashboardServer:
    def __init__(
        self,
        config: AppConfig,
        *,
        port: int = 8765,
        is_tracking: callable[[], bool] | None = None,
        get_firewall: callable[[], dict] | None = None,
        on_firewall_saved: callable[[FirewallConfig], None] | None = None,
    ) -> None:
        self.config = config
        self.port = port
        self.storage = Storage(config.db_path)
        self._is_tracking = is_tracking or (lambda: False)
        self._get_firewall = get_firewall or (lambda: config.firewall.__dict__)
        self._on_firewall_saved = on_firewall_saved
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
        get_firewall = self._get_firewall
        on_firewall_saved = self._on_firewall_saved
        output_dir = config.reports.output_dir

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
                elif parsed.path == "/api/activity/detail":
                    day = _parse_date(parsed.query)
                    self._respond_json(200, detailed_day_activity(storage, day))
                elif parsed.path == "/api/status":
                    firewall_info = get_firewall()
                    self._respond_json(
                        200,
                        {
                            "tracking": is_tracking(),
                            "firewall": firewall_info,
                        },
                    )
                elif parsed.path == "/api/firewall":
                    self._respond_json(200, get_firewall())
                elif parsed.path == "/api/report":
                    day = _parse_date(parsed.query) or datetime.now()
                    report_type = _parse_report_type(parsed.query)
                    text = _generate_report(storage, report_type, day)
                    self._respond_text(200, text, "text/markdown")
                elif parsed.path == "/api/reports/list":
                    self._respond_json(200, _list_reports(output_dir))
                elif parsed.path == "/api/reports/content":
                    name = _parse_name(parsed.query)
                    if not name or not _safe_report_name(name):
                        self._respond_json(400, {"error": "invalid report name"})
                        return
                    path = output_dir / name
                    if not path.is_file():
                        self._respond_json(404, {"error": "report not found"})
                        return
                    self._respond_json(200, {"name": name, "content": path.read_text()})
                else:
                    self._respond_json(404, {"error": "not found"})

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length) if length else b"{}"
                try:
                    payload = json.loads(body.decode("utf-8"))
                except json.JSONDecodeError:
                    self._respond_json(400, {"error": "invalid JSON body"})
                    return

                if parsed.path == "/api/firewall":
                    app_action = str(payload.get("app_action", "hide")).lower()
                    if app_action not in ("hide", "quit"):
                        self._respond_json(400, {"error": "app_action must be hide or quit"})
                        return

                    firewall = FirewallConfig(
                        enabled=bool(payload.get("enabled", False)),
                        blocked_apps=[str(a).strip() for a in payload.get("blocked_apps", []) if str(a).strip()],
                        blocked_bundle_ids=list(config.firewall.blocked_bundle_ids),
                        blocked_domains=[str(d).strip() for d in payload.get("blocked_domains", []) if str(d).strip()],
                        app_action=app_action,
                        block_domains_in_hosts=bool(payload.get("block_domains_in_hosts", False)),
                        fallback_app=str(payload.get("fallback_app", "Finder")).strip() or "Finder",
                    )
                    save_firewall_config(firewall)
                    config.firewall = firewall
                    if on_firewall_saved:
                        on_firewall_saved(firewall)
                    response = get_firewall()
                    self._respond_json(200, response)
                    return

                if parsed.path != "/api/reports/generate":
                    self._respond_json(404, {"error": "not found"})
                    return

                report_type = str(payload.get("type", "daily")).lower()
                if report_type not in ("daily", "weekly", "monthly"):
                    self._respond_json(400, {"error": "type must be daily, weekly, or monthly"})
                    return

                raw_date = payload.get("date")
                try:
                    day = datetime.strptime(raw_date, "%Y-%m-%d") if raw_date else datetime.now()
                except (TypeError, ValueError):
                    self._respond_json(400, {"error": "date must be YYYY-MM-DD"})
                    return

                path = _write_report(storage, output_dir, report_type, day)
                content = path.read_text()
                self._respond_json(
                    200,
                    {
                        "filename": path.name,
                        "path": str(path),
                        "content": content,
                    },
                )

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


def _parse_report_type(query: str) -> str:
    params = parse_qs(query)
    raw = params.get("type", ["daily"])[0]
    report_type = str(raw).lower()
    if report_type in ("daily", "weekly", "monthly"):
        return report_type
    return "daily"


def _parse_name(query: str) -> str | None:
    params = parse_qs(query)
    raw = params.get("name", [None])[0]
    return unquote(raw) if raw else None


def _safe_report_name(name: str) -> bool:
    if "/" in name or "\\" in name or ".." in name:
        return False
    return name.startswith("report_") and name.endswith(".md")
