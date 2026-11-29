"""hifi.core.time — timestamp handling for signatures and reflogs.

Reproduces: git's timestamp pair — unix seconds + timezone offset — and the
reflog timestamp extension: "<unix-ts> <tz> [<message>]".
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import re
import time

_REFLOG_RE = re.compile(r"^(?P<ts>\d+)\s+(?P<tz>[+-]\d{4})(?:\s+(?P<msg>.*))?$")


@dataclass(frozen=True)
class GitTimestamp:
    """unix seconds + tz offset string like '+0530'."""

    seconds: int
    tz_offset: str  # "[+-]HHMM"

    @classmethod
    def now(cls, tz_offset: str = "+0000") -> "GitTimestamp":
        return cls(seconds=int(time.time()), tz_offset=tz_offset)

    def serialize(self) -> str:
        """Form used inside commit/tag objects: '1764390000 +0530'."""
        return f"{self.seconds} {self.tz_offset}"

    @classmethod
    def parse(cls, text: str) -> "GitTimestamp":
        ts, _, tz = text.partition(" ")
        if not tz:
            raise ValueError(f"timestamp missing timezone: {text!r}")
        return cls(seconds=int(ts), tz_offset=tz)

    def as_datetime(self) -> datetime:
        """For display only — internal storage never uses datetime."""
        sign = -1 if self.tz_offset[0] == "-" else 1
        hh, mm = int(self.tz_offset[1:3]), int(self.tz_offset[3:5])
        delta = sign * (hh * 3600 + mm * 60)
        return datetime.fromtimestamp(self.seconds, tz=timezone.utc).replace(
            tzinfo=timezone.utc
        ) + datetime_tdelta(seconds=delta)

    def format_iso(self) -> str:
        return self.as_datetime().strftime("%Y-%m-%d %H:%M:%S %z")


def datetime_tdelta(**kwargs):
    from datetime import timedelta
    return timedelta(**kwargs)


def parse_reflog_stamp(text: str) -> tuple[GitTimestamp, str | None]:
    """Parse a reflog entry's '<ts> <tz> <msg>' trailer."""
    m = _REFLOG_RE.match(text)
    if m is None:
        raise ValueError(f"malformed reflog timestamp: {text!r}")
    return (
        GitTimestamp(seconds=int(m.group("ts")), tz_offset=m.group("tz")),
        m.group("msg"),
    )