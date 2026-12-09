"""Host-side handlers: config, doctor, logs, path, clean, purge.

The destructive ones (clean, purge) delete only inside computed roots and
prompt with default-deny; purge additionally refuses unsafe roots outright.
"""

import argparse
import shutil
from pathlib import Path

from agentbox.app import App
from agentbox.commands import SubParsers, confirm, info, warn
from agentbox.commands.instance import instance_names, remove_boxes, unreachable_box_warning
from agentbox.config import CONFIG_KEYS, Paths, load_config_file, write_config_file
from agentbox.doctor import run_checks
from agentbox.errors import AgentBoxError
from agentbox.validation import check_path


def effective_settings(app: App) -> dict[str, str]:
    """Effective host paths as 'key: value' would print them (pure)."""
    return {
        "repo": str(app.paths.repo),
        "config_home": str(app.paths.config_home),
        "data_home": str(app.paths.data_home),
        "state_home": str(app.paths.state_home),
        "cache_home": str(app.paths.cache_home),
    }


def config_get(app: App, args: argparse.Namespace) -> None:
    """Print effective values (all, or one key)."""
    effective = effective_settings(app)
    if args.key is None:
        for key, value in effective.items():
            print(f"{key}: {value}")
        return
    if args.key not in effective:
        raise AgentBoxError(f"unknown config key '{args.key}' (keys: {', '.join(effective)})")
    print(effective[args.key])


def config_set(app: App, args: argparse.Namespace) -> None:
    """Persist a path key (validated like add); takes effect on the next command."""
    if args.key not in CONFIG_KEYS:
        raise AgentBoxError(
            f"'{args.key}' cannot be set in config.yaml (settable: {', '.join(CONFIG_KEYS)}); "
            "config_home is env-only (AGENTBOX_CONFIG_HOME)"
        )
    if check_path(str(Path(args.value).expanduser())):
        warn(f"value contains spaces: {args.value}")
    settings = load_config_file(app.paths.config_home)
    settings[args.key] = str(Path(args.value).expanduser())
    write_config_file(app.paths.config_home, settings)
    info(f"set {args.key} = {settings[args.key]} (takes effect on the next command)")


def cmd_doctor(app: App, args: argparse.Namespace) -> int:
    """Run every environment check group and print ok/fail lines; exit 1 on any failure."""
    checks = run_checks(app)
    failures = 0
    for check in checks:
        marker = "ok  " if check.ok else "fail"
        suffix = f" — {check.detail}" if check.detail else ""
        print(f"{marker} {check.name}{suffix}")
        failures += 0 if check.ok else 1
    info("all checks passed" if failures == 0 else f"{failures} check(s) failed")
    return 1 if failures else 0


def artifacts_target(app: App, name: str | None) -> Path:
    """Artifacts root, or <root>/<name> when given."""
    return app.paths.artifacts / name if name else app.paths.artifacts


def instance_target(app: App, name: str | None) -> Path:
    """Instance state dir for a required name."""
    if not name:
        raise AgentBoxError("path instance requires a name")
    return app.paths.instances / name


def logs_target(app: App, name: str | None) -> Path:
    """Instance logs root, or <root>/<instance> when given."""
    return app.paths.logs / name if name else app.paths.logs


def project_target(app: App, name: str | None) -> Path:
    """Registered host path for a required name (raises when unknown)."""
    if not name:
        raise AgentBoxError("path project requires a name")
    return Path(app.registry.require(name))


PATH_TARGETS = {
    "artifacts": artifacts_target,
    "instance": instance_target,
    "logs": logs_target,
    "project": project_target,
}


def path_target(app: App, what: str, name: str | None) -> Path:
    """Resolve a host path (pure; raises on unknown project or missing name).

    The PATH_TARGETS table is the single source: register() derives the
    argparse choices from its keys, so a new kind is one function plus one
    table entry — no branch edit, no grammar drift.
    """
    return PATH_TARGETS[what](app, name)


def cmd_path(app: App, args: argparse.Namespace) -> None:
    """Print one resolved host path (unprefixed, for scripts)."""
    print(path_target(app, args.what, args.name))


def sweep_orphans(app: App, force: bool) -> None:
    """Remove instance dirs without a projects meta (prompted unless force).

    A box that survives its removal keeps its dir, so nothing is left
    running against a directory that no longer exists; the next clean offers
    it again.
    """
    orphans = [
        entry.name
        for entry in sorted(app.paths.instances.iterdir())
        if entry.is_dir() and not (entry / "projects").is_file()
    ]
    for name in orphans:
        if not force and not confirm(f"Remove orphaned instance dir '{name}'? [y/N] "):
            continue
        left = remove_boxes(app, [name])
        if left is None:
            warn(unreachable_box_warning(name))
        elif left:
            warn(
                f"could not remove agentbox-{name} — orphaned instance dir '{name}' kept; "
                "remove the container by hand and run clean again"
            )
            continue
        app.instances.destroy(name)
        info(f"removed orphaned instance '{name}'")
    if not orphans:
        info("no orphaned instances")


def orphan_artifacts(app: App) -> list[str]:
    """Artifact folders whose project is no longer registered, sorted."""
    registered = app.registry.entries()
    root = app.paths.artifacts
    if not root.is_dir():
        return []
    # a symlink is not a folder agentbox created, and rmtree refuses it
    return [
        entry.name
        for entry in sorted(root.iterdir())
        if entry.is_dir() and not entry.is_symlink() and entry.name not in registered
    ]


def sweep_orphan_artifacts(app: App, force: bool) -> None:
    """Remove artifact folders of unregistered projects (prompted unless force).

    Skipped while the registry is empty: with no registrations every folder
    looks orphaned, and artifacts are the one thing agentbox cannot rebuild.
    """
    orphans = orphan_artifacts(app)
    if orphans and not app.registry.entries():
        warn(f"{len(orphans)} artifact folder(s) found but the registry is empty — not removing them by guesswork")
        return
    for name in orphans:
        if not force and not confirm(f"Remove artifacts of unregistered project '{name}'? [y/N] "):
            continue
        shutil.rmtree(app.paths.artifacts / name)
        info(f"removed orphaned artifacts '{name}'")
    if not orphans:
        info("no orphaned artifacts")


def sweep_empty_log_dirs(app: App) -> None:
    """Remove empty per-instance log directories."""
    for log_dir in sorted(app.paths.logs.iterdir()):
        if log_dir.is_dir() and not any(log_dir.iterdir()):
            log_dir.rmdir()
            info(f"removed empty log dir {log_dir}")


def sweep_cache(app: App) -> None:
    """Delete everything under the cache root."""
    if not app.paths.cache_home.is_dir():
        return
    removed = 0
    for entry in app.paths.cache_home.iterdir():
        if entry.is_dir():
            shutil.rmtree(entry)
        else:
            entry.unlink()
        removed += 1
    if removed:
        info(f"cleared {removed} cache entr{'y' if removed == 1 else 'ies'} from {app.paths.cache_home}")


def cmd_clean(app: App, args: argparse.Namespace) -> None:
    """Sweep orphans, orphaned artifacts, empty log dirs, and caches."""
    sweep_orphans(app, args.force)
    sweep_orphan_artifacts(app, args.force)
    sweep_empty_log_dirs(app)
    sweep_cache(app)


def purge_roots(paths: Paths) -> dict[str, Path]:
    """The four state roots purge may delete."""
    return {
        "config_home": paths.config_home,
        "data_home": paths.data_home,
        "state_home": paths.state_home,
        "cache_home": paths.cache_home,
    }


def safe_purge_root(path: Path) -> bool:
    """Refuse '/', home, ancestors of home, top-level dirs, and any root not
    named 'agentbox' (or agentbox-*) — a misdirected AGENTBOX_*_HOME (e.g.
    ~/.local/share) must never turn purge into a mass delete of unrelated state."""
    resolved = path.resolve()
    home = Path.home().resolve()
    dedicated = resolved.name == "agentbox" or resolved.name.startswith("agentbox-")
    return (
        len(resolved.parts) > 2
        and resolved != home
        and not home.is_relative_to(resolved)
        and dedicated
    )


def stop_boxes(app: App) -> int:
    """Remove every instance's container and network; returns how many are confirmed gone.

    Done before any state is deleted: a box left running would be bound to
    directories that no longer exist, invisible to every later command.
    Nothing is claimed without the daemon's word: with docker unreachable
    the boxes are named with the command that removes them, and a container
    that survives its removal stops the purge.
    """
    names = instance_names(app)
    left = remove_boxes(app, names)
    if left is None:
        if names:
            listing = " ".join(f"agentbox-{name}" for name in names)
            warn(
                f"docker is unreachable — the boxes of {len(names)} instance(s) were not removed; "
                f"if they exist: docker rm -f {listing}"
            )
        return 0
    if left:
        raise AgentBoxError(
            f"could not remove {', '.join(f'agentbox-{name}' for name in left)} — no host state was deleted; "
            "remove the container(s) by hand and run purge again"
        )
    return len(names)


def cmd_purge(app: App, args: argparse.Namespace) -> None:
    """Remove ALL host state behind a default-deny prompt; --image also drops the base tag."""
    existing = {name: root for name, root in purge_roots(app.paths).items() if root.exists()}
    if not existing and not args.image:
        info("nothing to purge — no agentbox state found")
        return
    listing = "".join(f"\n  {root}" for root in existing.values())
    if not args.force and not confirm(
        f"Delete ALL agentbox state under:{listing}\n"
        "Running boxes are stopped; registry, artifacts, sessions and config will be gone. [y/N] "
    ):
        info("aborted — nothing deleted")
        return
    boxes = stop_boxes(app)
    if boxes:
        info(f"removed the containers of {boxes} instance(s)")
    for root in existing.values():
        if not safe_purge_root(root):
            warn(f"refusing to remove {root} — purge only deletes agentbox-named roots; remove it manually")
            continue
        shutil.rmtree(root)
        info(f"removed {root}")
    if args.image:
        if not app.docker.daemon_ok():
            warn(
                "docker is unreachable — image agentbox:latest was not removed; "
                "if it exists: docker rmi agentbox:latest"
            )
        elif app.docker.run(["rmi", "agentbox:latest"]).returncode == 0:
            info("removed image agentbox:latest")
        else:
            info("image agentbox:latest not removed (missing or in use)")


def register(sub: SubParsers) -> None:
    """Add host-domain subcommands (grammar lives beside its handlers)."""
    p = sub.add_parser("path", help="print host paths")
    p.add_argument("what", choices=sorted(PATH_TARGETS))
    p.add_argument("name", nargs="?")
    p.set_defaults(func=cmd_path)

    p = sub.add_parser("config", help="show or set config.yaml values")
    config_sub = p.add_subparsers(dest="action", required=True)
    get = config_sub.add_parser("get", help="print effective values")
    get.add_argument("key", nargs="?")
    get.set_defaults(func=config_get)
    setter = config_sub.add_parser("set", help="persist a key to config.yaml")
    setter.add_argument("key")
    setter.add_argument("value")
    setter.set_defaults(func=config_set)

    sub.add_parser("doctor", help="check the environment for common problems").set_defaults(func=cmd_doctor)

    p = sub.add_parser("clean", help="remove orphaned instance dirs, orphaned artifacts, empty log dirs and caches")
    p.add_argument("--force", action="store_true", help="skip confirmation prompts")
    p.set_defaults(func=cmd_clean)

    p = sub.add_parser("purge", help="remove ALL host state (registry, artifacts, sessions, config, caches)")
    p.add_argument("--force", action="store_true", help="skip the confirmation prompt")
    p.add_argument("--image", action="store_true", help="also remove the agentbox:latest docker image")
    p.set_defaults(func=cmd_purge)
