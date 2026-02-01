from __future__ import annotations

import pytest

pytest.importorskip("dash.testing.application_runners")

from paytimeline_dash.app import create_app


def test_dash_app_renders(dash_duo) -> None:
    app = create_app()
    dash_duo.start_server(app)
    button = dash_duo.find_element("#calculate-button")
    assert button.text == "Рассчитать"
