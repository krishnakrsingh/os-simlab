"""Headless AppTest smoke checks for every preset and invalid input."""

from pathlib import Path

import pytest

from ossim import PRESETS

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def _app():
    """Create and run the app with a generous timeout."""
    return AppTest.from_file(str(APP), default_timeout=30).run()


@pytest.mark.parametrize("preset", list(PRESETS))
def test_app_starts_for_every_preset(preset):
    """Every bundled preset renders without an exception or validation banner."""
    at = _app()
    assert not at.exception
    if preset != "sample":
        at.session_state["preset"] = preset
        at.run()
    assert not at.exception
    assert not at.error


def test_invalid_burst_shows_error_and_no_chart():
    """A zero burst is reported and no plotly chart is rendered."""
    at = _app()
    at.session_state["process_editor_0"] = {
        "edited_rows": {0: {"burst": 0}},
        "added_rows": [],
        "deleted_rows": [],
    }
    at.run()
    assert at.error
    assert not at.get("plotly_chart")


def test_changing_quantum_does_not_raise():
    """Changing the shared quantum reruns cleanly."""
    at = _app()
    at.number_input[0].set_value(3).run()
    assert not at.exception


@pytest.mark.parametrize("key", ["sched_compare", "vm_compare", "int_compare"])
def test_compare_modes_do_not_raise(key):
    """Every compare-all branch renders without duplicate-key errors."""
    at = _app()
    at.session_state[key] = True
    at.run()
    assert not at.exception
