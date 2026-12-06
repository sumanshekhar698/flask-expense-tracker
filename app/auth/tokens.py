"""Create and verify JWT access tokens."""
import datetime as dt

import jwt
from flask import current_app

ALGORITHM = "HS256"


def create_token(user_id: int) -> str:
    now = dt.datetime.now(dt.UTC)
    payload = {
        "sub": str(user_id),                   # PyJWT expects the subject to be a string
        "iat": now,
        "exp": now + dt.timedelta(minutes=current_app.config["JWT_EXPIRES_MINUTES"]),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm=ALGORITHM)


def decode_token(token: str) -> int:
    """Return the user id inside a valid token. Raises jwt.InvalidTokenError if it isn't valid."""
    payload = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=[ALGORITHM])
    return int(payload["sub"])