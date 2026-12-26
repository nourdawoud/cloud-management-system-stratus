from flask import Blueprint, current_app, request

from ..services import qemu
from ..core.errors import ValidationError
from . import audit, ok

bp = Blueprint("vms", __name__, url_prefix="/api/vms")


def _ctx():
    return current_app.config["DB"], current_app.config["CMS"]


def _json():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise ValidationError("Expected a JSON object body")
    return d


@bp.get("")
def list_():
    return ok(qemu.list_vms(_ctx()[0]))


@bp.post("")
def create():
    con, cfg = _ctx()
    vm = qemu.create_vm(con, cfg, _json(), "interactive")
    audit("vm.create", vm["name"], f"{vm['vcpus']} vCPU / {vm['memory_mb']} MB / {vm['disk_gb']} GB")
    return ok(vm), 201


@bp.post("/from-config")
def from_config():
    con, cfg = _ctx()
    if "file" in request.files:
        try:
            text = request.files["file"].read(20000).decode("utf-8")
        except UnicodeDecodeError:
            raise ValidationError("Configuration file must be UTF-8 text")
    elif request.is_json:
        text = str(_json().get("yaml", ""))
    else:
        text = request.get_data(as_text=True)
    specs = qemu.parse_config(text)
    created = qemu.create_vms_batch(con, cfg, specs, "config")
    for vm in created:
        audit("vm.create", vm["name"], "from config file")
    return ok(created), 201


@bp.get("/<name>")
def get(name):
    return ok(qemu.get_vm(_ctx()[0], name))


@bp.post("/<name>/start")
def start(name):
    con, cfg = _ctx()
    vm = qemu.start_vm(con, cfg, name)
    audit("vm.start", name, f"pid {vm['pid']}")
    return ok(vm)


@bp.post("/<name>/stop")
def stop(name):
    vm = qemu.stop_vm(_ctx()[0], name)
    audit("vm.stop", name)
    return ok(vm)


@bp.delete("/<name>")
def delete(name):
    con, cfg = _ctx()
    qemu.delete_vm(con, cfg, name)
    audit("vm.delete", name)
    return ok()


@bp.get("/<name>/snapshots")
def snaps(name):
    con, cfg = _ctx()
    return ok(qemu.list_snapshots(con, cfg, name))


@bp.post("/<name>/snapshots/<action>")
def snap_action(name, action):
    if action not in ("create", "restore", "delete"):
        raise ValidationError("Action must be create, restore or delete")
    con, cfg = _ctx()
    out = qemu.snapshot(con, cfg, name, action, _json().get("tag"))
    audit(f"vm.snapshot.{action}", name, _json().get("tag"))
    return ok(out)


@bp.post("/<name>/clone")
def clone(name):
    con, cfg = _ctx()
    vm = qemu.clone_vm(con, cfg, name, _json().get("name"))
    audit("vm.clone", vm["name"], f"from {name}")
    return ok(vm), 201
