"""hifi.commands — plumbing and porcelain command implementations.

Every command is a small module exposing a run(args) -> int function,
registered in REGISTRY. The CLI layer (hifi.cli) parses arguments and
dispatches here; commands never parse argv themselves.
"""

from hifi.commands.registry import REGISTRY, Command, register

__all__ = ["REGISTRY", "Command", "register"]