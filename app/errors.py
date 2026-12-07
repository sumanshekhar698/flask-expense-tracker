"""Shared API error response helpers."""
"""Global error handlers: every error becomes JSON, never an HTML page or a stack trace."""
from flask import current_app
from werkzeug.exceptions import HTTPException



def validation_error(errors: dict):
    return {"error": "Validation failed", "details": errors}, 400


def register_error_handlers(app):
    @app.errorhandler(HTTPException)
    # HTTPException is the parent class of every Werkzeug HTTP error (NotFound, Unauthorized, MethodNotAllowed…),
    #  so one handler covers them all. e.name is "Not Found"; e.description is our message from abort(404, description=...).
    def handle_http_error(e):
        # 400, 401, 403, 404, 405, 409 … raised with abort(code, description="...")
        return {"error": e.name, "message": e.description}, e.code

    # Exception catches everything else (real bugs). logger.exception() 
    # writes the full traceback to the server log; the client only sees a generic message.
    @app.errorhandler(Exception)
    def handle_unexpected_error(e):
        # A bug or crash: log the full details on the server, show a safe message to the client
        current_app.logger.exception("Unhandled error %r", e)
        return {"error": "Internal Server Error", "message": "Something went wrong. Please try again."}, 500