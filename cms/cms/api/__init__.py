"""API blueprints. Each module owns one domain and is built by one teammate."""
from flask import Blueprint, current_app, jsonify, request

from ..core import shell
from ..core.errors import CMSError

api = Blueprint("api", __name__, url_prefix="/api")


def ok(data=None, **extra):
    return jsonify({"ok": True, "data": data, **extra})


def audit(action, target, detail="", ok_=True):
    from .. import db
    db.audit(current_app.config["DB"], action, target, detail, ok_)


def _handle(e):
    audit(request.method, request.path, e.message, False)
    return jsonify(e.to_dict()), e.status


@api.get("/health")
def health():
    cfg = current_app.config["CMS"]
    return ok({
        "docker": bool(shell.which("docker")),
        "qemu": bool(shell.which(cfg.QEMU_BIN)),
        "qemu_img": bool(shell.which(cfg.QEMU_IMG)),
        "kvm": __import__("os").path.exists("/dev/kvm"),
    })


def register_modules(app):
    """Modules plug in here. Missing modules are skipped, not faked."""
    app.register_error_handler(CMSError, _handle)
    for mod in ("vms", "images", "containers", "monitoring"):
        try:
            m = __import__(f"cms.api.{mod}", fromlist=["bp"])
            app.register_blueprint(m.bp)
        except ModuleNotFoundError as e:
            if e.name != f"cms.api.{mod}":
                raise
