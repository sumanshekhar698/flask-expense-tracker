# from flask import Flask

# from app.config import Config
# from app.extensions import db


# def create_app(config_class=Config) -> Flask:
#     """Application factory: build and return the Flask app."""
#     app = Flask(__name__)
#     app.config.from_object(config_class)
#     app.json.sort_keys = False

#     # Database
#     db.init_app(app)
#     from app.models import Expense, User  # noqa: F401 — register models on metadata

#     with app.app_context():
#         db.create_all()

#     # Blueprints
#     from app.auth.routes import bp as auth_bp
#     from app.expenses.routes import bp as expenses_bp

#     app.register_blueprint(auth_bp)
#     app.register_blueprint(expenses_bp)

#     @app.get("/health")
#     def health():
#         return {"status": "ok"}

#     return app
