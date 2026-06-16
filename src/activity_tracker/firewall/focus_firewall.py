from __future__ import annotations

import logging
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import quote, urlparse

from activity_tracker.categories import categorize_app
from activity_tracker.config import FirewallConfig
from activity_tracker.firewall.browser_url import get_active_browser_url, script_name_for_browser
from activity_tracker.firewall.hosts_blocker import deploy_script_source
from activity_tracker.paths import app_support_dir
from activity_tracker.trackers.window_monitor import ForegroundContext

logger = logging.getLogger(__name__)

HOSTS_MARKER_START = "# >>> ActivityTracker firewall (do not edit) >>>"
HOSTS_MARKER_END = "# <<< ActivityTracker firewall <<<"

BROWSER_CATEGORIES = frozenset({"Browser"})

# Extra hostnames to block for streaming sites (page + CDN endpoints).
DOMAIN_HOST_EXPANSIONS: dict[str, list[str]] = {
    "netflix.com": [
        "netflix.com",
        "www.netflix.com",
        "nflxext.com",
        "nflximg.net",
        "nflxso.net",
        "nflxvideo.net",
    ],
    "youtube.com": [
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtu.be",
        "googlevideo.com",
    ],
}


class FocusFirewall:
    """Blocks configured apps and domains while tracking is active."""

    def __init__(self, config: FirewallConfig) -> None:
        self.config = config
        self._active = False
        self._hosts_applied = False
        self._last_notify: dict[str, float] = {}
        self._blocked_apps = {a.lower() for a in config.blocked_apps}
        self._blocked_bundles = {b.lower() for b in config.blocked_bundle_ids}
        self._blocked_domains = [self._normalize_domain(d) for d in config.blocked_domains if d.strip()]

    @property
    def is_active(self) -> bool:
        return self._active

    def reload_config(self, config: FirewallConfig) -> None:
        self.config = config
        self._blocked_apps = {a.lower() for a in config.blocked_apps}
        self._blocked_bundles = {b.lower() for b in config.blocked_bundle_ids}
        self._blocked_domains = [self._normalize_domain(d) for d in config.blocked_domains if d.strip()]

    def apply_runtime_config(self, config: FirewallConfig) -> bool:
        """
        Apply updated config immediately while tracking is running.

        Returns whether hosts-based domain blocking is active after applying.
        """
        was_active = self._active
        self.reload_config(config)
        if not was_active:
            return self._hosts_applied

        if not config.enabled:
            if self._hosts_applied:
                self._remove_hosts_block()
            self._active = False
            return False

        self._active = True
        wants_hosts = config.block_domains_in_hosts and bool(self._blocked_domains)
        if not wants_hosts and self._hosts_applied:
            self._remove_hosts_block()
            return False
        if wants_hosts:
            return self._apply_hosts_block()
        return self._hosts_applied

    def activate(self) -> None:
        if not self.config.enabled:
            return
        self._active = True
        if self.config.block_domains_in_hosts and self._blocked_domains:
            if not self._apply_hosts_block():
                logger.warning(
                    "Could not update /etc/hosts — domain blocking may be limited. "
                    "Approve the admin prompt, or disable Secure DNS in your browser."
                )
        logger.info(
            "Focus firewall active (%d apps, %d domains)",
            len(self._blocked_apps) + len(self._blocked_bundles),
            len(self._blocked_domains),
        )

    def deactivate(self) -> None:
        if self._hosts_applied:
            self._remove_hosts_block()
        self._active = False
        logger.info("Focus firewall deactivated")

    def should_block(self, context: ForegroundContext) -> bool:
        if not self._active or not self.config.enabled:
            return False
        if self._is_blocked_app(context):
            return True
        return self._is_blocked_domain(context)

    def enforce(self, context: ForegroundContext) -> bool:
        """Hide/quit blocked apps or switch away from blocked browser tabs. Returns True if blocked."""
        if not self.should_block(context):
            return False

        if self._is_blocked_app(context):
            self._block_app(context)
            self._activate_fallback()
        else:
            self._block_browser_tab(context)

        self._notify_blocked(context)
        return True

    def to_dict(self) -> dict:
        return {
            "enabled": self.config.enabled,
            "blocked_apps": list(self.config.blocked_apps),
            "blocked_bundle_ids": list(self.config.blocked_bundle_ids),
            "blocked_domains": list(self.config.blocked_domains),
            "app_action": self.config.app_action,
            "block_domains_in_hosts": self.config.block_domains_in_hosts,
            "fallback_app": self.config.fallback_app,
            "active": self._active,
            "hosts_applied": self._hosts_applied,
        }

    def _is_blocked_app(self, context: ForegroundContext) -> bool:
        if context.app_name.lower() in ("activity tracker", "unknown", "(idle)"):
            return False
        if context.app_name.lower() in self._blocked_apps:
            return True
        if context.bundle_id and context.bundle_id.lower() in self._blocked_bundles:
            return True
        return False

    def _is_blocked_domain(self, context: ForegroundContext) -> bool:
        if not self._blocked_domains:
            return False
        category = categorize_app(context.app_name, context.bundle_id, context.window_title)
        if category.name not in BROWSER_CATEGORIES:
            return False

        url = get_active_browser_url(context.app_name, context.bundle_id)
        if url:
            hostname = (urlparse(url).hostname or "").lower()
            if hostname and any(self._hostname_matches(hostname, domain) for domain in self._blocked_domains):
                return True

        if context.window_title:
            haystack = context.window_title.lower()
            if any(self._domain_matches(haystack, domain) for domain in self._blocked_domains):
                return True
        return False

    @staticmethod
    def _hostname_matches(hostname: str, domain: str) -> bool:
        host = hostname.lower().removeprefix("www.")
        blocked = domain.lower().removeprefix("www.")
        if not host or not blocked:
            return False
        if host == blocked:
            return True
        return host.endswith("." + blocked)

    @staticmethod
    def _domain_matches(haystack: str, domain: str) -> bool:
        if domain in haystack:
            return True
        bare = domain.removeprefix("www.")
        if bare in haystack:
            return True
        label = bare.split(".", 1)[0]
        if len(label) >= 4 and label in haystack:
            return True
        return False

    def _block_app(self, context: ForegroundContext) -> None:
        app_name = context.app_name
        if self.config.app_action == "quit":
            self._run_applescript(f'tell application "{self._escape_applescript(app_name)}" to quit')
        else:
            process = self._escape_applescript(app_name)
            self._run_applescript(
                f'tell application "System Events"\n'
                f'  if exists process "{process}" then\n'
                f'    set visible of process "{process}" to false\n'
                f"  end if\n"
                f"end tell"
            )
        logger.info("Blocked app: %s", app_name)

    def _block_browser_tab(self, context: ForegroundContext) -> None:
        app_name = context.app_name
        script_app = script_name_for_browser(app_name, context.bundle_id) or app_name
        blocked_url = self._blocked_page_data_url()
        if script_app == "Safari":
            script = (
                'tell application "Safari"\n'
                "  if not (exists front window) then return\n"
                f'  set URL of current tab of front window to "{blocked_url}"\n'
                "end tell"
            )
        elif script_app == "Firefox":
            script = (
                'tell application "Firefox"\n'
                "  if not (exists front window) then return\n"
                f'  set URL of active tab of front window to "{blocked_url}"\n'
                "end tell"
            )
        elif script_app in {"Google Chrome", "Brave Browser", "Arc", "Microsoft Edge", "Chromium"}:
            escaped = self._escape_applescript(script_app)
            script = (
                f'tell application "{escaped}"\n'
                "  if not (exists front window) then return\n"
                f'  set URL of active tab of front window to "{blocked_url}"\n'
                "end tell"
            )
        else:
            script = f'tell application "{self._escape_applescript(app_name)}" to activate'
        self._run_applescript(script)
        logger.info("Rendered blocked page in %s: %s", app_name, context.window_title)

    @staticmethod
    def _blocked_page_data_url() -> str:
        html = """
<!doctype html>
<html>
<head><meta charset="utf-8"><title>Blocked During Work</title></head>
<body style="margin:0;display:grid;place-items:center;height:100vh;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#0f1117;color:#e8eaed;">
  <div style="max-width:640px;padding:24px;text-align:center;border:1px solid #2d3142;border-radius:12px;background:#1a1d27;">
    <h1 style="margin:0 0 10px;font-size:28px;">Blocked During Work</h1>
    <p style="margin:0;color:#9aa0a6;line-height:1.5;">
      This site is blocked while Activity Tracker is running.
      Stop tracking or update firewall rules to access it.
    </p>
  </div>
</body>
</html>
""".strip()
        return "data:text/html;charset=utf-8," + quote(html)

    def _activate_fallback(self) -> None:
        fallback = self.config.fallback_app.strip()
        if not fallback:
            return
        subprocess.run(["open", "-a", fallback], check=False)

    def _notify_blocked(self, context: ForegroundContext) -> None:
        key = context.app_name
        now = time.time()
        if now - self._last_notify.get(key, 0) < 30:
            return
        self._last_notify[key] = now
        try:
            import rumps

            label = context.window_title or context.app_name
            rumps.notification(
                "Focus Firewall",
                "Blocked during tracking",
                label[:120],
            )
        except Exception:
            logger.debug("Could not show block notification", exc_info=True)

    def _apply_hosts_block(self) -> bool:
        section = self._build_hosts_section()
        with tempfile.NamedTemporaryFile("w", suffix=".atfw", delete=False) as handle:
            handle.write(section)
            section_path = handle.name

        cmd = self._hosts_blocker_command("apply", section_path)
        script = f'do shell script "{cmd}" with administrator privileges'
        if self._run_applescript(script):
            self._hosts_applied = True
            return True
        return False

    def _remove_hosts_block(self) -> None:
        cmd = self._hosts_blocker_command("remove")
        script = f'do shell script "{cmd}" with administrator privileges'
        if self._run_applescript(script):
            self._hosts_applied = False

    def _hosts_blocker_command(self, action: str, section_path: str = "") -> str:
        blocker = self._hosts_helper_path()
        python = "/usr/bin/python3"
        quoted_blocker = str(blocker).replace('"', '\\"')
        if action == "apply":
            quoted_section = section_path.replace('"', '\\"')
            return f'{python} "{quoted_blocker}" apply "{quoted_section}"'
        return f'{python} "{quoted_blocker}" remove'

    def _hosts_helper_path(self) -> Path:
        dest = app_support_dir() / "hosts_blocker.py"
        if not dest.exists():
            app_support_dir().mkdir(parents=True, exist_ok=True)
            dest.write_text(deploy_script_source())
        return dest

    def _build_hosts_section(self) -> str:
        lines = [HOSTS_MARKER_START]
        seen: set[str] = set()
        for domain in self._blocked_domains:
            for host in self._hosts_entries_for_domain(domain):
                if host not in seen:
                    seen.add(host)
                    lines.append(f"127.0.0.1 {host}")
                    lines.append(f"::1 {host}")
        lines.append(HOSTS_MARKER_END)
        return "\n".join(lines)

    @staticmethod
    def _normalize_domain(value: str) -> str:
        raw = value.strip().lower()
        if not raw:
            return ""
        if "://" in raw:
            raw = urlparse(raw).netloc or raw
        raw = raw.split("/")[0].split(":")[0]
        return raw.removeprefix("www.")

    @staticmethod
    def _hosts_entries_for_domain(domain: str) -> list[str]:
        bare = domain.removeprefix("www.")
        expanded = DOMAIN_HOST_EXPANSIONS.get(bare)
        if expanded:
            return expanded
        hosts = [bare]
        if not domain.startswith("www."):
            hosts.append(f"www.{bare}")
        return hosts

    @staticmethod
    def _escape_applescript(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"')

    @staticmethod
    def _run_applescript(script: str) -> bool:
        try:
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode != 0:
                logger.warning("AppleScript failed: %s", result.stderr.strip())
                return False
            return True
        except (subprocess.SubprocessError, OSError) as exc:
            logger.warning("AppleScript error: %s", exc)
            return False
