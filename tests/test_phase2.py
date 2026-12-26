import json
import pytest
from cms import create_app
from cms.config import Config
from cms.core import shell
from cms.core.shell import Result


@pytest.fixture
def env(tmp_path, monkeypatch):
    class C(Config):
        DB_PATH = tmp_path / "t.db"
        VM_DIR = tmp_path / "vms"
        DOCKERFILE_ROOT = tmp_path / "df"
    calls = []
    out = {"stdout": ""}

    def fake_run(args, timeout=30, check=True):
        calls.append(list(args))
        if args[1:3] == ["create", "-f"]:
            open(args[-2] if "-b" in args else args[4], "w").close()
        return Result(0, out["stdout"], "")
    monkeypatch.setattr(shell, "run", fake_run)
    return create_app(C).test_client(), calls, out, C


def test_create_vm_and_duplicate(env):
    c, calls, _, _ = env
    r = c.post("/api/vms", json={"name": "web1", "vcpus": 2, "memory_mb": 2048, "disk_gb": 20})
    assert r.status_code == 201 and r.json["data"]["status"] == "stopped"
    assert any(a[:2] == ["qemu-img", "create"] and "20G" in a for a in calls)
    assert c.post("/api/vms", json={"name": "web1"}).status_code == 409


@pytest.mark.parametrize("body", [{"name": "bad name"}, {"name": "a", "vcpus": 99},
                                  {"name": "a", "disk_gb": 0}, {"name": "a", "cpu": 1}])
def test_create_vm_validation(env, body):
    assert env[0].post("/api/vms", json=body).status_code == 422


def test_config_file_batch_is_atomic(env):
    c = env[0]
    good = "vms:\n  - {name: a1, vcpus: 1}\n  - {name: a2, memory_mb: 512}\n"
    assert c.post("/api/vms/from-config", data=good).status_code == 201
    bad = "vms:\n  - {name: b1}\n  - {name: 'x y'}\n"
    assert c.post("/api/vms/from-config", data=bad).status_code == 422
    assert [v["name"] for v in c.get("/api/vms").json["data"]] == ["a1", "a2"]


def test_snapshot_and_clone_require_stopped_and_work(env):
    c, calls, _, _ = env
    c.post("/api/vms", json={"name": "base"})
    assert c.post("/api/vms/base/snapshots/create", json={"tag": "s1"}).status_code == 200
    assert any("snapshot" in a and "-c" in a for a in calls)
    assert c.post("/api/vms/base/clone", json={"name": "child"}).status_code == 201
    assert any("-b" in a for a in calls)


def test_dockerfile_create_rules(env):
    c = env[0]
    ok_ = c.post("/api/images/dockerfile", json={"path": "app/Dockerfile", "content": "FROM alpine\nCMD echo hi"})
    assert ok_.status_code == 201
    assert c.post("/api/images/dockerfile", json={"path": "app/Dockerfile", "content": "FROM alpine"}).status_code == 409
    assert c.post("/api/images/dockerfile", json={"path": "../../etc/x", "content": "FROM a"}).status_code == 422
    assert c.post("/api/images/dockerfile", json={"path": "n/Dockerfile", "content": "RUN ls"}).status_code == 422


def test_build_uses_safe_args(env):
    c, calls, _, _ = env
    c.post("/api/images/dockerfile", json={"path": "app/Dockerfile", "content": "FROM alpine"})
    assert c.post("/api/images/build", json={"dockerfile": "app/Dockerfile", "tag": "demo:1.0"}).status_code == 201
    assert calls[-1][:2] == ["docker", "build"] and "demo:1.0" in calls[-1]
    assert c.post("/api/images/build", json={"dockerfile": "app/Dockerfile", "tag": "x;rm -rf /"}).status_code == 422


def test_list_and_local_search(env):
    c, _, out, _ = env
    out["stdout"] = "\n".join(json.dumps({"Repository": r, "Tag": t, "ID": "abc", "Size": "5MB", "CreatedSince": "1d"})
                              for r, t in [("nginx", "latest"), ("nginx", "1.25"), ("redis", "7")])
    assert len(c.get("/api/images").json["data"]) == 3
    assert len(c.get("/api/images/search?q=nginx").json["data"]) == 2
    assert len(c.get("/api/images/search?q=nginx:1.25").json["data"]) == 1
    assert c.get("/api/images/search?q=").status_code == 422


def test_hub_search_pull_and_stop(env):
    c, calls, out, _ = env
    out["stdout"] = json.dumps({"Name": "nginx", "Description": "web", "StarCount": "20000", "IsOfficial": "[OK]"})
    h = c.get("/api/images/hub-search?q=nginx").json["data"][0]
    assert h["official"] and h["stars"] == 20000
    assert c.post("/api/images/pull", json={"image": "nginx:latest"}).status_code == 200
    assert c.post("/api/containers/web/stop").status_code == 200
    assert calls[-1][:2] == ["docker", "stop"]
    assert c.post("/api/containers/-x;y/stop").status_code in (404, 422)


def test_audit_trail_records_actions(env):
    c = env[0]
    c.post("/api/vms", json={"name": "z1"})
    c.post("/api/vms", json={"name": "bad name"})
    rows = c.application.config["DB"].execute("SELECT action, ok FROM events ORDER BY id").fetchall()
    assert [(r["action"], r["ok"]) for r in rows] == [("vm.create", 1), ("POST", 0)]
