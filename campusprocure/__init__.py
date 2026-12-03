"""CampusProcure application factory."""
import os

from flask import Flask, g, jsonify, render_template, session

from .config import Config
from .models import (db, User, Department, STATUS_CLASSES, ROLE_LABELS)
from .seed import seed_all, seed_demo
from .utils import indian_group, inr


def create_app(overrides=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    os.makedirs(app.instance_path, exist_ok=True)

    if overrides:
        app.config.update(overrides)

    # Behind Render, Railway, Fly or a reverse proxy, trust one X-Forwarded-* hop
    # so that redirects and cookies use the public https address.
    if os.environ.get("BEHIND_PROXY", "1" if os.environ.get("RENDER") else "0") == "1":
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = (
            "sqlite:///" + os.path.join(app.instance_path, "campus.db")
        )

    db.init_app(app)

    from .views import auth, main, requisitions, vendors, orders, desk
    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(requisitions.bp)
    app.register_blueprint(vendors.bp)
    app.register_blueprint(orders.bp)
    app.register_blueprint(desk.bp)

    register_helpers(app)

    @app.before_request
    def load_current_user():
        uid = session.get("uid")
        g.user = db.session.get(User, uid) if uid else None

    @app.route("/healthz")
    def healthz():
        """Health probe for the hosting platform."""
        try:
            db.session.execute(db.text("SELECT 1"))
            return jsonify(status="ok"), 200
        except Exception:
            return jsonify(status="database unreachable"), 503

    with app.app_context():
        _prepare_database(app)
        if app.config.get("SEED_DEMO", True):
            seed_all()
            if app.config.get("SEED_SAMPLE"):
                seed_demo()

    return app


def _prepare_database(app):
    """Create the schema, waiting for a managed database to accept connections."""
    import time

    last_error = None
    for attempt in range(10):
        try:
            db.create_all()
            return
        except Exception as error:          # database still starting up
            last_error = error
            time.sleep(2)
    raise RuntimeError("could not create the schema: %s" % last_error)




def register_helpers(app):
    @app.template_filter("money")
    def money(value):
        if value is None:
            return "\u2014"
        return inr(value)

    @app.template_filter("lakh")
    def lakh(value):
        if value is None:
            return "\u2014"
        return "\u20b9 %.2fL" % (float(value) / 100000.0)

    @app.template_filter("short_date")
    def short_date(value):
        return value.strftime("%d %b %Y") if value else "\u2014"

    @app.context_processor
    def inject_globals():
        return {
            "STATUS_CLASSES": STATUS_CLASSES,
            "ROLE_LABELS": ROLE_LABELS,
        }

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    @app.cli.command("demo-data")
    def demo_data():
        """Add sample requisitions, quotations and an order."""
        from .seed import seed_demo
        seed_demo()
        print("Demo data added.")
