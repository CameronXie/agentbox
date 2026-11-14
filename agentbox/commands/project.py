"""Project registry handlers: add, rm, rename. None of them touch project
directories — registration is bookkeeping, not file management.
"""

import argparse
import os
import shutil

from agentbox.app import App
from agentbox.commands import SubParsers, confirm, info, warn
from agentbox.errors import AgentBoxError
from agentbox.registry import Registry
from agentbox.validation import check_name, check_path


def warn_nesting(registry: Registry, target: str) -> None:
    """Warn (never reject) on duplicate or overlapping registered paths."""
    for name, other in registry.entries().items():
        if target == other:
            warn(f"path is already registered as '{name}'")
        elif other.startswith(target + os.sep) or target.startswith(other + os.sep):
            warn(f"path overlaps registered '{name}' ({other})")


def cmd_add(app: App, args: argparse.Namespace) -> None:
    """Register a path after full input validation; the project dir is untouched."""
    target = os.path.realpath(os.path.expanduser(args.path))
    if not os.path.isdir(target):
        raise AgentBoxError(f"path does not exist: {target}")
    if check_path(target):
        warn(f"path contains spaces: {target}")
    name = args.name or os.path.basename(target)
    check_name(name, "project")
    if app.registry.get(name) is not None:
        raise AgentBoxError(f"project '{name}' is already registered")
    warn_nesting(app.registry, target)
    app.registry.set(name, target)
    info(f"registered '{name}' -> {target}")


def cmd_rm(app: App, args: argparse.Namespace) -> None:
    """Unregister with ambiguity resolution; --artifacts prompts before deleting."""
    name = args.name
    is_project = app.registry.get(name) is not None
    is_instance = app.instances.exists(name)
    if is_project and is_instance and not args.project:
        raise AgentBoxError(f"'{name}' is ambiguous — use --project, or 'agentbox destroy {name}' for the instance")
    if not is_project and is_instance:
        raise AgentBoxError(f"'{name}' is not a project; use: agentbox destroy {name}")
    if not is_project:
        raise AgentBoxError(f"unknown project '{name}'")
    app.registry.delete(name)
    for entry in sorted(app.paths.instances.iterdir()):
        if entry.is_dir() and name in app.instances.read(entry.name).projects:
            warn(f"instance '{entry.name}' still references '{name}' — its next 'up' fails until it is re-added")
    if args.artifacts:
        artifacts = app.paths.artifacts / name
        if artifacts.is_dir() and confirm(f"Delete artifacts at {artifacts}? [y/N] "):
            shutil.rmtree(artifacts)
            info(f"deleted {artifacts}")
    info(f"unregistered '{name}'")


def cmd_rename(app: App, args: argparse.Namespace) -> None:
    """Rename a registry entry in place; warn about instances and artifacts left on the old name."""
    app.paths.ensure()
    target = app.registry.require(args.old)
    check_name(args.new, "project")
    if app.registry.get(args.new) is not None:
        raise AgentBoxError(f"project '{args.new}' is already registered")
    app.registry.rename(args.old, args.new)
    for entry in sorted(app.paths.instances.iterdir()):
        if entry.is_dir() and args.old in app.instances.read(entry.name).projects:
            warn(f"instance '{entry.name}' still references '{args.old}' — recreate to pick up the new name")
    if (app.paths.artifacts / args.old).is_dir():
        warn(f"artifacts remain at {app.paths.artifacts / args.old}")
    info(f"renamed '{args.old}' -> '{args.new}' ({target})")


def register(sub: SubParsers) -> None:
    """Add project-domain subcommands (grammar lives beside its handlers)."""
    p = sub.add_parser("add", help="register a project path")
    p.add_argument("path")
    p.add_argument("--name", help="project name (defaults to folder basename)")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("rm", help="unregister a project")
    p.add_argument("name")
    p.add_argument("--artifacts", action="store_true", help="also delete artifacts (prompts)")
    p.add_argument("--project", action="store_true", help="disambiguate when a project and instance share a name")
    p.set_defaults(func=cmd_rm)

    p = sub.add_parser("rename", help="rename a project alias")
    p.add_argument("old")
    p.add_argument("new")
    p.set_defaults(func=cmd_rename)
