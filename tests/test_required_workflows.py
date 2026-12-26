import json
import pytest
from cms import create_app
from cms.config import Config
from cms.core import shell
from cms.core.shell import Result
from cms.services import qemu
from cms.core.errors import CommandFailed


@pytest.fixture
def client_env(tmp_path, monkeypatch):
    class C(Config):
        DB_PATH = tmp_path / "cms.db"
        VM_DIR = tmp_path / "vms"
        DOCKERFILE_ROOT = tmp_path / "dockerfiles"
    calls, output = [], {"stdout": ""}
    def fake_run(args, timeout=30, check=True):
        calls.append(list(args))
        return Result(0, output["stdout"], "")
    monkeypatch.setattr(shell, "run", fake_run)
    app = create_app(C)
    return app.test_client(), calls, output, C, app


def test_required_vm_interactive_and_yaml_json_config(client_env):
    c, calls, _, _, _ = client_env
    r = c.post("/api/vms", json={"name":"interactive-01", "vcpus":2, "memory_mb":2048, "disk_gb":20})
    assert r.status_code == 201
    assert any(a[:3] == ["qemu-img", "create", "-f"] and "20G" in a for a in calls)
    cfg = {"vms":[{"name":"config-01","vcpus":1,"memory_mb":1024,"disk_gb":10}]}
    r = c.post("/api/vms/from-config", json={"yaml":json.dumps(cfg)})
    assert r.status_code == 201 and r.json["data"][0]["source"] == "config"


def test_config_duplicate_batch_creates_nothing(client_env):
    c, _, _, _, app = client_env
    payload = "vms:\n  - {name: dup, vcpus: 1}\n  - {name: dup, vcpus: 2}\n"
    assert c.post("/api/vms/from-config", data=payload).status_code == 409
    assert c.get("/api/vms").json["data"] == []


def test_config_batch_rolls_back_disks_and_database(tmp_path, monkeypatch):
    class C(Config):
        DB_PATH = tmp_path / "cms.db"
        VM_DIR = tmp_path / "vms"
        DOCKERFILE_ROOT = tmp_path / "dockerfiles"
    app = create_app(C)
    con = app.config["DB"]
    calls = {"n": 0}
    def failing(args, timeout=30, check=True):
        calls["n"] += 1
        if calls["n"] == 2:
            raise CommandFailed("simulated qemu-img failure")
        return Result(0, "", "")
    monkeypatch.setattr(shell, "run", failing)
    with pytest.raises(CommandFailed):
        qemu.create_vms_batch(con, C, [{"name":"first"},{"name":"second"}])
    assert con.execute("SELECT COUNT(*) FROM vms").fetchone()[0] == 0
    assert not (C.VM_DIR / "first").exists()
    assert not (C.VM_DIR / "second").exists()


def test_docker_required_workflows(client_env):
    c, calls, output, _, _ = client_env
    assert c.post("/api/images/dockerfile", json={"path":"site/Dockerfile", "content":"FROM nginx:alpine\nCMD [\\\"nginx\\\", \\\"-g\\\", \\\"daemon off;\\\"]"}).status_code == 201
    assert c.post("/api/images/build", json={"dockerfile":"site/Dockerfile", "tag":"northstar/site:1.0"}).status_code == 201
    output["stdout"] = "\n".join(json.dumps({"Repository":"nginx","Tag":t,"ID":"abc","Size":"40MB","CreatedSince":"2 days ago"}) for t in ["latest","alpine"])
    assert len(c.get("/api/images").json["data"]) == 2
    assert len(c.get("/api/images/search?q=nginx:alpine").json["data"]) == 1
    output["stdout"] = json.dumps({"Name":"nginx","Description":"Web server","StarCount":"1000","IsOfficial":"[OK]"})
    assert c.get("/api/images/hub-search?q=nginx").json["data"][0]["official"] is True
    assert c.post("/api/images/pull", json={"image":"nginx:latest"}).status_code == 200
    output["stdout"] = json.dumps({"ID":"abc123","Names":"web","Image":"nginx","Status":"Up 2 minutes","Ports":"80/tcp","RunningFor":"2 minutes"})
    assert c.get("/api/containers").json["data"][0]["name"] == "web"
    assert c.post("/api/containers/web/stop").status_code == 200
    assert any(a[:2] == ["docker","stop"] for a in calls)


def test_container_port_validation(client_env):
    c, _, _, _, _ = client_env
    r = c.post("/api/containers/run", json={"image":"nginx:latest", "ports":"8080:80"})
    assert r.status_code == 422
