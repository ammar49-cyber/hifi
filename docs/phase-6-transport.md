# Phase 6 - Transport

The network layer: how repositories move between machines.

## The pkt-line stream format

Every smart-protocol conversation is framed in pkt-lines:

    0000            flush packet (empty)
    0001            delim packet (protocol v2 only)
    0002-0004       reserved
    000N data       N = total length in hex, 4 digits, including the 4
                    length bytes themselves; data is N-4 bytes

Examples:
    000bhello\n     (len 11 = 4 + 7)
    0000            flush

Readers must reject lengths < 4 and > 65520 (the max packet size).

## Smart HTTP endpoints

The server exposes two endpoints under a repository URL:

    GET  <url>/info/refs?service=hifi-upload-pack
         -> capability advertisement + full ref list (v0)

    POST <url>/hifi-upload-pack
         body: pkt-line command list, flush, then pack data
         response: ack/nak + packfile (v0) or v2 responses

The same shapes serve git's own git-upload-pack/git-receive-pack
endpoints; hifi speaks the ecosystem's wire formats for compatibility.

## Fetch negotiation (v0 style)

    client -> server:  "want <oid> <capabilities>\n" per wanted ref,
                       then "deepen <n>\n" optionally, then flush
    server -> client:  "NAK\n" or "ACK <oid>\n..." then a packfile
                       containing every reachable missing object

hifi v0.1 fetches the full reachable set of the wanted refs (no
shallow, no partial clone) - the honest simple first version.

## hifi clone

    hifi clone <url> [<dir>]

1. discover refs via info/refs
2. want every branch head (tags that point into the branch history too)
3. receive the pack, verify the trailing checksum
4. store it as objects/pack/pack-*.pack + .idx
5. write refs/remotes/origin/* for each fetched branch
6. set HEAD symref to the remote's default branch
7. materialize the worktree from the checked-out tree

## Worktree materialization

Reading the HEAD commit's tree recursively; writing every blob to the
worktree path with the tree's mode (0644/0755), creating directories
for subtrees. Executables get +x. This reuses Phase 1-5 storage only.

## Module map

- hifi/core/transport/pktline.py    pkt-line encode/decode
- hifi/core/transport/http.py       smart HTTP client
- hifi/core/transport/negotiate.py  want/have negotiation, v0
- hifi/core/transport/fetch.py      fetch -> pack -> store
- hifi/core/transport/worktree.py  tree -> worktree materialization
- hifi/commands/clone.py           hifi clone
- hifi/commands/ls_remote.py       hifi ls-remote

## Findings log

- (2026-11-29) Max packet 65520 bytes; lengths below 0004 are invalid
  control values, not data packets.
- (2026-11-29) Servers may send capabilities after the ref list in the
  same pkt-line stream; clients parse "capability^{}" lines first.
