"""Configuration, read from environment variables (never hard-code secrets)."""

import os
from typing import ClassVar

from sqlalchemy.pool import StaticPool


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///expenses.db")
    JWT_EXPIRES_MINUTES = int(os.environ.get("JWT_EXPIRES_MINUTES", "60"))


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key-that-is-long-enough-for-hs256"
    # In-memory DB for pytest (never touches expenses.db).
    # Default :memory: = a NEW empty DB per connection, so create_all() tables
    # would vanish on the next request. StaticPool reuses ONE connection → one DB.
    # check_same_thread=False: Flask/test client may use that connection off the
    # creating thread (SQLite otherwise raises).
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS: ClassVar[dict] = {
        "connect_args": {"check_same_thread": False},
        "poolclass": StaticPool,
    }
