"""MindHaven - AI Mental Health Companion (Flask application factory)."""
import logging
import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix

from config import BASE_DIR, Config

from . import extensions
from .ai.service import AIService
from .safety import DISCLAIMER, HELPLINES
from .security import MessageCipher, csrf_protect


def create_app(config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    logging.basicConfig(level=getattr(logging, app.config["LOG_LEVEL"], logging.INFO),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    instance = Path(BASE_DIR / "instance")
    instance.mkdir(exist_ok=True)

    if not app.config["SECRET_KEY"]:
        if app.config["IS_PROD"] and not app.testing:
            raise RuntimeError("SECRET_KEY must be set in production.")
        keyfile = instance / "dev_secret.key"
        if not keyfile.exists():
            import secrets
            keyfile.write_text(secrets.token_hex(32))
        app.config["SECRET_KEY"] = keyfile.read_text().strip()
        app.logger.warning("SECRET_KEY not set - using a local development key.")

    # behind a reverse proxy (Render, Railway, Fly, Heroku...) trust X-Forwarded-* once
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    extensions.init_db_engine(app.config["DATABASE_URL"])
    extensions.create_all()
    app.extensions["cipher"] = MessageCipher(app.config["MESSAGE_ENCRYPTION_KEY"], instance)
    app.extensions["ai"] = AIService(_CfgView(app.config))

    from . import auth, chat, mood, voice, wellness
    for m in (auth, chat, voice, mood, wellness):
        app.register_blueprint(m.bp)

    app.before_request(csrf_protect)

    @app.teardown_appcontext
    def _cleanup(_exc):
        extensions.remove_session()

    @app.after_request
    def _headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; img-src 'self' data:; media-src 'self' blob:; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        if request.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/meta")
    def meta():
        return jsonify(disclaimer=DISCLAIMER, helplines=HELPLINES, ai=app.extensions["ai"].status())

    @app.get("/healthz")
    def health():
        return jsonify(status="ok")

    @app.errorhandler(404)
    def nf(_e):
        return (jsonify(error="Not found."), 404) if request.path.startswith("/api/") else (render_template("index.html"), 200)

    @app.errorhandler(413)
    def too_big(_e):
        return jsonify(error="That upload is too large."), 413

    @app.errorhandler(405)
    def bad_method(_e):
        return jsonify(error="Method not allowed."), 405

    @app.errorhandler(Exception)
    def unhandled(e):
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException):
            return jsonify(error=e.description), e.code
        app.logger.exception("Unhandled error")
        return jsonify(error="Something went wrong on our side. Please try again."), 500

    return app


class _CfgView:
    """Attribute-style read access to the Flask config (what AIService expects)."""
    def __init__(self, cfg):
        self._c = cfg

    def __getattr__(self, name):
        try:
            return self._c[name]
        except KeyError:
            raise AttributeError(name)
