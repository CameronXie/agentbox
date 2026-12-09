"""Presentation helpers and the parser-facing type shared by command handlers.

Messages print as 'agentbox: <...>' so acceptance scripts can assert them;
confirm() is default-deny (EOF or anything not y-prefixed aborts).
SubParsers is the one sanctioned reference to argparse's private-named
action type — the alias localizes it so register() signatures stay clean.
"""

import argparse
import sys
from typing import TypeAlias

# a string alias: the action is generic only in the type stubs, and the
# runtime class is not subscriptable
SubParsers: TypeAlias = "argparse._SubParsersAction[argparse.ArgumentParser]"


def info(message: str) -> None:
    """Print an agentbox-prefixed progress line (stdout, the presentation contract)."""
    print(f"agentbox: {message}")


def warn(message: str) -> None:
    """Warnings are facts the operator should see, never blockers. They go to
    stderr so stdout stays clean for data and for `up --print-compose`."""
    print(f"agentbox: warning: {message}", file=sys.stderr)


def confirm(prompt: str) -> bool:
    """Ask a yes/no question; only a y-prefix answers yes."""
    try:
        answer = input(prompt).strip().lower()
    except EOFError:
        return False
    return answer.startswith("y")
