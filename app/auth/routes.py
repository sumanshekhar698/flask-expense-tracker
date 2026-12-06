"""Auth blueprint (Phase 1 placeholder: real logic arrives in Phase 4)."""
from flask import Blueprint

bp = Blueprint("auth", __name__, url_prefix="/auth")

"""Auth blueprint: /auth/register and /auth/login."""
from flask import Blueprint, abort, request
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.auth.tokens import create_token
from app.errors import validation_error
from app.extensions import db
from app.models import User
from app.validators import validate_credentials

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.post("/register")
def register():
    # clean, errors = validate_credentials(request.get_json(silent=True))
    clean, errors = validate_credentials(request.get_json(silent=True), check_strength=True)
    if errors:
        return validation_error(errors)
    if db.session.execute(db.select(User).filter_by(email=clean["email"])).scalar_one_or_none():
        abort(409, description="An account with this email already exists")

    user = User(email=clean["email"], password_hash=generate_password_hash(clean["password"]))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:                         # two requests with the same email at the same time
        db.session.rollback()
        abort(409, description="An account with this email already exists")
    return user.to_dict(), 201


@bp.post("/login")
def login():
    clean, errors = validate_credentials(request.get_json(silent=True))
    if errors:
        return validation_error(errors)
    user = db.session.execute(db.select(User).filter_by(email=clean["email"])).scalar_one_or_none()
    if user is None or not check_password_hash(user.password_hash, clean["password"]):
        abort(401, description="Invalid email or password")   # same message: don't reveal which was wrong
    return {"access_token": create_token(user.id), "token_type": "Bearer"}, 200