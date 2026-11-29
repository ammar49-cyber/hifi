"""hifi.core.transport.http - the smart HTTP client.

Speaks the smart-HTTP endpoints:

    GET  <url>/info/refs?service=hifi-upload-pack
    POST <url>/hifi-upload-pack

Uses urllib from the stdlib - zero dependencies is a project rule. The
service name mirrors the upload-pack convention; hifi servers use the
same endpoint shapes, and hifi can also talk to any server that speaks
the same two-endpoint pattern (including git's own smart HTTP, whose
packs hifi can parse since Phase 5).
"""

import urllib.request
import urllib.error

from hifi.core.transport.pktline import read_pkt_lines, encode_request

USER_AGENT = "hifi/0.1.0"


class TransportError(Exception):
    """A network-level or protocol-level failure."""


def discover_refs(base_url: str) -> "list[tuple[str, str]]":
    """GET info/refs and parse the advertised ref list.

    Returns (ref_name, oid) pairs. The first line may carry capabilities
    after a NUL byte; we parse and keep the ref pairs only.
    """
    url = base_url.rstrip("/") + "/info/refs?service=hifi-upload-pack"
    data = _get(url)

    refs: list[tuple[str, str]] = []
    first = True
    capabilities: "list[str]" = []
    for pkt in read_pkt_lines(data):
        if isinstance(pkt, bytes):
            line = pkt.rstrip(b"\n")
            if first and line.startswith(b"#"):
                # service announcement header, e.g. "# service=hifi-upload-pack"
                continue
            if b"\x00" in line:
                head, caps = line.split(b"\x00", 1)
                capabilities.extend(c.decode().split())
                line = head
            parts = line.decode().split(" ")
            if len(parts) == 2 and len(parts[0]) == 40:
                refs.append((parts[1], parts[0]))
            first = False
    return refs


def fetch_pack(base_url: str, wanted_oids: "list[str]") -> bytes:
    """POST a want-list, return the raw packfile bytes from the response."""
    url = base_url.rstrip("/") + "/hifi-upload-pack"
    lines = [
        f"want {oid} {USER_AGENT}".encode() for oid in wanted_oids
    ]
    body = encode_request(lines)
    return _post(url, body)


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except urllib.error.URLError as exc:
        raise TransportError(f"GET {url} failed: {exc}") from exc


def _post(url: str, data: bytes) -> bytes:
    request = urllib.request.Request(
        url, data=data, method="POST",
        headers={"User-Agent": USER_AGENT,
                 "Content-Type": "application/x-hifi-upload-pack-request"},
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return response.read()
    except urllib.error.URLError as exc:
        raise TransportError(f"POST {url} failed: {exc}") from exc