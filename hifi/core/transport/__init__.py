"""hifi.core.transport - the network layer.

pkt-line framing, the smart HTTP endpoints, fetch negotiation, and
worktree materialization. See docs/phase-6-transport.md for the wire
formats this package speaks.
"""

from hifi.core.transport.pktline import FlushPacket, read_pkt_lines, write_pkt_line
from hifi.core.transport.fetch import fetch_refs
from hifi.core.transport.worktree import materialize_tree

__all__ = [
    "FlushPacket",
    "read_pkt_lines",
    "write_pkt_line",
    "fetch_refs",
    "materialize_tree",
]