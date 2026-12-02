"""Smoke test: every page of the app renders without an exception. Run: python -m pytest -q"""
import os

import pytest
from streamlit.testing.v1 import AppTest

ROOT = os.path.dirname(os.path.dirname(__file__))
PAGES = ["Alerts", "Claim library", "Screen new claims", "Drift check", "Listing check",
         "Influencer kit", "Guideline re-scan", "Competitor watch", "Accuracy"]


@pytest.fixture(autouse=True)
def in_root(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    monkeypatch.setenv("CLAIMCHECK_DB", str(tmp_path / "app.db"))


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page):
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60).run()
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception, at.exception


def test_drift_page_flags_drift():
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60).run()
    at.sidebar.radio[0].set_value("Drift check").run()
    at.text_area[0].input("Recommended by all dentists\nKills 99.9% germs").run()
    at.button[0].click().run()
    assert not at.exception
    assert len(at.error) >= 2


def test_legal_can_approve_from_library():
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60).run()
    at.sidebar.selectbox[0].set_value("legal").run()
    at.sidebar.radio[0].set_value("Claim library").run()
    assert not at.exception


def test_each_visitor_gets_a_private_demo(monkeypatch):
    """On the public demo, one visitor's changes must not show up for the next visitor."""
    monkeypatch.delenv("CLAIMCHECK_DB", raising=False)
    a = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60).run()
    a.sidebar.radio[0].set_value("Screen new claims").run()
    a.text_area[0].input("Visitor A test claim").run()
    a.button[0].click().run()
    b = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60).run()
    b.sidebar.radio[0].set_value("Claim library").run()
    assert not a.exception and not b.exception
    texts = " ".join(str(df.value) for df in b.dataframe)
    assert "Visitor A test claim" not in texts
