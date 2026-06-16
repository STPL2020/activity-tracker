from __future__ import annotations

from dataclasses import dataclass

# ActivityWatch-style category colors
CATEGORY_COLORS: dict[str, str] = {
    "Development": "#5b9bd5",
    "Browser": "#f4a261",
    "Communication": "#9b72cf",
    "Productivity": "#4ecdc4",
    "Design": "#e76f8c",
    "Terminal": "#6c757d",
    "System": "#868e96",
    "Entertainment": "#ff6b6b",
    "AFK": "#495057",
    "Other": "#adb5bd",
}

BUNDLE_CATEGORIES: dict[str, str] = {
    "com.apple.Terminal": "Terminal",
    "com.googlecode.iterm2": "Terminal",
    "dev.warp.Warp-Stable": "Terminal",
    "com.microsoft.VSCode": "Development",
    "com.todesktop.230313mzl4w4u92": "Development",  # Cursor
    "com.jetbrains.intellij": "Development",
    "com.jetbrains.pycharm": "Development",
    "com.jetbrains.WebStorm": "Development",
    "com.apple.dt.Xcode": "Development",
    "com.google.Chrome": "Browser",
    "com.brave.Browser": "Browser",
    "company.thebrowser.Browser": "Browser",  # Arc
    "org.mozilla.firefox": "Browser",
    "com.apple.Safari": "Browser",
    "com.microsoft.edgemac": "Browser",
    "com.tinyspeck.slackmacgap": "Communication",
    "com.microsoft.teams2": "Communication",
    "com.microsoft.teams": "Communication",
    "com.apple.mail": "Communication",
    "com.hnc.Discord": "Communication",
    "com.apple.MobileSMS": "Communication",
    "com.apple.finder": "System",
    "com.apple.systempreferences": "System",
    "com.apple.ActivityMonitor": "System",
    "com.figma.Desktop": "Design",
    "com.notion.id": "Productivity",
    "com.apple.Notes": "Productivity",
    "com.apple.iCal": "Productivity",
    "com.spotify.client": "Entertainment",
    "com.apple.Music": "Entertainment",
}

APP_NAME_CATEGORIES: dict[str, str] = {
    "Cursor": "Development",
    "Code": "Development",
    "Visual Studio Code": "Development",
    "Windsurf": "Development",
    "Zed": "Development",
    "Xcode": "Development",
    "PyCharm": "Development",
    "IntelliJ IDEA": "Development",
    "WebStorm": "Development",
    "Terminal": "Terminal",
    "iTerm2": "Terminal",
    "Warp": "Terminal",
    "Google Chrome": "Browser",
    "Chrome": "Browser",
    "Brave Browser": "Browser",
    "Arc": "Browser",
    "Firefox": "Browser",
    "Safari": "Browser",
    "Microsoft Edge": "Browser",
    "Slack": "Communication",
    "Microsoft Teams": "Communication",
    "Discord": "Communication",
    "Mail": "Communication",
    "Messages": "Communication",
    "Zoom": "Communication",
    "Figma": "Design",
    "Notion": "Productivity",
    "Notes": "Productivity",
    "Calendar": "Productivity",
    "Finder": "System",
    "System Settings": "System",
    "Activity Monitor": "System",
    "Spotify": "Entertainment",
    "Music": "Entertainment",
    "(Idle)": "AFK",
}


@dataclass(frozen=True)
class AppCategory:
    name: str
    color: str


def categorize_app(
    app_name: str,
    bundle_id: str = "",
    window_title: str = "",
    is_idle: bool = False,
) -> AppCategory:
    if is_idle or app_name == "(Idle)":
        return AppCategory("AFK", CATEGORY_COLORS["AFK"])

    if bundle_id and bundle_id in BUNDLE_CATEGORIES:
        name = BUNDLE_CATEGORIES[bundle_id]
        return AppCategory(name, CATEGORY_COLORS.get(name, CATEGORY_COLORS["Other"]))

    if app_name in APP_NAME_CATEGORIES:
        name = APP_NAME_CATEGORIES[app_name]
        return AppCategory(name, CATEGORY_COLORS.get(name, CATEGORY_COLORS["Other"]))

    title_lower = window_title.lower()
    if any(k in title_lower for k in ("github.com", "gitlab", "stackoverflow", "docs.", "jira")):
        return AppCategory("Browser", CATEGORY_COLORS["Browser"])

    return AppCategory("Other", CATEGORY_COLORS["Other"])
