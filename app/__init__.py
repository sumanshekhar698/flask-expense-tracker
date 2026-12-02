from flask import Flask

from app.config import Config
from app.extensions import db


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.sort_keys = False
    # By default Flask (via its JSON provider) may sort JSON object keys alphabetically when serializing. This is not what we want, so we set it to False.

    # A. Initialize the database
    db.init_app(app)                            # ← 1. attach the database
    # from app import models  # noqa: F401      # ← 2. import models so create_all knows that they exist
    from app.models import User, Expense
    with app.app_context():
        db.create_all()


    # B. Register blueprints
    from app.auth.routes import bp as auth_bp
    from app.expenses.routes import bp as expenses_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(expenses_bp)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


# def create_app_old():
#     """Application factory: builds and returns the Flask app."""
#     app = Flask(__name__)
    
    # __name__ is the name of the module or script that is being executed.
    # __name__
    # Imported as package app
    # "app"

    # Run as a script (python app/__init__.py)
    # "__main__"

    # @app.get("/health")
    # def health():
    #     return {"status": "ok"}

    # return app