"""hifi update - self-update to the latest released version.

Checks the hifi release feed (PyPI JSON for the hifi-vcs package),
compares against the running version, and reports. When a newer release
exists, prints the upgrade command instead of self-mutating - pip owns
installation; a VCS upgrading its own files mid-run is a footgun.

Message contract:
  - newer release: prints the pip command to upgrade
  - already current: prints exactly:  Ur HIFI is already upto-date
"""

import json
import urllib.request

from hifi.commands.registry import register

PYPI_JSON = "https://pypi.org/pypi/hifi-vcs/json"
UP_TO_DATE = "Ur HIFI is already upto-date"


def _normalize(version):
    """'0.1.0-dev' -> (0, 1, 0, 'dev'); dotted-numeric compare."""
    parts = version.split(".")
    nums = []
    tail = ""
    for part in parts:
        if part.isdigit():
            nums.append(int(part))
        else:
            tail = part
            break
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums) + (tail,)


def _latest_version():
    try:
        req = urllib.request.Request(PYPI_JSON, headers={"User-Agent": "hifi-update"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        return data["info"]["version"]
    except Exception:
        return None


@register("update", "check for a newer hifi release", porcelain=True)
def run(args) -> int:
    from hifi import __version__

    latest = _latest_version()
    if latest is None:
        print("hifi update: could not reach the release feed - try again later")
        return 1

    if _normalize(latest) > _normalize(__version__):
        print(f"hifi {__version__} -> {latest} is available")
        print("upgrade with:")
        print("  python3 -m pip install --upgrade hifi-vcs")
        return 0

    print(UP_TO_DATE)
    return 0