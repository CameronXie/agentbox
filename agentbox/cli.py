"""Parser plumbing and dispatch only — grammar lives in the domain modules
(commands/*.register), handlers beside it, wiring in app.py.

main() is the single place that turns a failure into a process result: an
AgentBoxError or OSError prints as the 'agentbox: <message>' stderr line
and exit code 1, and an interrupt exits 130 without output.
"""

import argparse
import sys

from agentbox import __version__
from agentbox.app import build_app
from agentbox.commands import host, image, instance, project
from agentbox.docker import Docker
from agentbox.errors import AgentBoxError

DOMAINS = (project, instance, image, host)


def build_parser() -> argparse.ArgumentParser:
    """Build the root parser; grammar lives in each domain module register."""
    parser = argparse.ArgumentParser(prog="agentbox", description="Isolated Docker workspaces for AI coding agents")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    for module in DOMAINS:
        module.register(sub)
    sub.add_parser("version", help="print version")
    sub.add_parser("help", help="print usage")
    return parser


def main(argv: list[str] | None = None, docker: Docker | None = None) -> int:
    """Parse and dispatch one command.

    The manual '--' split runs before argparse because REMAINDER-style
    handling is unreliable across argparse versions; everything after '--'
    reaches docker exec literally. `docker` is injectable so a test never
    reaches the real daemon; the entry points pass nothing and get the
    real client.
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    passthrough: list[str] = []
    if argv and argv[0] in ("in", "exec") and "--" in argv[1:]:
        idx = argv.index("--", 1)
        passthrough = argv[idx + 1 :]
        argv = argv[:idx]
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help(sys.stderr)
        return 1
    if args.command == "help":
        parser.print_help()
        return 0
    if args.command == "version":
        print(__version__)
        return 0
    if args.command in ("in", "exec"):
        args.cmd = passthrough
    try:
        app = build_app(docker=docker)
        app.paths.ensure()
        return args.func(app, args) or 0
    except (AgentBoxError, OSError) as error:
        # an unreadable state file or a full disk is a user-facing failure
        # just like a rejected command, not a traceback — from the first
        # state read on, not only inside a handler
        print(f"agentbox: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
