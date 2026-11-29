"""hifi.cli - argument parsing and dispatch.

A hand-rolled parser: no argparse subcommand magic, just explicit tables.
Each command's flags live next to its runner in one place, so adding a
command never touches this file except in one line.
"""

from __future__ import annotations

import sys
from typing import Any

from hifi.commands import all as _all  # noqa: F401 - triggers registration
from hifi.commands.context import Context
from hifi.commands.registry import REGISTRY
from hifi.utils.errors import HifiError, NotARepoError, UsageError


class Args:
    """Attribute bag the command runners read."""

    def __init__(self, **kw: Any) -> None:
        self.__dict__.update(kw)

    def __getattr__(self, name: str) -> Any:
        return None


USAGE_LINES = {
    "init":        "hifi init [directory] [-b <branch>]",
    "hash-object": "hifi hash-object [-w] [-t <type>] [--] <file>...",
    "cat-file":    "hifi cat-file (-t | -s | -p) <object>...",
    "write-tree":  "hifi write-tree",
    "commit-tree": "hifi commit-tree <tree> [-p <parent>]... [-m <msg>]",
    "update-ref":  "hifi update-ref <ref> <new-oid>",
    "add":         "hifi add <pathspec>...",
    "commit":      "hifi commit -m <message>",
    "log":         "hifi log [--all] [-n <max>] [<rev>]",
    "status":      "hifi status",
    "branch":      "hifi branch [<name> [<start>]] | -d <name>",
    "tag":         "hifi tag [<name> [<target>]] [-a -m <msg>]",
    "checkout":    "hifi checkout <branch> | -b <new> | --detach <commit>",
    "rev-parse":   "hifi rev-parse <name>... | --HEAD-ref",
    "pack":        "hifi pack",
    "clone":       "hifi clone <url> [<directory>]",
phase-6/transport
    "ls-remote":   "hifi ls-remote <url>",
    "update":      "hifi update",
    "hub":         "hifi hub <subcommand> [...]",
    "fetch":       "hifi fetch [<remote>]",
    "update":      "hifi update",
main
}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if not argv or argv[0] in ("-h", "--help", "help"):
        _print_help()
        return 0
    if argv[0] in ("--version", "version"):
        from hifi import __version__
        print(f"hifi {__version__}")
        return 0

    name, rest = argv[0], argv[1:]
    command = REGISTRY.get(name)
    if command is None:
        print(f"hifi: unknown command: {name}", file=sys.stderr)
        _print_help()
        return 1

    try:
        kwargs = _parse(name, rest)
    except UsageError as exc:
        print(f"hifi {name}: {exc}\n  {USAGE_LINES.get(name, '')}", file=sys.stderr)
        return 129

    kwargs["context"] = Context.from_cwd()
    try:
        return command.run(Args(**kwargs))
    except NotARepoError as exc:
        print(f"hifi: {exc}", file=sys.stderr)
        return 128
    except HifiError as exc:
        print(f"hifi: {exc}", file=sys.stderr)
        return exc.exit_code


def _parse(name, rest):
    out = {"context": None}

    if name == "init":
        if rest and not rest[0].startswith("-"):
            out["path"] = rest[0]
        for i, tok in enumerate(rest):
            if tok == "-b" and i + 1 < len(rest):
                out["branch"] = rest[i + 1]
        return out

    if name == "hash-object":
        out.update(write=False, type="blob", paths=[])
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "-w":
                out["write"] = True
            elif tok == "-t" and i + 1 < len(rest):
                out["type"] = rest[i + 1]; i += 1
            else:
                out["paths"].append(tok)
            i += 1
        return out

    if name == "cat-file":
        mode = None
        spec = None
        for tok in rest:
            if tok in ("-t", "-s", "-p"):
                mode = tok[1]
            elif spec is None:
                spec = tok
        if mode is None:
            raise UsageError("one of -t, -s, -p is required")
        if spec is None:
            raise UsageError("an object is required")
        out[mode] = True
        out["objects"] = [spec]
        return out

    if name == "commit-tree":
        out.update(tree=None, parents=[], message=None,
                   author_name=None, author_email=None)
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "-p" and i + 1 < len(rest):
                out["parents"].append(rest[i + 1]); i += 1
            elif tok == "-m" and i + 1 < len(rest):
                out["message"] = rest[i + 1]; i += 1
            elif out["tree"] is None:
                out["tree"] = tok
            i += 1
        if out["tree"] is None:
            raise UsageError("a tree oid is required")
        return out

    if name == "update-ref":
        if len(rest) != 2:
            raise UsageError("expected <ref> <new-oid>")
        out.update(ref=rest[0], oid=rest[1])
        return out

    if name == "add":
        out["paths"] = [t for t in rest if not t.startswith("-")] or None
        return out

    if name == "commit":
        out.update(message=None, author_name=None, author_email=None)
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "-m" and i + 1 < len(rest):
                out["message"] = rest[i + 1]; i += 1
            elif tok == "--author-name" and i + 1 < len(rest):
                out["author_name"] = rest[i + 1]; i += 1
            elif tok == "--author-email" and i + 1 < len(rest):
                out["author_email"] = rest[i + 1]; i += 1
            i += 1
        if not out["message"]:
            raise UsageError("-m <message> is required")
        return out

    if name == "log":
        out.update(all=False, max_count=None, rev=None)
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "--all":
                out["all"] = True
            elif tok in ("-n", "--max-count") and i + 1 < len(rest):
                out["max_count"] = int(rest[i + 1]); i += 1
            elif out["rev"] is None:
                out["rev"] = tok
            i += 1
        return out

    if name == "status":
        return out

    if name == "branch":
        out.update(delete=False, name=None, start=None)
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "-d":
                out["delete"] = True
            elif out["name"] is None:
                out["name"] = tok
            elif out["start"] is None:
                out["start"] = tok
            i += 1
        return out

    if name == "tag":
        out.update(name=None, target=None, annotate=False, message=None)
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "-a":
                out["annotate"] = True
            elif tok == "-m" and i + 1 < len(rest):
                out["message"] = rest[i + 1]; i += 1
            elif out["name"] is None:
                out["name"] = tok
            elif out["target"] is None:
                out["target"] = tok
            i += 1
        return out

    if name == "checkout":
        out.update(target=None, detach=False, create=None, new_branch=None)
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "-b" and i + 1 < len(rest):
                out["new_branch"] = rest[i + 1]; i += 1
            elif tok == "--detach":
                out["detach"] = True
            elif out["target"] is None:
                out["target"] = tok
            i += 1
        return out

    if name == "rev-parse":
        out.update(head_ref=False, names=[])
        for tok in rest:
            if tok == "--HEAD-ref":
                out["head_ref"] = True
            else:
                out["names"].append(tok)
        return out

    if name == "write-tree":
        return out

    if name == "pack":
        return out

    if name == "clone":
phase-6/transport
        out.update(url=None, directory=None)
        if rest and not rest[0].startswith("-"):
            out["url"] = rest[0]
        if len(rest) > 1 and not rest[1].startswith("-"):
            out["directory"] = rest[1]
        return out

    if name == "ls-remote":
        out["url"] = rest[0] if rest else None
        positional = [t for t in rest if not t.startswith("-")]
        out["url"] = positional[0] if positional else None
        out["directory"] = positional[1] if len(positional) > 1 else None
        if not out["url"]:
            raise UsageError("a repository URL is required")
        return out

    if name == "fetch":
        positional = [t for t in rest if not t.startswith("-")]
        out["remote"] = positional[0] if positional else None
main
        return out

    if name == "update":
        return out

phase-6/transport
    if name == "hub":
        out["subcommand"] = rest[0] if rest else None
        return out

main
    raise UsageError(f"no parser for {name}")


def _print_help():
    print("hifi - version control\n")
    print("usage: hifi <command> [<args>]\n")
    plumbing = [c for c in REGISTRY.values() if not c.porcelain]
    porcelain = [c for c in REGISTRY.values() if c.porcelain]
    for title, group in (("commands", porcelain), ("low-level commands", plumbing)):
        print(f"{title}:")
        width = max((len(c.name) for c in group), default=0)
        for c in sorted(group, key=lambda c: c.name):
            print(f"  {c.name:<{width}}  {c.description}")
        print()
    print("run 'hifi <command> -h' for command usage")


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())