"""Parser plumbing and dispatch only — grammar lives in the domain modules
(commands/*.register), handlers beside it, wiring in app.py.

main() is the single place that catches AgentBoxError and turns it into the
'agentbox: <message>' stderr line and exit code.
"""

import argparse
import sys

from agentbox import __version__
from agentbox.app import build_app
from agentbox.commands import host, image, instance, project
from agentbox.errors import AgentBoxError

DOMAINS = (project, instance, image, host)


def build_parser() -> argparse.ArgumentParser:
    """Build the root parser; grammar lives in each domain module register."""
    parser = argparse.ArgumentParser(prog="agentbox", description="secure, reusable sandbox for AI coding agents")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    for module in DOMAINS:
        module.register(sub)
    sub.add_parser("version", help="print version")
    sub.add_parser("help", help="print usage")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse and dispatch one command.

    The manual '--' split runs before argparse because REMAINDER-style
    handling is unreliable across argparse versions; everything after '--'
    reaches docker exec literally.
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
    app = build_app()
    app.paths.ensure()
    try:
        return args.func(app, args) or 0
    except AgentBoxError as error:
        print(f"agentbox: {error}", file=sys.stderr)
        return 1
