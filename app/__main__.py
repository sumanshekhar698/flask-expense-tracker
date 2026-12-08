"""Allow `python -m app` after the package is installed (e.g. from a wheel)."""

import os

from app import create_app


def main() -> None:
    """Run the Flask development server."""
    app = create_app()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    main()
