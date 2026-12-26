from flask import Blueprint, request

from ..core.errors import ValidationError
from ..services import dockerx as d
from . import audit, ok

bp = Blueprint("containers", __name__, url_prefix="/api/containers")


@bp.get("")
def running():
    return ok(d.list_running())


@bp.post("/run")
def run():
    b = request.get_json(silent=True)
    if not isinstance(b, dict):
        raise ValidationError("Expected a JSON object body")
    ports = b.get("ports") or []
    if not isinstance(ports, list):
        raise ValidationError("ports must be a list of host:container mappings")
    r = d.run_container(b.get("image"), b.get("name"), b.get("cpus"), b.get("memory"), ports)
    audit("container.run", r["id"], b.get("image"))
    return ok(r), 201


@bp.post("/<ref>/stop")
def stop(ref):
    r = d.stop_container(ref)
    audit("container.stop", ref)
    return ok(r)


@bp.get("/<ref>/logs")
def logs(ref):
    return ok(d.logs(ref, request.args.get("tail", 200)))


@bp.get("/stats")
def stats():
    return ok(d.stats())
