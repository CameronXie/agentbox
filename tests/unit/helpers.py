import subprocess
from types import SimpleNamespace

from agentbox.commands.project import cmd_add
from agentbox.docker import Docker
from agentbox.doctor import ENV_SCRIPT_PATH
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
        "strict": None,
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
        app.docker.running.add(name)  # a running box is on the daemon
        app.docker.containers.add(name)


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
        self.sibling_content = None
        self.bootstrap_content = None
        self.env_script_content = None
        self.existing_images = set()
        self.writable_paths = set()
        self.pulls = []
        self.pull_fails = False
        self.containers = set()
        self.rm_fails_for = set()

    def run(self, args):
        self.calls.append(args)
        if "down" in args:
            self.containers.discard(self._box(args))
        code = 1 if any(fragment in args for fragment in self.fail_on) else 0
        return subprocess.CompletedProcess(args, code)

    def run_with(self, args, env):
        self.calls.append(args)
        self.env_overrides = env
        if "up" in args:
            self.existing_images.add(env["AGENTBOX_IMAGE"])
            if self._box(args) is not None:
                self.containers.add(self._box(args))
        code = 1 if any(fragment in args for fragment in self.fail_on) else 0
        return subprocess.CompletedProcess(args, code)

    def _box(self, args):
        """The instance a call names by its container; None when it names none."""
        return next((arg.removeprefix("agentbox-") for arg in args if arg.startswith("agentbox-")), None)

    def run_quiet(self, args):
        self.calls.append(args)

    def rm_force_quiet(self, project):
        """Records the call the real one makes; the container goes unless its removal is set to fail."""
        self.calls.append(["rm", "-f", project.container])
        if project.name not in self.rm_fails_for:
            self.containers.discard(project.name)

    def container_exists(self, project):
        return project.name in self.containers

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
        files = {
            opencode.FLOOR_PATH: self.policy_content,
            opencode.GLOBAL_PATH: self.global_content,
            opencode.SIBLING_PATH: self.sibling_content,
            opencode.BOOTSTRAP_PATH: self.bootstrap_content,
            ENV_SCRIPT_PATH: self.env_script_content,
        }
        return files.get(container_path)

    def image_exists(self, image):
        return image in self.existing_images

    def pull(self, image):
        """A successful pull makes the image local, as the real one does."""
        self.pulls.append(image)
        if not self.pull_fails:
            self.existing_images.add(image)
        return 1 if self.pull_fails else 0

    def agent_writable(self, image, protected, parents):
        return [path for path in (*protected, *parents) if path in self.writable_paths]

    def last(self, fragment):
        return next((call for call in reversed(self.calls) if fragment in call), None)
