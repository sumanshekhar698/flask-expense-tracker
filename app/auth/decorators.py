"""@login_required: protects a route and sets g.user to the logged-in user."""

from functools import wraps

import jwt
from flask import abort, current_app, g, request

from app.auth.tokens import decode_token
from app.extensions import db
from app.models import User


def login_required(view):
    @wraps(view)  # keeps the view's name, so Flask endpoints don't clash
    # Flask often calls route functions views (same idea as “view function” in the docs).
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme != "Bearer" or not token:
            abort(
                401,
                description="Missing or invalid Authorization header (use: Bearer <token>)",
            )
        try:
            user_id = decode_token(token)
        except jwt.ExpiredSignatureError as e:
            current_app.logger.warning("Token has expired: %r", e)
            abort(401, description="Token has expired. Please log in again.")
        except (jwt.InvalidTokenError, ValueError, KeyError) as e:
            current_app.logger.warning("Invalid token: %r", e, exc_info=True)
            abort(401, description="Invalid token")
        user = db.session.get(User, user_id)
        if user is None:
            abort(401, description="User no longer exists")
        g.user = user
        return view(*args, **kwargs)

    return wrapper
