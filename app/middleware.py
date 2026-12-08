"""Middleware: code that runs before and after EVERY request."""

import time
import uuid

from flask import current_app, g, request


def register_middleware(app):
    @app.before_request
    def start_request():
        # g: per-request storage (not app-wide config)
        # g is a special object that Flask uses to store data during the request.
        # It's different from app.config: g is request-specific, app.config is app-wide.
        g.start_time = time.perf_counter()
        # Prefer client X-Request-ID; otherwise generate UUID v7 (time-sortable, full id — no truncation)
        g.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid7())
        # current_app.logger.info("Started request %s", g.request_id)

    @app.after_request
    def finish_request(response):
        # Timing math is just: (now - start) * 1000 → milliseconds.
        # g.get(..., default) is defensive: if before_request never set start_time,
        # use "now" as start so elapsed ≈ 0 instead of AttributeError.
        elapsed_ms = (time.perf_counter() - g.get("start_time", time.perf_counter())) * 1000
        request_id = g.get("request_id", "-")
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-ms"] = f"{elapsed_ms:.1f}"
        current_app.logger.info(
            "%s %s %s -> %s (%.1f ms)",
            request_id,
            request.method,
            request.path,
            response.status_code,
            elapsed_ms,
        )
        return response
