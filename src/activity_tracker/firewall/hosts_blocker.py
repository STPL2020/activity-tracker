"""Update /etc/hosts for domain blocking (invoked with admin privileges)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

MARKER_START = "# >>> ActivityTracker firewall (do not edit) >>>"
MARKER_END = "# <<< ActivityTracker firewall <<<"
HOSTS_PATH = Path("/etc/hosts")


def apply_section(section: str) -> None:
    text = HOSTS_PATH.read_text()
    pattern = re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END) + r"\n?"
    text = re.sub(pattern, "", text, flags=re.S)
    HOSTS_PATH.write_text(text.rstrip() + "\n\n" + section.strip() + "\n")


def remove_section() -> None:
    text = HOSTS_PATH.read_text()
    pattern = re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END) + r"\n?"
    text = re.sub(pattern, "", text, flags=re.S)
    HOSTS_PATH.write_text(text.rstrip() + "\n")


def deploy_script_source() -> str:
    """Return script text for copying into Application Support (frozen .app builds)."""
    path = Path(__file__)
    if path.is_file():
        return path.read_text()
    return (
        '"""Update /etc/hosts for domain blocking (invoked with admin privileges)."""\n'
        "from __future__ import annotations\n\n"
        "import re\nimport sys\nfrom pathlib import Path\n\n"
        f'MARKER_START = "{MARKER_START}"\n'
        f'MARKER_END = "{MARKER_END}"\n'
        'HOSTS_PATH = Path("/etc/hosts")\n\n'
        "def apply_section(section: str) -> None:\n"
        "    text = HOSTS_PATH.read_text()\n"
        "    pattern = re.escape(MARKER_START) + r'.*?' + re.escape(MARKER_END) + r'\\n?'\n"
        "    text = re.sub(pattern, '', text, flags=re.S)\n"
        "    HOSTS_PATH.write_text(text.rstrip() + '\\n\\n' + section.strip() + '\\n')\n\n"
        "def remove_section() -> None:\n"
        "    text = HOSTS_PATH.read_text()\n"
        "    pattern = re.escape(MARKER_START) + r'.*?' + re.escape(MARKER_END) + r'\\n?'\n"
        "    text = re.sub(pattern, '', text, flags=re.S)\n"
        "    HOSTS_PATH.write_text(text.rstrip() + '\\n')\n\n"
        "def main() -> int:\n"
        "    if len(sys.argv) < 2:\n        return 1\n"
        "    command = sys.argv[1]\n"
        "    if command == 'apply':\n"
        "        if len(sys.argv) != 3:\n            return 1\n"
        "        apply_section(Path(sys.argv[2]).read_text())\n"
        "        return 0\n"
        "    if command == 'remove':\n        remove_section()\n        return 0\n"
        "    return 1\n\n"
        "if __name__ == '__main__':\n    raise SystemExit(main())\n"
    )


def main() -> int:
    if len(sys.argv) < 2:
        return 1

    command = sys.argv[1]
    if command == "apply":
        if len(sys.argv) != 3:
            return 1
        apply_section(Path(sys.argv[2]).read_text())
        return 0

    if command == "remove":
        remove_section()
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
