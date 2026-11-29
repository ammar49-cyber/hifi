"""hifi.commands.registry — command registration and dispatch table.

The pattern: each command module calls @register with its name and runner;
the CLI imports hifi.commands.all (below) to trigger registration, then
dispatches by subcommand name. No command ever imports another command.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Command:
    name: str
    run: Callable[..., int]
    description: str
    porcelain: bool  # False = plumbing, True = user-facing


REGISTRY: dict[str, Command] = {}


def register(name: str, description: str, porcelain: bool = False):
    """Class-free decorator: registers a run(args) function as a command."""
    def deco(fn: Callable[..., int]) -> Callable[..., int]:
        if name in REGISTRY:
            raise ValueError(f"command registered twice: {name}")
        REGISTRY[name] = Command(name=name, run=fn, description=description, porcelain=porcelain)
        return fn
    return deco


def all_commands() -> list[Command]:
    return sorted(REGISTRY.values(), key=lambda c: (c.porcelain, c.name))