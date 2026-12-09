"""Project registry handlers: add, rm, rename. None of them touch project
directories — registration is bookkeeping, not file management.
"""

import argparse
import os
import shutil

from agentbox.app import App
from agentbox.commands import SubParsers, confirm, info, warn
from agentbox.commands.instance import instance_names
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
    try:
        check_name(name, "project")
    except AgentBoxError as error:
        # the folder name is only a default: say how to pick a valid one
        raise AgentBoxError(f"{error} — pick one with: --name <name>") from None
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
    for instance in instance_names(app):
        if name in app.instances.read(instance).projects:
            warn(f"instance '{instance}' still references '{name}' — its next 'up' fails until it is re-added")
    artifacts = app.paths.artifacts / name
    if args.artifacts and artifacts.is_dir() and confirm(f"Delete artifacts at {artifacts}? [y/N] "):
        shutil.rmtree(artifacts)
        info(f"deleted {artifacts}")
    info(f"unregistered '{name}'")
    if artifacts.is_dir():
        # clean sweeps artifacts only while a project is registered, so with
        # the last one gone the hint must not send the user to a refusal
        hint = "remove with: agentbox clean" if app.registry.entries() else "delete it by hand"
        info(f"artifacts kept at {artifacts} — {hint}")


def move_artifacts(app: App, old: str, new: str) -> bool:
    """Carry a renamed project's artifacts to the new name; whether they moved.

    Runs before anything else changes, so a move that fails refuses the
    rename with the reason and nothing has changed. Left in place with a
    warning when the new name's folder already exists: merging two folders
    is a person's call, and `clean` will offer to delete the one left behind.
    """
    source, target = app.paths.artifacts / old, app.paths.artifacts / new
    if not source.is_dir():
        return False
    if target.exists():
        warn(
            f"artifacts remain at {source} — {target} already exists; "
            "merge them by hand, or agentbox clean will offer to delete the old folder"
        )
        return False
    try:
        shutil.move(str(source), str(target))
    except OSError as error:
        raise AgentBoxError(
            f"could not move artifacts from {source} to {target} — nothing renamed ({error.strerror})"
        ) from error
    info(f"artifacts moved to {target}")
    return True


def cmd_rename(app: App, args: argparse.Namespace) -> None:
    """Rename a registry entry in place and carry its artifacts; warn about instances on the old name."""
    target = app.registry.require(args.old)
    check_name(args.new, "project")
    if app.registry.get(args.new) is not None:
        raise AgentBoxError(f"project '{args.new}' is already registered")
    for instance in instance_names(app):
        if args.old in app.instances.read(instance).projects:
            warn(f"instance '{instance}' still references '{args.old}' — recreate to pick up the new name")
    moved = move_artifacts(app, args.old, args.new)
    try:
        app.registry.rename(args.old, args.new)
    except OSError:
        # the registry is the record: with it unchanged, the artifacts go
        # back to where it says they are
        if moved:
            shutil.move(str(app.paths.artifacts / args.new), str(app.paths.artifacts / args.old))
        raise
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
