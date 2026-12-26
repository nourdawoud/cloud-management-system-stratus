from flask import Blueprint, current_app, request

from ..core.errors import ValidationError
from ..services import dockerx as d
from . import audit, ok

bp = Blueprint("images", __name__, url_prefix="/api/images")


def _body():
    b = request.get_json(silent=True)
    if not isinstance(b, dict):
        raise ValidationError("Expected a JSON object body")
    return b


def _root():
    return current_app.config["CMS"].DOCKERFILE_ROOT


@bp.get("")
def list_():
    return ok(d.list_images())


@bp.get("/search")
def local():
    return ok(d.search_local(request.args.get("q", "")))


@bp.get("/hub-search")
def hub():
    return ok(d.search_hub(request.args.get("q", "")))


@bp.post("/dockerfile")
def dockerfile():
    b = _body()
    r = d.create_dockerfile(_root(), b.get("path"), b.get("content"), bool(b.get("overwrite")))
    audit("dockerfile.create", r["path"], f"{r['bytes']} bytes")
    return ok(r), 201


@bp.post("/build")
def build():
    b = _body()
    r = d.build_image(_root(), b.get("dockerfile"), b.get("tag"))
    audit("image.build", r["tag"], b.get("dockerfile"))
    return ok(r), 201


@bp.post("/pull")
def pull():
    r = d.pull_image(_body().get("image"))
    audit("image.pull", r["image"])
    return ok(r)
