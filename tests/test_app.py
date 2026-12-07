"""Tests de bout en bout de l'interface avec streamlit.testing (Google Sheets simulé)."""
from pathlib import Path

import gspread
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from sunan import storage
from tests.test_storage import FakeSheet

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def clear_streamlit_caches():
    """Les caches Streamlit vivent dans le processus : on les vide pour isoler chaque test."""
    st.cache_resource.clear()
    st.cache_data.clear()
    yield
    st.cache_resource.clear()
    st.cache_data.clear()


@pytest.fixture
def fake_sheet(monkeypatch):
    sheet = FakeSheet([
        storage.BASE_COLUMNS,
        ["سيدي ", "2026-01-01", "40", "30", "50", "x"],
        ["autre", "2026-01-02", "60", "30", "50", "x"],
    ])
    opened = {"count": 0}

    class Client:
        def open_by_key(self, key):
            opened["count"] += 1
            return type("Spreadsheet", (), {"sheet1": sheet})()

    monkeypatch.setattr(gspread, "service_account_from_dict", lambda info: Client())
    sheet.opened = opened
    return sheet


def _app(with_secrets=True):
    at = AppTest.from_file(APP, default_timeout=30)
    if with_secrets:
        at.secrets["service_account"] = {"private_key": "a\\nb", "client_email": "x@example.com"}
    return at


def _click(at, text):
    [b for b in at.button if text in b.label][0].click().run()


def test_without_secrets_shows_errors_instead_of_crashing():
    at = _app(with_secrets=False).run()
    assert not at.exception
    assert any("تعذّر تحميل السجل" in e.value for e in at.error)
    at.sidebar.text_input[0].set_value("سيدي").run()
    _click(at, "تحليل")
    _click(at, "حفظ")
    assert not at.exception
    assert any("لم يتم الحفظ" in e.value for e in at.error)


def test_analyse_save_and_history(fake_sheet):
    at = _app().run()
    assert not at.exception
    at.sidebar.text_input[0].set_value("سيدي").run()
    _click(at, "تحليل")
    assert not at.exception
    assert [m.value for m in at.metric] == ["96h", "13 كتاب", "6 ختمة"]

    _click(at, "حفظ")
    assert not at.exception and not at.error
    assert any("تم التوثيق" in s.value for s in at.success)
    assert fake_sheet.rows[0] == storage.ALL_COLUMNS
    assert fake_sheet.rows[-1][0] == "سيدي" and len(fake_sheet.rows[-1]) == len(storage.ALL_COLUMNS)
    assert fake_sheet.opened["count"] == 1  # connexion mise en cache

    # 3 jauges + radar + historique
    assert len(at.get("plotly_chart")) == 5


def test_empty_name_and_default_name_are_refused(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("   ").run()
    _click(at, "تحليل")
    assert any("اسم مستخدم صالح" in e.value for e in at.error)

    at.sidebar.text_input[0].set_value("مبادر").run()
    _click(at, "تحليل")
    _click(at, "حفظ")
    assert any("اسم مستخدم حقيقي" in e.value for e in at.error)
    assert len(fake_sheet.rows) == 3  # rien n'a été ajouté
