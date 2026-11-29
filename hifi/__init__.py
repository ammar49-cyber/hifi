"""hifi — an alternative of git.

A from-scratch, clean-room reimplementation of Git's core internals,
built as part of the hifi reverse-engineering project.

Module map:
    hifi.core      primitives: hashing, compression, objects, repo layout
    hifi.commands  plumbing + porcelain command implementations
    hifi.cli       argument parsing and command dispatch
    hifi.utils     filesystem, time, encoding, error helpers
    hifi.config    configuration parsing and repo discovery

Every module documents *which Git behavior* it reproduces, and is verified
against real git via the interop tests in tests/.
"""

__version__ = "0.1.0-dev"
__all__ = ["__version__"]