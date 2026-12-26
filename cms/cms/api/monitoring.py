import json
import time

from flask import Blueprint, Response, current_app, request

from ..core import validators as v
from ..core.errors import NotFound
from ..services import dockerx
from . import audit, ok

bp = Blueprint("monitoring", __name__, url_prefix="/api")


def _mon():
    return current_app.config["MONITOR"]


@bp.get("/overview")
def overview():
    con = current_app.config["DB"]
    vms = con.execute("SELECT COUNT(*) t, SUM(status='running') r FROM vms").fetchone()
    snap = _mon().snapshot()
    return ok({"vms_total": vms["t"], "vms_running": vms["r"] or 0,
               "containers_running": len(snap.get("containers", {})), **snap})


@bp.get("/metrics")
def metrics():
    scope = request.args.get("scope", "host")
    if scope not in ("host", "vm", "container"):
        raise v.ValidationError("scope must be host, vm or container")
    window = v.int_range(request.args.get("window", 300), "window", 10, 3600)
    return ok(_mon().history(scope, request.args.get("ref", "host"), window))


@bp.get("/insights")
def insights():
    return ok(_mon().insights())


@bp.get("/alerts")
def alerts():
    q = "SELECT * FROM alerts" + (" WHERE acknowledged=0" if request.args.get("unack") else "") + " ORDER BY ts DESC LIMIT 200"
    return ok([dict(r) for r in current_app.config["DB"].execute(q)])


@bp.post("/alerts/<int:aid>/ack")
def ack(aid):
    con = current_app.config["DB"]
    if con.execute("UPDATE alerts SET acknowledged=1 WHERE id=?", (aid,)).rowcount == 0:
        raise NotFound("Alert not found")
    con.commit()
    return ok()


@bp.post("/alerts/ack-all")
def ack_all():
    con = current_app.config["DB"]
    con.execute("UPDATE alerts SET acknowledged=1")
    con.commit()
    return ok()


@bp.get("/events")
def events():
    con = current_app.config["DB"]
    return ok([dict(r) for r in con.execute("SELECT * FROM events ORDER BY id DESC LIMIT 200")])


@bp.get("/stream")
def stream():
    mon, interval = _mon(), current_app.config["CMS"].METRIC_INTERVAL_S

    def gen():
        while True:
            yield f"data: {json.dumps(mon.snapshot(), default=str)}\n\n"
            time.sleep(interval)
    return Response(gen(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"})


# ---- one-click demo: CPU burner container that trips the alert + anomaly pipeline ----
DEMO = "cms-demo-load"


@bp.post("/demo/load")
def demo_start():
    r = dockerx.run_container("alpine:latest", name=DEMO, cpus="1", memory="64m",
                              command=["sh", "-c", "while :; do :; done"])
    audit("demo.load.start", DEMO)
    return ok(r), 201


@bp.post("/demo/stop")
def demo_stop():
    dockerx.stop_container(DEMO)
    dockerx._docker(["rm", "-f", DEMO])
    audit("demo.load.stop", DEMO)
    return ok()
