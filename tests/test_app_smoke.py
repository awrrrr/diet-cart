"""Render each Streamlit page headlessly (no LLM calls happen on load) and check for exceptions."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app"


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    import shutil
    from core import store
    (tmp_path / "profiles").mkdir()
    shutil.copy(store.DATA_DIR / "profiles" / "demo.json", tmp_path / "profiles" / "demo.json")
    monkeypatch.setattr(store, "DATA_DIR", tmp_path)


@pytest.mark.parametrize("page", ["pages/1_Profile.py", "pages/2_Plan.py"])
def test_page_renders(page):
    at = AppTest.from_file(str(APP / page), default_timeout=30).run()
    assert not at.exception, at.exception
