"""Start the dashboard: `uv run python -m shopping_agent.web`."""

import os
import sys

from shopping_agent.config import MissingSettingError, load_settings

# Only this computer can reach the dashboard.
HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def get_port() -> int:
    """Port from DASHBOARD_PORT; missing or invalid gives 8000."""
    try:
        port = int(os.environ.get("DASHBOARD_PORT", "").strip())
    except ValueError:
        return DEFAULT_PORT
    return port if 1 <= port <= 65535 else DEFAULT_PORT


def main() -> None:
    import uvicorn

    from shopping_agent.web.app import create_app

    try:
        settings = load_settings()
    except MissingSettingError as exc:
        print(f"Missing setting: {exc.name}. Add it to your .env file (see .env.example).")
        sys.exit(1)
    app = create_app(settings)
    port = get_port()
    print(f"Dashboard running at http://{HOST}:{port} (press Ctrl+C to stop)")
    uvicorn.run(app, host=HOST, port=port)


if __name__ == "__main__":
    main()
