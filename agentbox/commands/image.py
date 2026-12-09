"""Image handlers: permissions regeneration and update.

update always builds the base tag — a persistent AGENTBOX_IMAGE export must
never retag the base — and recreates running instances by replaying their
recorded specs (read → fill targets → write). An instance is only taken
down once its image is local and passes policy, so a failed pull or a
strict refusal leaves the running box untouched.
"""

import argparse
from dataclasses import replace

from agentbox.app import App
from agentbox.commands import SubParsers, info
from agentbox.commands.instance import instance_names, prepare_image, resolve_targets
from agentbox.compose import ComposeProject
from agentbox.errors import AgentBoxError
from agentbox.permissions import write_configs
from agentbox.spec import BASE_IMAGE


def cmd_permissions(app: App, args: argparse.Namespace) -> None:
    """Regenerate harness configs from permissions.yaml + mcp/*.json."""
    written = write_configs(app.paths)
    relative = ", ".join(str(path.relative_to(app.paths.repo)) for path in written)
    info(f"regenerated {relative} from permissions.yaml")


def cmd_update(app: App, args: argparse.Namespace) -> int | None:
    """Rebuild the base image; --all replays recorded specs for running instances."""
    code = app.docker.build(app.paths.compose_base, BASE_IMAGE)
    if code != 0:
        raise AgentBoxError("image build failed")
    info("image rebuilt — running containers keep the old image until recreated")
    if not args.all:
        info("instances pick up the new image on their next 'up'")
        return 0
    for name in instance_names(app):
        project = ComposeProject.for_instance(app.paths, name)
        if not app.docker.is_running(project):
            continue
        spec = app.instances.read(name)
        if not spec.projects:
            info(f"skipping '{spec.instance}': no projects meta")
            continue
        try:
            targets = resolve_targets(app.registry, spec.projects)
            spec = replace(spec, targets=targets)
            image = prepare_image(app, spec)
        except AgentBoxError as error:
            info(f"skipping '{spec.instance}': {error}")
            continue
        app.instances.write(spec)
        app.docker.rm_force_quiet(project)
        if app.docker.compose_up(project, image) == 0:
            info(f"recreated '{spec.instance}'")
        else:
            info(f"failed to recreate '{spec.instance}' (docker compose up returned non-zero)")
    return 0


def register(sub: SubParsers) -> None:
    """Add image-domain subcommands (grammar lives beside its handlers)."""
    p = sub.add_parser("permissions", help="regenerate harness configs from permissions.yaml")
    p.set_defaults(func=cmd_permissions)

    p = sub.add_parser("update", help="rebuild the image")
    p.add_argument("--all", action="store_true", help="also recreate currently running instances")
    p.set_defaults(func=cmd_update)
