from flask import Flask, render_template

from .config import Config
from . import db
from .api import api, register_modules
from .services.monitor import Monitor


def create_app(config=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
    cfg = config or Config
    app.config["CMS"] = cfg
    app.config["JSON_SORT_KEYS"] = False
    app.config["DB"] = db.connect(cfg.DB_PATH)
    cfg.VM_DIR.mkdir(parents=True, exist_ok=True)
    cfg.DOCKERFILE_ROOT.mkdir(parents=True, exist_ok=True)
    app.config["MONITOR"] = Monitor(cfg)
    if cfg.START_SAMPLER:
        app.config["MONITOR"].start()
    app.register_blueprint(api)
    register_modules(app)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.errorhandler(404)
    def not_found(_error):
        from flask import jsonify, request
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": {"code": "not_found", "message": "API endpoint not found", "hint": None}}), 404
        return "Not found", 404

    return app
