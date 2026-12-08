from flask import Flask

from app.config import Config
from app.extensions import db


def create_app(config_class=Config) -> Flask:
    """Application factory: build and return the Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.sort_keys = False

    _init_database(app)
    _register_blueprints(app)
    _register_health(app)

    from app.errors import register_error_handlers
    from app.middleware import register_middleware

    register_middleware(app)
    register_error_handlers(app)

    return app


def _init_database(app: Flask) -> None:
    """Attach SQLAlchemy and create missing tables."""
    db.init_app(app)
    from app.models import Expense, User  # noqa: F401 — register models on metadata

    with app.app_context():
        db.create_all()


def _register_blueprints(app: Flask) -> None:
    """Register blueprints."""
    from app.auth.routes import bp as auth_bp
    from app.expenses.routes import bp as expenses_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(expenses_bp)


def _register_health(app: Flask) -> None:
    """Register health check endpoint (app + database)."""
    from sqlalchemy import text

    @app.get("/health")
    def health():
        try:
            sqlite_version = db.session.execute(text("SELECT sqlite_version()")).scalar()
            app.logger.info("health db check: sqlite_version -> %s", sqlite_version)
        except Exception:
            app.logger.exception("health db check failed")
            return {"status": "degraded", "database": "error"}, 503

        return {
            "status": "ok",
            "database": "ok",
            "sqlite_version": sqlite_version,
        }


# def _register_health(app: Flask) -> None:
# """Register health check endpoint."""
# @app.get("/health")
# def health():
#     return {"status": "ok"}
