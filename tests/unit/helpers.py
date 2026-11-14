import subprocess
from types import SimpleNamespace

from agentbox.commands.project import cmd_add
from agentbox.docker import Docker
from agentbox.harness import opencode


def ns(**kwargs):
    return SimpleNamespace(**kwargs)


def up_ns(**overrides):
    """Namespace for cmd_up; None flags mean 'inherit the recorded spec'."""
    base = {
        "projects": ["a"],
        "name": None,
        "dev": None,
        "offline": None,
        "image": None,
        "dry_run": False,
        "print_compose": False,
        "port": None,
    }
    base.update(overrides)
    return ns(**base)


def add_project(app, tmp_path, name="a"):
    """Register one project directory and return its path."""
    project = tmp_path / f"p{name}"
    project.mkdir()
    cmd_add(app, ns(path=str(project), name=name))
    return project


def make_instance(app, name, projects, running=True, dev=False, override=True):
    """Lay down one instance dir in the marker format (InstanceStore's private layout)."""
    root = app.paths.instances / name
    root.mkdir(parents=True, exist_ok=True)
    (root / "projects").write_text("\n".join(projects) + "\n")
    if dev:
        (root / "dev").touch()
    if override:
        (root / "compose.override.yaml").touch()
    if running:
        app.docker.running.add(name)


class FakeDocker(Docker):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.running = set()
        self.statuses = {}
        self.fail_on = []
        self.healthy = True
        self.compose_version_text = "Docker Compose version v2.35.0"
        self.logs_output = "container-log-output"
        self.policy_content = '{"permission": {"bash": {}}}'
        self.global_content = None
        self.existing_images = set()

    def run(self, args):
        self.calls.append(args)
        code = 1 if any(fragment in args for fragment in self.fail_on) else 0
        return subprocess.CompletedProcess(args, code)

    def run_with(self, args, env):
        self.calls.append(args)
        self.env_overrides = env
        if "up" in args:
            self.existing_images.add(env["AGENTBOX_IMAGE"])
        code = 1 if any(fragment in args for fragment in self.fail_on) else 0
        return subprocess.CompletedProcess(args, code)

    def run_quiet(self, args):
        self.calls.append(args)

    def is_running(self, project):
        return project.name in self.running

    def status(self, project):
        return self.statuses.get(project.name, "not created")

    def available(self):
        return True

    def daemon_ok(self):
        return self.healthy

    def compose_version(self):
        return self.compose_version_text if self.healthy else None

    def logs_text(self, project):
        return self.logs_output

    def image_file(self, image, container_path):
        if image not in self.existing_images:
            return None
        if container_path == opencode.FLOOR_PATH:
            return self.policy_content
        if container_path == opencode.GLOBAL_PATH:
            return self.global_content
        return None

    def image_exists(self, image):
        return image in self.existing_images

    def last(self, fragment):
        return next((call for call in reversed(self.calls) if fragment in call), None)
