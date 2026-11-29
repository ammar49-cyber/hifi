"""hifi.transport.caps - capability advertisement and negotiation.

A server's ref advertisement lists refs, each line optionally carrying a
NUL-separated capability list in the first line:

    <oid> HEAD\\0multi_ack thin-pack side-band ...\\n
    <oid> refs/heads/main\\n

hifi parses the union of advertised caps and selects the ones it can
honor. Unknown caps are ignored - a client must never assume a cap.
"""

from __future__ import annotations


class Capabilities:
    """The set of caps a server offered / the client selected."""

    # caps hifi understands and may request
    KNOWN = (
        "multi_ack", "multi_ack_detailed", "thin-pack", "side-band",
        "side-band-64k", "ofs-delta", "shallow", "no-progress",
        "include-tag", "report-status",
    )

    def __init__(self, advertised: "set[str] | None" = None):
        self.advertised = set(advertised or ())
        self._selected: set[str] = set()

    # ---------- parsing ----------

    @classmethod
    def from_first_ref_line(cls, line: str) -> tuple["Capabilities", str]:
        """Split '<oid> <ref>\\0cap1 cap2...' into (caps, clean_line)."""
        if "\\x00" in line:
            clean, _, cap_str = line.partition("\\x00")
            caps = cls(set(cap_str.split()))
        else:
            clean, caps = line, cls()
        return caps, clean

    @classmethod
    def from_want_request(cls, caps: "set[str]") -> "Capabilities":
        return cls(caps)

    # ---------- selection ----------

    def select(self, *wants: str) -> "set[str]":
        """Pick requested caps the server actually offered."""
        self._selected = {w for w in wants if w in self.advertised}
        return self._selected

    @property
    def selected(self) -> "set[str]":
        return set(self._selected)

    # ---------- wire form ----------

    def as_request_suffix(self) -> str:
        """Caps to append to the first want line, NUL-prefixed."""
        if not self._selected:
            return ""
        return "\\x00" + " ".join(sorted(self._selected))

    def supports(self, cap: str) -> bool:
        return cap in self.advertised

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Capabilities(advertised={sorted(self.advertised)})"