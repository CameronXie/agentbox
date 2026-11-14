from dataclasses import replace

from agentbox.spec import InstanceSpec


def spec_for(instance="x", projects=("a",), dev=False, offline=False, image=None):
    return InstanceSpec(
        instance=instance,
        projects=list(projects),
        targets={name: f"/tmp/{name}" for name in projects},
        dev=dev,
        offline=offline,
        image=image,
    )


def test_read_missing_instance_returns_defaults(app):
    assert app.instances.read("nobody") == InstanceSpec(instance="nobody", projects=[], targets={})


def test_write_read_round_trip(app):
    app.instances.write(spec_for(dev=True, offline=True, image="mybox"))
    spec = app.instances.read("x")
    assert spec.instance == "x"
    assert spec.projects == ["a"]
    assert spec.dev is True
    assert spec.offline is True
    assert spec.image == "mybox"


def test_read_returns_targets_empty_by_contract(app):
    app.instances.write(spec_for())
    assert app.instances.read("x").targets == {}


def test_base_image_marker_dropped(app):
    app.instances.write(spec_for(image="agentbox:latest"))
    assert app.instances.read("x").image is None
    assert not (app.instances.root("x") / "image").exists()


def test_flags_normalized_on_rewrite(app):
    app.instances.write(spec_for(dev=True))
    spec = replace(app.instances.read("x"), dev=False, targets={"a": "/tmp/a"})
    app.instances.write(spec)
    assert app.instances.read("x").dev is False


def test_write_regenerates_override(app):
    app.instances.write(spec_for(projects=("a", "b")))
    override = app.instances.root("x") / "compose.override.yaml"
    assert "/work/a" in override.read_text()
    assert "/work/b" in override.read_text()


def test_destroy_removes_logs_too(app):
    (app.paths.logs / "x").mkdir(parents=True)
    app.instances.destroy("x")
    assert not (app.paths.logs / "x").exists()
