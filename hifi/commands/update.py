"""hifi update - self-update to the latest release.

Checks the GitHub releases API for the newest hifi tag. If a newer
version exists, runs the install pipeline for it (pip with a fallback
message on platforms where self-update cannot work). If not, prints
the up-to-date notice.
"""

import json
import subprocess
import sys
import urllib.request

from hifi.commands.registry import register
from hifi.core.version import current_version, parse_version

RELEASES_URL = "https://api.github.com/repos/ammar49-cyber/hifi/releases/latest"

UP_TO_DATE_MESSAGE = "Ur HIFI is already upto-date"


@register("update", "update hifi to the latest release", porcelain=True)
def run(args) -> int:
    local = current_version()

    print(f"hifi {local} - checking for updates...")
    latest, error = _latest_release()
    if error is not None:
        print(f"hifi update: cannot check for updates: {error}")
        return 1

    print(f"latest release: {latest}")

    if parse_version(latest) <= parse_version(local):
        print(UP_TO_DATE_MESSAGE)
        return 0

    print(f"updating {local} -> {latest}...")
    return _self_install(latest)


def _latest_release():
    """Returns (version_tag, None) or (None, error_message)."""
    request = urllib.request.Request(
        RELEASES_URL, headers={"User-Agent": "hifi-updater"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode())
    except Exception as exc:  # network, DNS, rate limits, JSON - all retry-later
        return None, str(exc)

    tag = data.get("tag_name")
    if not tag:
        return None, "no tag_name in release response"
    return tag.lstrip("v"), None


def _self_install(version) -> int:
    """Install a specific version via pip; non-pip installs get guidance."""
    cmd = [sys.executable, "-m", "pip", "install", "--upgrade",
           f"hifi=={version}"]
    print(f"running: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, check=False)
    except OSError as exc:
        print(f"hifi update: pip launch failed: {exc}")
        return 1

    if result.returncode != 0:
        print("hifi update: pip upgrade failed (see output above)")
        print("if hifi was installed without pip, re-run your original installer")
        return 1

    print(f"updated to hifi {version}")
    return 0