# Activity Tracker (Phase 1 MVP)

macOS desktop tool that tracks active applications and window titles, captures multi-monitor screenshots, logs everything to SQLite, and generates daily activity reports.

## Phase 1 deliverables

- **Activity tracker** — frontmost app, window title, idle vs active sessions
- **Screenshot engine** — all displays, configurable interval (default 5 min), JPEG compression
- **SQLite logging** — `activity_sessions` and `screenshots` tables
- **Daily report** — markdown summary with app time breakdown and timeline

## Requirements

- macOS 12+
- Python 3.11+
- **Accessibility** permission (for window titles)
- **Screen Recording** permission (for screenshots)

Grant permissions in **System Settings → Privacy & Security** when prompted.

**Multiple Cursor / VS Code windows:** The tracker reads each window’s title (e.g. `sow.md — activityTracker` vs `file.ts — other-project`) and splits time by project when you switch windows. This requires **Accessibility** for **Activity Tracker** (or Terminal if running from CLI).

## Setup

```bash
cd activityTracker
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Usage

### Standalone Mac app (recommended)

Build a **self-contained** `.app` — no Terminal, venv, or project folder needed:

```bash
source .venv/bin/activate
pip install -e ".[build]"
chmod +x scripts/build_standalone_app.sh
./scripts/build_standalone_app.sh
```

Installs **`Activity Tracker.app`** on your Desktop. Drag it to **Applications** and double-click anytime.

The app icon comes from `app-icon.png` in the project root (converted to `.icns` during build). The app appears in the **Dock** while running.

- Data & config: `~/Library/Application Support/ActivityTracker/`
- Logs: `~/Library/Application Support/ActivityTracker/app.log`

Dev-only wrapper (ties to this repo’s venv): `./scripts/install_mac_app.sh dev`

### Menu bar from Terminal

```bash
activity-tracker app
```

From the menu bar (⏱):

- **Start / Stop Tracking**
- **Open Dashboard** — local web UI at http://127.0.0.1:8765
- **Today's Summary** — quick popup
- **Generate Report** — opens today's markdown report

### CLI (alternative)

Start the background tracker in Terminal (runs until Ctrl+C):

```bash
activity-tracker start
```

Check today's stats:

```bash
activity-tracker status
```

Generate today's report:

```bash
activity-tracker report
activity-tracker report --print
activity-tracker report --date 2026-06-01 -o ./my-report.md
```

## Configuration

Edit `config.yaml` in the project root:

| Setting | Default | Description |
|---------|---------|-------------|
| `tracking.poll_interval_seconds` | 2 | How often to sample foreground app |
| `tracking.idle_threshold_seconds` | 300 | Seconds without input before idle |
| `screenshots.interval_seconds` | 300 | Screenshot cadence |
| `screenshots.excluded_apps` | `[]` | Skip screenshots when these apps are focused |
| `firewall.enabled` | `false` | Block listed apps/domains while tracking |
| `firewall.blocked_apps` | `[]` | App names to hide or quit during tracking |
| `firewall.blocked_domains` | `[]` | Domains to block in browsers during tracking |
| `firewall.app_action` | `hide` | `hide` or `quit` blocked apps |
| `firewall.block_domains_in_hosts` | `false` | System-wide DNS block via `/etc/hosts` (admin prompt) |
| `firewall.fallback_app` | `Finder` | App to focus after a block |

Data is stored under `~/Library/Application Support/ActivityTracker/`.

## Project layout

```
src/activity_tracker/
├── config.py              # YAML configuration
├── db/storage.py          # SQLite persistence
├── trackers/
│   ├── window_monitor.py  # App + window title (macOS APIs)
│   ├── idle_detector.py   # HID idle detection
│   └── screenshot_engine.py
├── daemon/tracker_daemon.py
└── reports/daily_report.py
```

## Next phases (from SOW)

- **Phase 2:** Browser extension, Git integration, project/ticket detection
- **Phase 3:** AI summarization, manual review UI, compression optimizations
