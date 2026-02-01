from __future__ import annotations

import os

from dash import Dash

from .callbacks import register_callbacks
from .layout import create_layout


def create_app() -> Dash:
    app = Dash(__name__, suppress_callback_exceptions=True)
    app.title = "PayTimeline"
    app.layout = create_layout()
    register_callbacks(app)
    return app


def main() -> None:
    app = create_app()
    host = os.getenv("PAYTIMELINE_DASH_HOST", "127.0.0.1")
    port = int(os.getenv("PAYTIMELINE_DASH_PORT", "8050"))
    url = f"http://{host}:{port}"
    print(f"PayTimeline Dash running at {url}")
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
