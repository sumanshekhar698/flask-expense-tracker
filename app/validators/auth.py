"""Auth request body validation (/register, /login)."""
from email_validator import EmailNotValidError, validate_email
from zxcvbn import zxcvbn

MIN_PASSWORD_LEN = 8
MAX_PASSWORD_LEN = 72  # bcrypt-friendly; hash column (String(255)) stores the hash, not this
MIN_STRENGTH_SCORE = 3  # zxcvbn: 0=too guessable … 4=very strong


def validate_credentials(data, *, check_strength: bool = False) -> tuple[dict, dict]:
    """Validate /auth/register and /auth/login bodies.

    Use check_strength=True on signup so weak passwords are rejected.
    Login only checks that email/password are present and sized correctly.
    """
    if not isinstance(data, dict):
        return {}, {"body": "Request body must be a JSON object"}
    clean, errors = {}, {}

    email = data.get("email")
    if not isinstance(email, str) or not email.strip():
        errors["email"] = "must be a valid email address"
    else:
        try:
            # check_deliverability=False → format only, no DNS lookup
            result = validate_email(email.strip(), check_deliverability=False)
            clean["email"] = result.normalized
        except EmailNotValidError:
            errors["email"] = "must be a valid email address"

    password = data.get("password")
    if not isinstance(password, str):
        errors["password"] = f"must be between {MIN_PASSWORD_LEN} and {MAX_PASSWORD_LEN} characters"
    elif not (MIN_PASSWORD_LEN <= len(password) <= MAX_PASSWORD_LEN):
        errors["password"] = f"must be between {MIN_PASSWORD_LEN} and {MAX_PASSWORD_LEN} characters"
    elif check_strength:
        strength = zxcvbn(password, user_inputs=[clean.get("email", "")])
        if strength["score"] < MIN_STRENGTH_SCORE:
            warning = (strength.get("feedback") or {}).get("warning") or "password is too weak"
            suggestions = (strength.get("feedback") or {}).get("suggestions") or []
            hint = "; ".join(s for s in suggestions if s)
            errors["password"] = f"{warning}" + (f" ({hint})" if hint else "")
        else:
            clean["password"] = password
    else:
        clean["password"] = password

    return clean, errors
