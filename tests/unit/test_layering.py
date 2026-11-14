"""The import graph is the architecture — these rules are its contract.

Layers (a module imports only its own layer or below):
  0 errors, spec, config          vocabulary, instance definition, host paths
  1 validation, registry, mcp, compose  input rules, projects store, mcp store, compose domain
  2 instances, docker             spec store, the subprocess adapter
  3 harness/                      per-harness profiles
  4 permissions                   the policy engine
  5 app                           composition root (the one env read)
  6 doctor                        diagnostics (consumes App)
  7 commands/                     handlers + their grammar
  8 cli                           dispatch
  9 __main__                      entry point
"""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "agentbox"

LAYER_OF = {
    "errors": 0,
    "spec": 0,
    "config": 0,
    "validation": 1,
    "registry": 1,
    "mcp": 1,
    "compose": 1,
    "instances": 2,
    "docker": 2,
    "harness": 3,
    "permissions": 4,
    "app": 5,
    "doctor": 6,
    "commands": 7,
    "cli": 8,
    "__main__": 9,
}


def module_name(path: Path) -> str:
    parts = path.relative_to(SRC).with_suffix("").parts
    parts = tuple(part for part in parts if part != "__init__")
    return ".".join(parts)


def own_layer(path: Path) -> int:
    name = module_name(path)
    if not name:
        return 0
    top = name.split(".")[0]
    assert top in LAYER_OF, f"unclassified module: {path}"
    return LAYER_OF[top]


def internal_imports(path: Path) -> list[tuple[str, int]]:
    tree = ast.parse(path.read_text())
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("agentbox."):
            target = node.module.removeprefix("agentbox.")
            imports.append((target, LAYER_OF[target.split(".")[0]]))
    return imports


@pytest.mark.parametrize("path", sorted(SRC.rglob("*.py")), ids=module_name)
def test_layers_only_import_downward(path):
    own = own_layer(path)
    for target, theirs in internal_imports(path):
        assert theirs <= own, f"{module_name(path)} (layer {own}) imports {target} (layer {theirs})"


def test_docker_is_the_only_subprocess_module():
    offenders = []
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text())
        uses_subprocess = any(
            isinstance(node, ast.Import) and any(alias.name == "subprocess" for alias in node.names)
            for node in ast.walk(tree)
        ) or any(isinstance(node, ast.ImportFrom) and node.module == "subprocess" for node in ast.walk(tree))
        if uses_subprocess:
            offenders.append(str(path.relative_to(SRC)))
    assert offenders == ["docker.py"], f"subprocess leaked outside the adapter: {offenders}"


def test_os_environ_read_only_at_composition_root():
    """Config values come from env only via config.Paths.from_env and build_app.

    docker.py's `env={**os.environ, **env}` is propagation to child processes
    (subprocess has no partial-env API), not a config read — allowed.
    """
    allowed = {"config.py", "app.py", "docker.py"}
    offenders = [
        str(path.relative_to(SRC))
        for path in SRC.rglob("*.py")
        if "os.environ" in path.read_text() and path.name not in allowed
    ]
    assert offenders == [], f"env read outside the composition root: {offenders}"
