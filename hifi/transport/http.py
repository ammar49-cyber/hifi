"""hifi.transport.http - the smart HTTP transport.

Reads from smart-protocol-over-HTTP servers:

    GET  <url>/info/refs?service=git-upload-pack   -> advertisement
    POST <url>/git-upload-pack                       -> want/have + pack

hifi speaks protocol v0 (the classic want/have exchange). It sends the
standard headers so git-served endpoints and compatible servers accept
it, and stores the received pack via Phase 5's store.
"""

from __future__ import annotations

import urllib.request

from hifi.transport import pktline
from hifi.transport.caps import Capabilities

USER_AGENT = "hifi/0.1"
UPLOAD_PACK = "git-upload-pack"


class HttpTransport:
    """Smart-protocol client over HTTP(S)."""

    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self._caps = None

    # ---------- advertisement ----------

    def list_refs(self):
        """[(oid, refname)] parsed from the smart advertisement."""
        url = f"{self.base_url}/info/refs?service={UPLOAD_PACK}"
        req = urllib.request.Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": f"application/x-{UPLOAD_PACK}-advertisement",
        })
        with urllib.request.urlopen(req) as resp:
            data = resp.read()

        stream = _BytesReader(data)
        # smart responses start with '# service=git-upload-pack' + flush
        first = pktline.read_pkt(stream)
        refs = []
        caps = Capabilities()
        while True:
            kind, payload = pktline.read_pkt(stream)
            if kind != pktline.PacketType.DATA:
                break
            line = payload.decode("utf-8", errors="strict").rstrip("\n")
            if line.startswith("#"):
                continue
            if "\x00" in line:
                caps, line = Capabilities.from_first_ref_line(line)
            oid, _, name = line.partition(" ")
            if oid and name:
                refs.append((oid, name))
        self._caps = caps
        return refs

    @property
    def caps(self):
        return self._caps

    # ---------- fetch ----------

    def fetch_pack(self, wants, haves=()):
        """Send want/have lines; return (pack_bytes, idx-less)."""
        lines = []
        for i, oid in enumerate(wants):
            suffix = ""
            if i == 0 and self._caps is not None:
                selected = self._caps.select("ofs-delta", "no-progress")
                suffix = self._caps.as_request_suffix() if selected else ""
            lines.append(pktline.write_pkt(f"want {oid}{suffix}".encode()))
        for oid in haves:
            lines.append(pktline.write_pkt(f"have {oid}".encode()))
        body = b"".join(lines) + pktline.flush_pkt() + pktline.write_pkt(b"done")

        req = urllib.request.Request(
            f"{self.base_url}/{UPLOAD_PACK}",
            data=body,
            headers={
                "User-Agent": USER_AGENT,
                "Content-Type": f"application/x-{UPLOAD_PACK}-request",
                "Accept": f"application/x-{UPLOAD_PACK}-result",
            },
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            data = resp.read()

        # response is NAK (or ACK) pkts, then flush, then the raw packfile
        stream = _BytesReader(data)
        while True:
            kind, payload = pktline.read_pkt(stream)
            if kind != pktline.PacketType.DATA:
                break
            text = payload.decode(errors="replace").strip()
            if text.startswith("NAK") or text.startswith("ACK"):
                continue
        # stream now positioned at the pack start
        pack = stream.read_all()
        return pack


class _BytesReader:
    """Minimal binary-stream shim for pktline over an in-memory buffer."""

    def __init__(self, data):
        self._data = data
        self._pos = 0

    def read(self, n):
        chunk = self._data[self._pos:self._pos + n]
        self._pos += len(chunk)
        return chunk

    def read_all(self):
        chunk = self._data[self._pos:]
        self._pos = len(self._data)
        return chunk