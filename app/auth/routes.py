"""Auth blueprint (Phase 1 placeholder: real logic arrives in Phase 4)."""
from flask import Blueprint

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.post("/register")
def register():
    return {"message": "Coming in Phase 4"}, 501


@bp.post("/login")
def login():
    return {"message": "Coming in Phase 4"}, 501