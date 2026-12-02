"""Shared API error response helpers."""


def validation_error(errors: dict):
    return {"error": "Validation failed", "details": errors}, 400
