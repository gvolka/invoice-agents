import pytest
from streamlit.testing.v1 import AppTest

from invoice_agents.settings import ROOT


@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setenv("INVOICE_AGENTS_DATA", str(tmp_path))

    def open_page(demo):
        monkeypatch.setenv("INVOICE_AGENTS_DEMO", "1" if demo else "0")
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        assert not app.exception
        return app

    return open_page


def button(app, label):
    return next(b for b in app.button if b.label == label)


def test_demo_review(page):
    app = page(demo=True)
    assert app.selectbox[0].label == "17 waiting"
    button(app, "Approve").click().run()
    assert app.error[0].value == "Enter your name."
    app.text_input(key="reviewer").input("Ana")
    next(t for t in app.text_input if t.label == "Reason").input("Vendor will send a new one")
    button(app, "Reject").click().run()
    assert not app.exception
    assert app.success[0].value == "invoices/inv-004.pdf rejected."
    assert app.selectbox[0].label == "16 waiting"


def test_opens_without_a_key(page):
    app = page(demo=False)
    assert "Nothing is waiting" in app.info[0].value
    assert "No API key" in app.warning[0].value
