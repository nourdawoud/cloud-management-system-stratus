import json
import pytest
from cms import create_app
from cms.config import Config
from cms.services.monitor import linear_slope, zscore_anomaly


def test_zscore_flags_spike_not_noise():
    calm = [10.0, 11, 9, 10, 10, 11, 9, 10, 10, 11] * 3
    assert zscore_anomaly(calm + [95])[0] is True
    assert zscore_anomaly(calm + [12])[0] is False
    assert zscore_anomaly([5.0] * 30 + [5.4])[0] is False  # zero variance, tiny delta
    assert zscore_anomaly([1.0, 2.0])[0] is False           # too little data


def test_linear_slope():
    assert linear_slope([(t, 50 + 0.5 * t) for t in range(20)]) == pytest.approx(0.5)
    assert linear_slope([(0, 1), (1, 2)]) == 0.0


@pytest.fixture
def app(tmp_path):
    class C(Config):
        DB_PATH = tmp_path / "t.db"
        VM_DIR = tmp_path / "vms"
        DOCKERFILE_ROOT = tmp_path / "df"
    a = create_app(C)
    m = a.config["MONITOR"]
    m.state = {"cpu": 10.0, "mem": 40.0}
    m.collect_host = lambda: {"cpu": m.state["cpu"], "mem": m.state["mem"], "disk": 30.0,
                              "mem_used_mb": 1, "mem_total_mb": 2}
    m.collect_vms = lambda: ({}, [])
    m.collect_containers = lambda: {"web": {"cpu": 95.0, "mem": 10.0, "usage": "5MiB / 64MiB"}}
    return a


def test_cpu_alert_after_streak_and_cooldown(app):
    m, c = app.config["MONITOR"], app.test_client()
    m.state["cpu"] = 92.0
    for i in range(6):
        m.tick(now=1000 + i)
    alerts = c.get("/api/alerts").json["data"]
    host = [a for a in alerts if a["scope"] == "host" and "CPU above" in a["message"]]
    assert len(host) == 1 and host[0]["severity"] == "warning"  # dedup within cooldown
    assert any(a["scope"] == "container" and a["ref"] == "web" for a in alerts)


def test_ack_and_unack_filter(app):
    m, c = app.config["MONITOR"], app.test_client()
    m.state["mem"] = 97.0
    for i in range(4):
        m.tick(now=2000 + i)
    first = c.get("/api/alerts?unack=1").json["data"][0]
    assert first["severity"] == "critical"
    assert c.post(f"/api/alerts/{first['id']}/ack").status_code == 200
    assert all(a["id"] != first["id"] for a in c.get("/api/alerts?unack=1").json["data"])
    assert c.post("/api/alerts/9999/ack").status_code == 404


def test_anomaly_alert_on_spike(app):
    m, c = app.config["MONITOR"], app.test_client()
    for i in range(25):
        m.state["cpu"] = 10.0 + (i % 3)
        m.tick(now=3000 + i)
    m.state["cpu"] = 70.0
    m.tick(now=3100)
    msgs = [a["message"] for a in c.get("/api/alerts").json["data"]]
    assert any(x.startswith("Anomaly: CPU spike") for x in msgs)
    assert any(i["kind"] == "anomaly" for i in m.insights(now=3101))


def test_memory_forecast_insight(app):
    m = app.config["MONITOR"]
    import time
    now = time.time()
    for i in range(30):
        m.state["mem"] = 50 + i * 0.5
        m.tick(now=now - 60 + i * 2)
    f = [i for i in m.insights(now=now) if i["kind"] == "forecast"]
    assert f and "projected full" in f[0]["message"]


def test_vm_crash_detected(app):
    m, c = app.config["MONITOR"], app.test_client()
    app.config["DB"].execute("INSERT INTO vms(name,vcpus,memory_mb,status,pid) VALUES('v1',1,512,'running',999999)")
    app.config["DB"].commit()
    m.collect_vms = lambda: ({}, ["v1"])
    m.tick(now=4000)
    assert any("exited unexpectedly" in a["message"] for a in c.get("/api/alerts").json["data"])
    assert c.get("/api/vms/v1").json["data"]["status"] == "stopped"


def test_metrics_overview_stream(app):
    m, c = app.config["MONITOR"], app.test_client()
    import time
    m.tick(now=time.time())
    assert len(c.get("/api/metrics?scope=host&ref=host&window=60").json["data"]) == 1
    assert c.get("/api/metrics?scope=bad").status_code == 422
    assert "vms_total" in c.get("/api/overview").json["data"]
    r = c.get("/api/stream")
    assert r.mimetype == "text/event-stream"
    chunk = next(iter(r.response))
    assert json.loads(chunk.decode()[6:])["host"]["cpu"] == 10.0
    r.close()
