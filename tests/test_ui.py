import pytest

pytest.importorskip("streamlit")
pytest.importorskip("matplotlib")
from pathlib import Path  # noqa: E402

from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py")


def test_streamlit_app_runs_without_exception():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("normal" in m.value for m in at.metric)


def test_streamlit_app_handles_invalid_input():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.number_input[0].set_value(7.0).run()  # pH valid but inconsistent with PaCO2/HCO3
    assert not at.exception
