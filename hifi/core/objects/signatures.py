"""hifi.core.objects.signatures — author/tagger identity lines.

Reproduces: the person+timestamp format used in commit and tag objects:

    "Ammar <ammar@example.com> 1764390000 +0530"

Git parses the last two space-separated tokens as unix-timestamp and tz;
name/email are everything before that (emails may contain almost anything).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_SIG_RE = re.compile(
    r"^(?P<name>.*) <(?P<email>.*)> (?P<ts>\d+) (?P<tz>[+-]\d{4})$"
)


@dataclass(frozen=True)
class Signature:
    """A person line: name, email, unix timestamp, timezone offset."""

    name: str
    email: str
    timestamp: int
    tz_offset: str  # e.g. "+0530"

    def serialize(self) -> str:
        """Exact line as it appears inside a commit/tag object."""
        if "\n" in self.name or "\n" in self.email:
            raise ValueError("name/email must not contain newlines")
        return f"{self.name} <{self.email}> {self.timestamp} {self.tz_offset}"

    @classmethod
    def parse(cls, line: str) -> "Signature":
        """Parse a person line; strict on the trailing timestamp/tz tokens."""
        m = _SIG_RE.match(line)
        if m is None:
            raise ValueError(f"malformed signature line: {line!r}")
        return cls(
            name=m.group("name"),
            email=m.group("email"),
            timestamp=int(m.group("ts")),
            tz_offset=m.group("tz"),
        )