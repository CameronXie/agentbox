"""Instance lifecycle handlers: up, in, down, destroy, ls.

All mount/docker decisions funnel through cmd_up; the image chain and floor
verification live here because only starting an instance can enforce them.
"""

import argparse
import os
import sys
from pathlib import Path

from agentbox.app import App
from agentbox.commands import SubParsers, confirm, info, warn
from agentbox.compose import ComposeProject, override_yaml
from agentbox.errors import AgentBoxError, ProjectNotRegistered, ProjectPathMissing
from agentbox.harness import opencode
from agentbox.registry import Registry
from agentbox.spec import BASE_IMAGE, OVERRIDE_FILE, InstanceSpec
from agentbox.validation import check_name, inspect_project_env


def instance_names(app: App) -> list[str]:
    """Every instance directory name, sorted; none before the first instance."""
    if not app.paths.instances.is_dir():
        return []
    return [entry.name for entry in sorted(app.paths.instances.iterdir()) if entry.is_dir()]


def resolve_targets(registry: Registry, projects: list[str]) -> dict[str, str]:
    """{project: path} for registered projects whose paths exist; typed errors otherwise."""
    targets: dict[str, str] = {}
    for project in projects:
        path = registry.require(project)
        if not os.path.isdir(path):
            raise ProjectPathMissing(f"project '{project}' path no longer exists: {path}")
        targets[project] = path
    return targets


def resolve_image(app: App, instance: str, flag: str | None) -> str | None:
    """Image precedence: --image flag > recorded spec > env default > None(base).

    The env value was captured once at build_app; the spec records it at
    first up so resumes never silently fall back to base.
    """
    return flag or app.instances.read(instance).image or app.image_env


def warn_port_conflicts(app: App, instance: str, port: int | None) -> None:
    """Warn when another instance already records the same host port.

    A warning, not an error: a stopped instance may hold a stale marker,
    and compose fails loudly at bind time when two running boxes collide.
    """
    if not port:
        return
    for name in instance_names(app):
        if name != instance and app.instances.read(name).port == port:
            warn(f"port {port} is also recorded by instance '{name}' — only one box can bind it at a time")


def warn_project_env(targets: dict[str, str]) -> None:
    """Warn when a project's .agentbox/.env has filtered keys or malformed lines.

    The box's login-shell profile warns on the same entries, but `up --port`
    runs detached and `in -- <cmd>` skips login shells, so reporting here
    ensures filtered keys are never silently lost.
    """
    for target in targets.values():
        env_file = Path(target) / ".agentbox" / ".env"
        skipped, malformed = inspect_project_env(env_file)
        if skipped:
            warn(
                f"{env_file}: skipped key(s) outside the allow list: {', '.join(skipped)} "
                "(put other env vars in ~/.config/agentbox/env or the instance .env)"
            )
        if malformed:
            lines = ", ".join(f"line {number}" for number in malformed)
            warn(f"{env_file}: ignored malformed line(s): {lines} (expected KEY=VALUE)")


def verify_image_policy(app: App, image: str, strict: bool = False) -> None:
    """Report harness policy problems for a non-base image.

    Warnings never block; a strict spec turns them into a refusal, so an
    image that cannot be vouched for is never started.
    """
    if image == BASE_IMAGE:
        return
    warnings = opencode.policy_warnings(app.docker, app.paths.repo, image)
    if strict and warnings:
        raise AgentBoxError("image does not meet the repo policy (strict mode):\n  " + "\n  ".join(warnings))
    for warning in warnings:
        warn(warning)


def write_log(app: App, instance: str, filename: str, text: str | None) -> None:
    """Persist captured container output under logs/<instance>/; None skips."""
    if text is None:
        return
    log_dir = app.paths.logs / instance
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / filename).write_text(text)


def capture_logs(app: App, instance: str, filename: str) -> None:
    """Persist current container output to logs/<n>/<filename>."""
    project = ComposeProject.for_instance(app.paths, instance)
    write_log(app, instance, filename, app.docker.logs_text(project))


def prepare_image(app: App, spec: InstanceSpec) -> str:
    """Make the instance's image local and check it against policy.

    A non-base image that is missing locally is pulled, never built: left
    to compose, the repo's own image would be built and tagged with the
    requested name. The base image is the exception — compose builds it on
    first use. Returns the image reference to run.
    """
    image = spec.image_ref
    if image != BASE_IMAGE and not app.docker.image_exists(image) and app.docker.pull(image) != 0:
        raise AgentBoxError(f"image '{image}' is not present locally and could not be pulled — build or pull it first")
    verify_image_policy(app, image, spec.strict)
    return image


def plan_instance(app: App, args: argparse.Namespace) -> InstanceSpec:
    """Validate inputs and assemble the spec — no side effects, no docker.

    An existing instance's recorded flags are the resume defaults: unset
    flags inherit them (--no-dev/--no-offline/--port 0 clear, --no-strict
    relaxes), so a plain `up` never silently drops --dev/--offline/--port
    the way it never drops a recorded image.
    """
    projects = list(dict.fromkeys(args.projects))
    instance = args.name or "-".join(projects)
    check_name(instance, "instance")
    if args.image and any(char.isspace() for char in args.image):
        raise AgentBoxError(f"invalid image reference '{args.image}'")
    if args.port is not None and not 0 <= args.port <= 65535:
        raise AgentBoxError(f"--port must be 0 (unpublish) or 1-65535, got {args.port}")
    try:
        targets = resolve_targets(app.registry, projects)
    except ProjectNotRegistered as error:
        raise AgentBoxError(f"{error} (start with: agentbox add <path>)") from None
    except ProjectPathMissing as error:
        raise AgentBoxError(f"{error} (re-add it or: agentbox rm)") from None
    recorded = app.instances.read(instance) if app.instances.exists(instance) else None
    if recorded is not None and recorded.projects and recorded.projects != projects:
        warn(
            f"instance '{instance}' already exists with projects: {', '.join(recorded.projects)}"
            f" — re-recording with: {', '.join(projects)}"
        )
    dev = args.dev if args.dev is not None else bool(recorded and recorded.dev)
    offline = args.offline if args.offline is not None else bool(recorded and recorded.offline)
    strict = args.strict if args.strict is not None else bool(recorded and recorded.strict)
    port = recorded.port if recorded is not None else None
    if args.port is not None:
        port = None if args.port == 0 else args.port
    if port and offline:
        raise AgentBoxError("--port cannot be combined with --offline — clear it with --port 0 or drop --offline")
    warn_port_conflicts(app, instance, port)
    return InstanceSpec(
        instance=instance,
        projects=projects,
        targets=targets,
        dev=dev,
        offline=offline,
        strict=strict,
        image=resolve_image(app, instance, args.image),
        port=port,
    )


def cmd_up(app: App, args: argparse.Namespace) -> int | None:
    """Plan, then persist and start — or stop at a requested plan view.

    `--print-compose` renders the plan and writes nothing; `--dry-run`
    records the spec exactly like a start would, then stops. A start
    makes the image local and checks it before recording, so a refused
    `up` leaves the recorded spec as it was.
    """
    spec = plan_instance(app, args)
    if args.print_compose:
        print(override_yaml(app.paths, spec), end="")
        return 0
    if args.dry_run:
        app.instances.write(spec)
        warn_project_env(spec.targets)
        info(f"dry run — instance '{spec.instance}' prepared with projects: {', '.join(spec.projects)}")
        info(f"override at {app.paths.instances / spec.instance / OVERRIDE_FILE} (not started)")
        return 0
    image = prepare_image(app, spec)
    app.instances.write(spec)
    code = app.docker.compose_up(ComposeProject.for_instance(app.paths, spec.instance), image)
    if code != 0:
        print("agentbox: docker compose up failed", file=sys.stderr)
        return code
    warn_project_env(spec.targets)
    info(f"instance '{spec.instance}' up — enter with: agentbox in {spec.instance}")
    return 0


def cmd_in(app: App, args: argparse.Namespace) -> int:
    """docker exec into a running box; -t only when fully interactive (stdin
    and stdout are TTYs) — a pty CRLF-mangles captured output."""
    instance = args.instance
    if not app.instances.exists(instance):
        raise AgentBoxError(f"unknown instance '{instance}'")
    project = ComposeProject.for_instance(app.paths, instance)
    if not app.docker.is_running(project):
        raise AgentBoxError(f"instance '{instance}' is not running — start with: agentbox up {instance}")
    command = args.cmd if args.cmd else ["bash", "-l"]
    return app.docker.exec(project, command, tty=sys.stdin.isatty() and sys.stdout.isatty())


def last_log_path(app: App, instance: str) -> Path | None:
    """Most recently written captured log for one instance, None when absent."""
    log_dir = app.paths.logs / instance
    if not log_dir.is_dir():
        return None
    candidates = [path for path in (log_dir / "last.log", log_dir / "last-down.log") if path.is_file()]
    return max(candidates, key=lambda path: path.stat().st_mtime, default=None)


def cmd_logs(app: App, args: argparse.Namespace) -> int:
    """docker logs passthrough for one instance, or its last captured logs."""
    instance = args.instance
    if not app.instances.exists(instance):
        raise AgentBoxError(f"unknown instance '{instance}'")
    if args.last:
        path = last_log_path(app, instance)
        if path is None:
            info(f"no captured logs for '{instance}' yet — captured on down/destroy")
            return 0
        # a captured log is data, not a state file: bytes outside UTF-8 are
        # shown replaced, never an error
        print(path.read_text(encoding="utf-8", errors="replace"), end="")
        return 0
    project = ComposeProject.for_instance(app.paths, instance)
    logs_args = ["logs", *(["-f"] if args.follow else []), project.container]
    return app.docker.run(logs_args).returncode


def cmd_down(app: App, args: argparse.Namespace) -> int | None:
    """Capture last logs, then compose down - container and network gone, data persists."""
    instance = args.instance
    if not app.instances.exists(instance):
        raise AgentBoxError(f"unknown instance '{instance}'")
    capture_logs(app, instance, "last-down.log")
    code = app.docker.compose_down(ComposeProject.for_instance(app.paths, instance))
    if code != 0:
        print("agentbox: docker compose down failed", file=sys.stderr)
        return code
    info(f"instance '{instance}' down — data, override and artifacts persist")
    info(f"last logs saved — view with: agentbox logs {instance} --last")
    return 0


def remove_container(app: App, instance: str) -> None:
    """Take the box's compose project down and remove its container; quiet
    when nothing exists."""
    project = ComposeProject.for_instance(app.paths, instance)
    if app.instances.has_override(instance):
        app.docker.compose_down_quiet(project)
    app.docker.rm_force_quiet(project)


def unreachable_box_warning(instance: str) -> str:
    """The line for a box an unreachable docker kept: the fact, and the command that removes it."""
    return (
        f"docker is unreachable — the box of instance '{instance}' was not removed; "
        f"if it exists: docker rm -f agentbox-{instance}"
    )


def remove_boxes(app: App, instances: list[str]) -> list[str] | None:
    """Take each named instance's box down; the names the daemon still has afterwards.

    None when docker is unreachable: nothing was attempted and nothing is
    known — a stopped daemon hides its containers, so None never reads as
    "gone". The caller decides whether to go on, and must say what it did
    not remove.
    """
    if not app.docker.daemon_ok():
        return None
    for instance in instances:
        remove_container(app, instance)
    return [
        instance
        for instance in instances
        if app.docker.container_exists(ComposeProject.for_instance(app.paths, instance))
    ]


def cmd_destroy(app: App, args: argparse.Namespace) -> None:
    """Prompted delete of container, network and instance dir; artifacts untouched.

    Nothing is claimed without the daemon's word: a box that survives its
    removal keeps its instance dir, and an unreachable docker is named with
    the command that removes the box.
    """
    instance = args.instance
    if not app.instances.exists(instance):
        raise AgentBoxError(f"unknown instance '{instance}'")
    if not args.force and not confirm(f"Delete instance '{instance}' and its data? [y/N] "):
        info("aborted — nothing deleted")
        return
    text = app.docker.logs_text(ComposeProject.for_instance(app.paths, instance))
    left = remove_boxes(app, [instance])
    if left is None:
        warn(unreachable_box_warning(instance))
    elif left:
        raise AgentBoxError(
            f"could not remove agentbox-{instance} — instance not destroyed; "
            "remove the container by hand and run destroy again"
        )
    app.instances.destroy(instance)
    write_log(app, instance, "last.log", text)
    info(f"destroyed instance '{instance}' — artifacts untouched")


def ls_project_lines(app: App) -> list[str]:
    """Registry table lines with header; empty registry returns []."""
    entries = app.registry.entries()
    if not entries:
        return []
    lines = [f"{'NAME':<20}PATH"]
    for name, path in entries.items():
        missing = "" if os.path.isdir(path) else " [missing]"
        lines.append(f"{name:<20}{path}{missing}")
    return lines


def ls_instance_lines(app: App) -> list[str]:
    """Instance table lines with header; no instances returns []."""
    specs = [(name, app.instances.read(name)) for name in instance_names(app)]
    if not specs:
        return []
    lines = [f"{'NAME':<20}{'PROJECTS':<24}{'IMAGE':<28}STATUS"]
    for name, spec in specs:
        project = ComposeProject.for_instance(app.paths, name)
        lines.append(f"{name:<20}{','.join(spec.projects):<24}{spec.image_ref:<28}{app.docker.status(project)}")
    return lines


def cmd_ls(app: App, args: argparse.Namespace) -> None:
    """Print the projects or instances table (hints when empty)."""
    lines = ls_project_lines(app) if args.projects else ls_instance_lines(app)
    if lines:
        print("\n".join(lines))
        return
    if args.projects:
        info("no projects — add one with: agentbox add <path>")
    else:
        info("no instances — create one with: agentbox up <project>")


def show_lines(app: App, instance: str) -> list[str]:
    """One instance's spec and network posture rendered as output lines (pure)."""
    spec = app.instances.read(instance)
    root = app.instances.root(instance)
    project = ComposeProject.for_instance(app.paths, instance)
    return [
        f"instance:  {spec.instance}",
        f"projects:  {', '.join(spec.projects) or '-'}",
        f"image:     {spec.image_ref}",
        f"dev:       {'yes' if spec.dev else 'no'}",
        f"offline:   {'yes' if spec.offline else 'no'}",
        f"strict:    {'yes' if spec.strict else 'no'}",
        f"status:    {app.docker.status(project)}",
        f"network:   {'none' if spec.offline else 'full outbound'}",
        f"published: {f'127.0.0.1:{spec.port} -> opencode server' if spec.port else 'nothing'}",
        f"override:  {root / OVERRIDE_FILE}",
        f"data:      {root / 'data'}",
    ]


def cmd_show(app: App, args: argparse.Namespace) -> None:
    """Print one instance's recorded spec and live status (read-only)."""
    if not app.instances.exists(args.instance):
        raise AgentBoxError(f"unknown instance '{args.instance}'")
    print("\n".join(show_lines(app, args.instance)))


def register(sub: SubParsers) -> None:
    """Add instance-domain subcommands (grammar lives beside its handlers)."""
    p = sub.add_parser("up", help="start (or resume) an instance with projects")
    p.add_argument("projects", nargs="+", metavar="project")
    p.add_argument("--name", help="instance name (defaults to projects joined with '-')")
    p.add_argument(
        "--dev",
        action=argparse.BooleanOptionalAction,
        help="mount the repo's kit (skills, agents, commands, bootstrap) live and read-only (resumes keep it)",
    )
    p.add_argument(
        "--offline",
        action=argparse.BooleanOptionalAction,
        help="disable container networking (resumes keep the recorded value)",
    )
    p.add_argument("--image", help="run this image instead of agentbox:latest (recorded for the instance)")
    p.add_argument(
        "--port",
        type=int,
        help="expose the box's opencode server on this host port, localhost only (0 unpublishes)",
    )
    p.add_argument(
        "--strict",
        action=argparse.BooleanOptionalAction,
        help="refuse a non-base image that fails the repo policy check instead of warning; "
        "the base image is never checked at up (resumes keep the recorded value)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="record the instance exactly like a start would, but do not start it",
    )
    p.add_argument(
        "--print-compose",
        action="store_true",
        help="print the override a start would use and exit; nothing is written",
    )
    p.set_defaults(func=cmd_up)

    p = sub.add_parser("in", help="enter a running instance")
    p.add_argument("instance")
    p.set_defaults(func=cmd_in)

    p = sub.add_parser("exec", help="alias of 'in'")
    p.add_argument("instance")
    p.set_defaults(func=cmd_in)

    p = sub.add_parser("down", help="stop an instance (container removed, data persists)")
    p.add_argument("instance")
    p.set_defaults(func=cmd_down)

    p = sub.add_parser("destroy", help="delete an instance and its data")
    p.add_argument("instance")
    p.add_argument("--force", action="store_true", help="skip the confirmation prompt")
    p.set_defaults(func=cmd_destroy)

    p = sub.add_parser("ls", help="list instances (or projects with --projects)")
    p.add_argument("--projects", action="store_true", help="list registered projects")
    p.set_defaults(func=cmd_ls)

    p = sub.add_parser("show", help="print an instance's recorded spec and status")
    p.add_argument("instance")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("logs", help="show container logs of an instance")
    p.add_argument("instance")
    p.add_argument("-f", "--follow", action="store_true", help="follow log output")
    p.add_argument(
        "-l", "--last", action="store_true", help="print the logs captured at down/destroy instead of live output"
    )
    p.set_defaults(func=cmd_logs)
