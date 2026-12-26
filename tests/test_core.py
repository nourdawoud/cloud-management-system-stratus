import pytest
from cms.core import validators as v
from cms.core.errors import ValidationError
from cms.core.shell import run


@pytest.mark.parametrize("bad", ["", "a b", "x;rm -rf /", "../x", "-flag", "a" * 64])
def test_vm_name_rejects(bad):
    with pytest.raises(ValidationError):
        v.vm_name(bad)


def test_vm_name_ok():
    assert v.vm_name("web-01") == "web-01"


def test_int_range():
    assert v.int_range("4", "vcpus", 1, 16) == 4
    with pytest.raises(ValidationError):
        v.int_range("99", "vcpus", 1, 16)


@pytest.mark.parametrize("ok", ["nginx", "nginx:latest", "myorg/app:1.0"])
def test_image_ok(ok):
    assert v.image_ref(ok) == ok


@pytest.mark.parametrize("bad", ["", "a b", "nginx;ls", "$(x)"])
def test_image_bad(bad):
    with pytest.raises(ValidationError):
        v.image_ref(bad)


def test_path_traversal_blocked(tmp_path):
    with pytest.raises(ValidationError):
        v.safe_path("../../etc/passwd", tmp_path)
    assert v.safe_path("app/Dockerfile", tmp_path).parent.name == "app"


def test_run_rejects_string_command():
    with pytest.raises(TypeError):
        run("ls -la")


def test_health_endpoint(tmp_path):
    from cms import create_app
    from cms.config import Config

    class C(Config):
        DB_PATH = tmp_path / "t.db"
        VM_DIR = tmp_path / "vms"
        DOCKERFILE_ROOT = tmp_path / "df"

    r = create_app(C).test_client().get("/api/health")
    assert r.status_code == 200 and r.json["ok"] is True


def test_image_repository_must_be_lowercase_but_tag_may_be_mixed_case():
    assert v.image_ref("nginx:Release_1") == "nginx:Release_1"
    with pytest.raises(ValidationError):
        v.image_ref("Nginx")


def test_safe_path_requires_a_string(tmp_path):
    with pytest.raises(ValidationError):
        v.safe_path(None, tmp_path)


def test_int_range_rejects_fractional_json_numbers():
    with pytest.raises(ValidationError):
        v.int_range(1.5, "vcpus", 1, 16)
