"""Tests de bout en bout de l'interface avec streamlit.testing (Google Sheets simulé)."""
import re
from datetime import date, timedelta
from pathlib import Path

import gspread
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from sunan import auth, i18n, storage
from sunan.scoring import DAILY_SUNNA_BONUS, daily_sunna_for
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
    assert [m.value for m in at.main.metric] == ["96h", "13 كتاب", "6 ختمة"]
    # Dernière mesure de « سيدي » trop ancienne : seule celle d'aujourd'hui compte
    assert at.sidebar.metric[0].value == "\u20661.4 / 10\u2069"
    # Une explication sous chacune des 3 jauges
    assert sum("لماذا هذه النتيجة" in e.label for e in at.expander) == 3

    _click(at, "حفظ")
    assert not at.exception and not at.error
    assert any("تم التوثيق" in s.value for s in at.success)
    assert fake_sheet.rows[0] == storage.ALL_COLUMNS
    saved = dict(zip(storage.ALL_COLUMNS, fake_sheet.rows[-1]))
    assert saved["Name"] == "سيدي" and len(fake_sheet.rows[-1]) == len(storage.ALL_COLUMNS)
    assert saved["Formula_Version"] == "4"
    assert saved["daily_sunna"] == daily_sunna_for().id and saved["daily_done"] == "False"
    assert saved["days_recorded"] == "2"  # 2026-01-01 + aujourd'hui
    assert saved["accumulation"] == "1.4"  # valeur mesurée, enregistrée avec la mesure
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


def test_accumulation_is_measured_from_recent_saves(fake_sheet):
    today = date.today()
    for days_ago in (1, 2):
        d = (today - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        fake_sheet.rows.append(["سيدي", d, "50", "50", "50", "x"])
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    assert not at.exception
    # Hier, avant-hier et aujourd'hui : 3 jours consécutifs, 3 jours sur 7 -> 10 * 3/7
    assert at.sidebar.metric[0].value == "\u20664.3 / 10\u2069"
    assert any("3 يوم متتالٍ" in c.value for c in at.sidebar.caption)
    _click(at, "تحليل")
    assert not at.exception
    assert at.session_state["res"]["inputs"].accumulation == 4.3


def test_user_whose_saved_dates_are_all_invalid_does_not_crash(fake_sheet):
    fake_sheet.rows.append(["sans-date", "pas une date", "50", "50", "50", "x"])
    at = _app().run()
    at.sidebar.text_input[0].set_value("sans-date").run()
    assert not at.exception
    assert any("لا توجد بيانات تاريخية" in i.value for i in at.info)


def test_new_user_is_not_diagnosed_with_time_waste(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("جديد").run()
    assert any("بداية الطريق (اليوم 1 من 3)" in c.value for c in at.sidebar.caption)
    _click(at, "تحليل")
    assert not at.exception
    assert at.session_state["res"]["inputs"].days_recorded == 1
    assert at.session_state["res"]["scores"].diag != "🌪️ الهدر الزمني"


def test_established_user_after_a_break_is_still_diagnosed(fake_sheet):
    for day in ("2026-01-02", "2026-01-03", "2026-01-04"):
        fake_sheet.rows.append(["قديم", day, "50", "50", "50", "x"])
    at = _app().run()
    at.sidebar.text_input[0].set_value("قديم").run()
    _click(at, "تحليل")
    assert not at.exception
    assert at.session_state["res"]["inputs"].days_recorded == 4
    assert at.session_state["res"]["scores"].diag == "🌪️ الهدر الزمني"


def test_daily_sunna_shown_checked_and_counted(fake_sheet):
    sunna = daily_sunna_for()
    yesterday = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
    row = dict.fromkeys(storage.ALL_COLUMNS, "")
    row.update(Name="سيدي", Date=yesterday, Score_Eff="50", Score_Def="50", Score_Coh="50", Diagnosis="x", daily_done="True")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    fake_sheet.rows.append([row[c] for c in storage.ALL_COLUMNS])

    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    # st.info transforme l'emoji de tête en icône : on compare le texte qui suit
    assert any(sunna.text.split(" ", 1)[1] in m.value and "sunna-card" in m.value for m in at.sidebar.markdown)
    assert any("🏅 1/7" in c.value for c in at.sidebar.caption)   # défi d'hier compté

    _click(at, "تحليل")
    before = at.session_state["res"]["scores"]
    at.sidebar.checkbox[0].check().run()
    assert any("🏅 2/7" in c.value for c in at.sidebar.caption)
    _click(at, "تحليل")
    assert not at.exception
    after = at.session_state["res"]["scores"]
    target = {"eff": "eff", "def_s": "def_s", "coh": "coh"}[sunna.indicator]
    assert getattr(after, target) == min(getattr(before, target) + DAILY_SUNNA_BONUS, 100)

    _click(at, "حفظ")
    saved = dict(zip(storage.ALL_COLUMNS, fake_sheet.rows[-1]))
    assert saved["daily_sunna"] == sunna.id and saved["daily_done"] == "True"


def test_analysis_from_a_previous_day_must_be_redone_before_saving(fake_sheet):
    """Analyse avant minuit, sauvegarde après : la sunna d'hier ne doit pas être enregistrée pour aujourd'hui."""
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    at.sidebar.checkbox[0].check().run()
    _click(at, "تحليل")
    res = at.session_state["res"]
    res["date"] = date.today() - timedelta(days=1)   # l'analyse date d'hier
    at.session_state["res"] = res
    rows_before = len(fake_sheet.rows)
    _click(at, "حفظ")
    assert not at.exception
    assert len(fake_sheet.rows) == rows_before          # rien n'a été enregistré
    assert any("أعد التحليل" in e.value for e in at.error)


def _group_row(name, day, group, eff="50"):
    row = dict.fromkeys(storage.ALL_COLUMNS, "")
    row.update(Name=name, Date=day, Score_Eff=eff, Score_Def=eff, Score_Coh=eff, Diagnosis="x", Group=group)
    return [row[c] for c in storage.ALL_COLUMNS]


def test_join_a_group_by_saving_then_see_it(fake_sheet):
    today = date.today().strftime("%Y-%m-%d")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    fake_sheet.rows.append(_group_row("علي", today, "nour", "70"))

    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    group_box = [t for t in at.sidebar.text_input if "المجموعة" in t.label][0]
    assert group_box.value == ""
    group_box.set_value(" NOUR ").run()
    assert not at.exception
    assert any("ستنضمّ إلى « nour »" in i.value for i in at.info)
    assert any("الأعضاء" == m.label and m.value == "1" for m in at.main.metric)

    _click(at, "تحليل")
    _click(at, "حفظ")
    assert not at.exception
    assert dict(zip(storage.ALL_COLUMNS, fake_sheet.rows[-1]))["Group"] == "nour"

    at.run()   # l'historique est relu après la sauvegarde
    assert any(m.label == "الأعضاء" and m.value == "2" for m in at.main.metric)
    assert any(m.label == "حاضرون اليوم" and m.value == "\u20662/2\u2069" for m in at.main.metric)
    assert not any("ستنضمّ" in i.value for i in at.info)
    # 2 membres : pas de moyennes de scores
    assert any("3 أعضاء على الأقل" in c.value for c in at.main.caption)


def test_saved_group_is_not_prefilled_and_averages_shown(fake_sheet):
    today = date.today().strftime("%Y-%m-%d")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    for name, eff in (("علي", "40"), ("سيدي", "60"), ("مريم", "80")):
        fake_sheet.rows.append(_group_row(name, today, "nour", eff))

    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    group_box = [t for t in at.sidebar.text_input if "المجموعة" in t.label][0]
    # Le nom n'est pas vérifié : le groupe enregistré ne doit pas être révélé
    assert group_box.value == ""
    assert not any(m.label == "الأعضاء" for m in at.main.metric)
    group_box.set_value("nour").run()
    labels = {m.label: m.value for m in at.main.metric}
    assert labels["الأعضاء"] == "3" and labels["الفعالية"] == "57%"  # سيدي : (40 + 60) / 2 avec sa mesure du 2026-01-01
    # Jeu entier : علي 40, سيدي 50, مريم 80, autre 60 -> 57.5 ; groupe 56.7 -> écart -1
    eff = [m for m in at.main.metric if m.label == "الفعالية"][-1]   # (le premier : bilan du mois)
    assert eff.delta == "-1"


def test_new_group_code_is_announced(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    [t for t in at.sidebar.text_input if "المجموعة" in t.label][0].set_value("جديدة").run()
    assert not at.exception
    assert any("جديدة: ستُنشأ" in i.value for i in at.info)


AUTH_SECRETS = {
    "client_id": "id", "client_secret": "secret", "cookie_secret": "cookie",
    "redirect_uri": "http://localhost:8501/oauth2callback",
    "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration",
}


def _auth_app(monkeypatch, email=None):
    from sunan import auth
    account = auth.Account(auth.account_id(email), "Ali", email) if email else None
    monkeypatch.setattr(auth, "current_account", lambda: account)
    at = _app()
    at.secrets["auth"] = AUTH_SECRETS
    return at


def _owned_row(name, day, account, group="", eff="50"):
    row = dict.fromkeys(storage.ALL_COLUMNS, "")
    row.update(Name=name, Date=day, Score_Eff=eff, Score_Def=eff, Score_Coh=eff, Diagnosis="x",
               Group=group, Account=account)
    return [row[c] for c in storage.ALL_COLUMNS]


def test_without_auth_secrets_there_is_no_login_button(fake_sheet):
    at = _app().run()
    assert not at.exception
    assert not any("Google" in b.label for b in at.sidebar.button)


def test_login_button_shown_when_auth_is_configured(fake_sheet, monkeypatch):
    at = _auth_app(monkeypatch).run()
    assert not at.exception
    assert any("الدخول بحساب Google" in b.label for b in at.sidebar.button)


def test_logged_in_user_saves_with_account_and_gets_name_and_group_back(fake_sheet, monkeypatch):
    from sunan import auth
    fake_sheet.rows[0] = storage.ALL_COLUMNS   # en-tête à jour (sinon la sauvegarde le complète et le cache relit)
    at = _auth_app(monkeypatch, "ali@example.com").run()
    assert any("ali@example.com" in c.value for c in at.sidebar.caption)
    at.sidebar.text_input[0].set_value("علي").run()
    assert any("سيُحجز هذا الاسم" in c.value for c in at.sidebar.caption)
    [t for t in at.sidebar.text_input if "المجموعة" in t.label][0].set_value("nour").run()
    _click(at, "تحليل")
    _click(at, "حفظ")
    assert not at.exception and any("تم التوثيق" in s.value for s in at.success)
    saved = dict(zip(storage.ALL_COLUMNS, fake_sheet.rows[-1]))
    assert saved["Account"] == auth.account_id("ali@example.com") and "@" not in "".join(fake_sheet.rows[-1])

    # Nouvelle visite, toujours connecté : nom et groupe repris du compte,
    # grâce au cache partagé (la mesure y a été ajoutée sans relire la feuille)
    def no_read():
        raise AssertionError("la feuille ne doit pas être relue après une sauvegarde")
    monkeypatch.setattr(fake_sheet, "get_all_values", no_read)
    at2 = _auth_app(monkeypatch, "ali@example.com").run()
    assert not at2.exception
    assert at2.sidebar.text_input[0].value == "علي"
    assert [t for t in at2.sidebar.text_input if "المجموعة" in t.label][0].value == "nour"


def test_name_owned_by_an_account_is_locked_for_others(fake_sheet, monkeypatch):
    from sunan import auth
    today = date.today().strftime("%Y-%m-%d")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    fake_sheet.rows.append(_owned_row("علي", today, auth.account_id("ali@example.com"), "nour"))

    for email in (None, "intrus@example.com"):
        at = _auth_app(monkeypatch, email).run()
        at.sidebar.text_input[0].set_value("علي").run()
        assert not at.exception
        assert any("هذا الاسم محمي" in w.value for w in at.sidebar.warning)
        assert any("سجل هذا الاسم محمي" in i.value for i in at.info)
        assert len(at.get("plotly_chart")) == 0          # pas d'historique affiché
        _click(at, "تحليل")
        rows_before = len(fake_sheet.rows)
        _click(at, "حفظ")
        assert len(fake_sheet.rows) == rows_before
        assert any("لم يتم الحفظ" in e.value for e in at.error)

    # Le propriétaire, lui, voit son historique
    at = _auth_app(monkeypatch, "ali@example.com").run()
    assert at.sidebar.text_input[0].value == "علي"
    assert not at.sidebar.warning
    assert not any("محمي" in i.value for i in at.info)


def test_save_is_refused_when_history_cannot_be_read(fake_sheet, monkeypatch):
    """Sans historique, la propriété d'un nom réservé ne peut pas être vérifiée : on n'écrit rien."""
    from sunan import auth
    today = date.today().strftime("%Y-%m-%d")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    fake_sheet.rows.append(_owned_row("علي", today, auth.account_id("ali@example.com")))

    def broken():
        raise RuntimeError("lecture impossible")
    monkeypatch.setattr(fake_sheet, "get_all_values", broken)

    at = _auth_app(monkeypatch).run()
    at.sidebar.text_input[0].set_value("علي").run()
    _click(at, "تحليل")
    rows_before = len(fake_sheet.rows)
    _click(at, "حفظ")
    assert not at.exception
    assert len(fake_sheet.rows) == rows_before
    assert any("للتحقق من الاسم" in e.value for e in at.error)


def test_pdf_report_button_after_analysis(fake_sheet):
    at = _app().run()
    assert not [b for b in at.get("download_button") if "PDF" in b.proto.label]
    at.sidebar.text_input[0].set_value("سيدي").run()
    _click(at, "تحليل")
    assert not at.exception
    buttons = [b for b in at.get("download_button") if "PDF" in b.proto.label]   # (+ le bouton CSV de l'historique)
    assert len(buttons) == 1


def test_new_service_account_key_reopens_the_connection(fake_sheet):
    """Changer la clé dans les secrets ouvre une nouvelle connexion, sans redémarrer le serveur."""
    at = _app()
    at.secrets["service_account"] = {"private_key": "a\\nb", "private_key_id": "old"}
    at.run()
    assert fake_sheet.opened["count"] == 1
    at.secrets["service_account"] = {"private_key": "c\\nd", "private_key_id": "new"}
    at.sidebar.text_input[0].set_value("سيدي").run()
    _click(at, "تحليل")
    _click(at, "حفظ")                      # l'écriture utilise la connexion de la nouvelle clé
    assert not at.exception and any("تم التوثيق" in m.value for m in at.success)
    assert fake_sheet.opened["count"] == 2


def test_failed_read_drops_the_cached_connection(fake_sheet, monkeypatch):
    """Une connexion qui n'arrive plus à lire (clé supprimée) n'est pas gardée en cache."""
    at = _app().run()
    assert fake_sheet.opened["count"] == 1
    rows = fake_sheet.get_all_values()

    def revoked():
        raise RuntimeError("invalid_grant: Invalid JWT Signature.")
    monkeypatch.setattr(fake_sheet, "get_all_values", revoked)
    st.cache_resource.clear()   # cache de l'historique expiré : il faut relire la feuille
    at.run()
    assert any("Invalid JWT" in e.value for e in at.error)
    opened_after_failure = fake_sheet.opened["count"]

    monkeypatch.setattr(fake_sheet, "get_all_values", lambda: rows)   # clé remplacée
    at.run()
    assert not at.exception and not any("Invalid JWT" in e.value for e in at.error)
    assert fake_sheet.opened["count"] == opened_after_failure + 1   # nouvelle connexion ouverte


def test_privacy_page_is_public_and_does_not_read_the_sheet(monkeypatch):
    def must_not_open(*a, **k):
        raise AssertionError("la page de confidentialité ne doit pas lire la feuille")
    monkeypatch.setattr(storage, "open_sheet", must_not_open)
    at = _app(with_secrets=False)
    at.query_params["page"] = "privacy"
    at.run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "الخصوصية وشروط الاستخدام" in text and "Privacy policy" in text
    assert not at.sidebar.text_input  # pas d'application derrière


def test_sidebar_links_to_privacy_page(fake_sheet, monkeypatch):
    monkeypatch.setattr(auth, "current_account", lambda: None)
    at = _app()
    at.secrets["auth"] = AUTH_SECRETS
    at.run()
    links = [c.value for c in at.sidebar.caption if "الخصوصية" in c.value]
    base = AUTH_SECRETS["redirect_uri"].removesuffix("/oauth2callback")
    assert links and f"({base}/?page=privacy)" in links[0]


def test_logged_in_user_deletes_all_their_data(fake_sheet, monkeypatch):
    from sunan import auth
    today = date.today().strftime("%Y-%m-%d")
    me = auth.account_id("ali@example.com")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    fake_sheet.rows += [_owned_row("علي", today, me, "nour"), _owned_row("مريم", today, "autre-compte")]
    fake_sheet.rows.append(["علي", "2026-01-01", "40", "30", "50", "x"])  # ancienne ligne anonyme du nom réservé

    at = _auth_app(monkeypatch, "ali@example.com").run()
    assert at.sidebar.text_input[0].value == "علي"
    button = [b for b in at.sidebar.button if "حذف كل بياناتي" in b.label][0]
    assert button.disabled                                 # confirmation obligatoire
    assert any("2 قياس" in c.value for c in at.sidebar.caption)
    [c for c in at.sidebar.checkbox if "الحذف نهائي" in c.label][0].check().run()
    _click(at, "حذف كل بياناتي")
    assert not at.exception
    assert any("حُذفت بياناتك (2 قياس)" in s.value for s in at.sidebar.success)
    assert [r[0] for r in fake_sheet.rows[1:]] == ["سيدي ", "autre", "مريم"]
    assert at.sidebar.text_input[0].value != "علي"           # le nom n'est plus repris
    assert any("لا توجد قياسات محفوظة لحسابك" in c.value for c in at.sidebar.caption)


def test_delete_panel_only_for_logged_in_users(fake_sheet, monkeypatch):
    at = _auth_app(monkeypatch).run()
    assert not [b for b in at.sidebar.button if "حذف" in b.label]
    assert not [e for e in at.sidebar.expander if "حذف بياناتي" in e.label]


def test_badges_shown_and_announced_when_saving_wins_one(fake_sheet):
    today = date.today()
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    for days_ago in (1, 2):
        fake_sheet.rows.append(_group_row("سيدي", (today - timedelta(days=days_ago)).strftime("%Y-%m-%d"), ""))
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    assert not at.exception
    assert any("احفظ قياسك اليوم لتنال: 🌱 بذرة الثبات" in c.value for c in at.sidebar.caption)
    assert any("شاراتي" in e.label and "0/8" in e.label for e in at.sidebar.expander)
    progress = [p.proto.text for p in at.sidebar.get("progress")]
    assert "🌱 بذرة الثبات: 2/3 يوماً متتالياً" in progress and "🧱 عشر لبنات: 3/10 يوماً" in progress  # + la mesure du 2026-01-01 de la fixture
    _click(at, "تحليل")
    _click(at, "حفظ")
    assert any("شارة جديدة: 🌱 بذرة الثبات" in m.value for m in at.success)

    at2 = _app().run()          # nouvelle visite : le badge est acquis
    at2.sidebar.text_input[0].set_value("سيدي").run()
    assert any("1/8" in e.label for e in at2.sidebar.expander)
    assert not any("احفظ قياسك اليوم لتنال" in c.value for c in at2.sidebar.caption)


def test_no_badge_hint_for_the_default_name(fake_sheet):
    at = _app().run()
    assert not any("احفظ قياسك اليوم لتنال" in c.value for c in at.sidebar.caption)


def test_group_weekly_challenge_progress_and_completion(fake_sheet):
    today = date.today()
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    for days_ago in range(1, 6):          # علي : 5 jours sur 7 -> objectif atteint
        fake_sheet.rows.append(_group_row("علي", (today - timedelta(days=days_ago)).strftime("%Y-%m-%d"), "nour"))
    fake_sheet.rows.append(_group_row("مريم", (today - timedelta(days=1)).strftime("%Y-%m-%d"), "nour"))

    at = _app().run()
    at.sidebar.text_input[0].set_value("علي").run()
    [t for t in at.sidebar.text_input if "المجموعة" in t.label][0].set_value("nour").run()
    assert not at.exception
    assert any("هدف المجموعة هذا الأسبوع" in m.value for m in at.main.markdown)
    progress = [p.proto.text for p in at.main.get("progress")]
    assert "⁦6/10⁩ يوماً · بلغه ⁦1/2⁩ من الأعضاء" in progress
    assert not any("بلغت المجموعة" in s.value for s in at.success)

    for days_ago in range(2, 6):          # مريم atteint aussi 5 jours
        fake_sheet.rows.append(_group_row("مريم", (today - timedelta(days=days_ago)).strftime("%Y-%m-%d"), "nour"))
    st.cache_resource.clear()
    at2 = _app().run()
    at2.sidebar.text_input[0].set_value("علي").run()
    [t for t in at2.sidebar.text_input if "المجموعة" in t.label][0].set_value("nour").run()
    assert any("بلغت المجموعة هدف الأسبوع" in s.value for s in at2.success)


def test_group_leader_sees_participation_dashboard_others_see_the_leader(fake_sheet, monkeypatch):
    from sunan import auth
    today = date.today()
    ali, omar = auth.account_id("ali@example.com"), auth.account_id("omar@example.com")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    fake_sheet.rows += [
        _owned_row("علي", (today - timedelta(days=2)).strftime("%Y-%m-%d"), ali, "nour"),
        _owned_row("عمر", (today - timedelta(days=1)).strftime("%Y-%m-%d"), omar, "nour"),
        _group_row("مريم", (today - timedelta(days=5)).strftime("%Y-%m-%d"), "nour"),
    ]

    at = _auth_app(monkeypatch, "ali@example.com").run()
    assert not at.exception
    assert any("لوحة مشرف المجموعة" in e.label for e in at.main.expander)
    assert any("مريم: منذ 5 يوماً" in m.value for m in at.main.markdown)
    goals = [d.value for d in at.main.dataframe if "الأسبوع" in d.value.columns]
    assert goals and len(goals[0]) == 4 and not any("Score" in c for c in goals[0].columns)
    assert not any("مشرف المجموعة:" in c.value for c in at.main.caption)
    assert [b for b in at.get("download_button") if "تقرير المجموعة" in b.proto.label]

    at2 = _auth_app(monkeypatch, "omar@example.com").run()
    assert not at2.exception
    assert not any("لوحة مشرف المجموعة" in e.label for e in at2.main.expander)
    assert any("👑 مشرف المجموعة: علي" in c.value for c in at2.main.caption)
    assert not any("مريم: منذ" in m.value for m in at2.main.markdown)
    assert not [b for b in at2.get("download_button") if "تقرير المجموعة" in b.proto.label]


def test_history_csv_download_button(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    assert not at.exception
    buttons = [b for b in at.get("download_button") if "تحميل سجلي" in b.proto.label]
    assert buttons and buttons[0].proto.label == "⬇️ تحميل سجلي (CSV)"


def test_no_csv_download_for_a_locked_name(fake_sheet, monkeypatch):
    from sunan import auth
    today = date.today().strftime("%Y-%m-%d")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    fake_sheet.rows.append(_owned_row("علي", today, auth.account_id("ali@example.com")))
    at = _auth_app(monkeypatch, "intrus@example.com").run()
    at.sidebar.text_input[0].set_value("علي").run()
    assert not [b for b in at.get("download_button") if "تحميل سجلي" in b.proto.label]


def _reminders(at):
    return [m.value for m in at.main.markdown if 'class="reminder' in m.value]


def test_reminder_banner_when_streak_is_at_risk_then_gone_after_saving(fake_sheet):
    today = date.today()
    for days_ago in (1, 2):
        fake_sheet.rows.append(["سيدي", (today - timedelta(days=days_ago)).strftime("%Y-%m-%d"), "50", "50", "50", "x"])
    at = _app().run()
    assert not _reminders(at)                       # nom par défaut : pas de bandeau
    at.sidebar.text_input[0].set_value("سيدي").run()
    banner = _reminders(at)
    assert len(banner) == 1 and "سلسلة 2 أيام" in banner[0] and "🌱 بذرة الثبات" in banner[0]
    _click(at, "تحليل")
    _click(at, "حفظ")
    assert not at.exception and any("تم التوثيق" in s.value for s in at.success)
    assert not _reminders(at)                       # la sauvegarde de ce passage compte déjà


def test_calm_reminder_after_a_broken_streak_and_none_for_a_new_name(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()       # dernière mesure : 2026-01-01
    banner = _reminders(at)
    assert len(banner) == 1 and "calm" in banner[0] and "ابدأ سلسلة جديدة" in banner[0]
    at.sidebar.text_input[0].set_value("جديد").run()
    assert not _reminders(at)


def test_calendar_reminder_download(fake_sheet):
    at = _app().run()
    buttons = [b for b in at.get("download_button") if "تقويمي" in b.proto.label]
    assert len(buttons) == 1
    assert at.sidebar.time_input[0].value.strftime("%H:%M") == "20:00"


def test_monthly_review_in_path_tab(fake_sheet):
    today = date.today()
    prev_month_day = today.replace(day=1) - timedelta(days=1)
    fake_sheet.rows += [["سيدي", today.strftime("%Y-%m-%d"), "70", "50", "50", "x"],
                        ["سيدي", prev_month_day.strftime("%Y-%m-%d"), "40", "50", "50", "x"]]
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    assert not at.exception
    assert any("حصيلة" in m.value and str(today.year) in m.value for m in at.main.markdown)
    month_metrics = [m for m in at.main.metric if m.label == "الفعالية"]
    assert month_metrics[0].value == "70%" and month_metrics[0].delta == "30.0"
    assert any("أكبر تقدّم هذا الشهر: الفعالية" in s.value for s in at.main.success)
    at.sidebar.text_input[0].set_value("جديد").run()
    assert not any("حصيلة" in m.value for m in at.main.markdown)


_ARABIC = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]+")


def _shown_texts(node):
    """Tous les textes affichés : le proto de chaque élément de l'arbre (graphiques compris)."""
    proto = getattr(node, "proto", None)
    # Les graphiques Plotly arrivent en JSON, l'arabe y est échappé (\\u0627…) : on le décode
    texts = [re.sub(r"\\\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), str(proto))] if proto is not None else []
    for child in getattr(node, "children", {}).values():
        texts += _shown_texts(child)
    return texts


def test_english_interface_has_no_arabic_left(fake_sheet):
    today = date.today().strftime("%Y-%m-%d")
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    fake_sheet.rows += [_group_row(n, today, "nour", "70") for n in ("علي", "عمر", "زيد")]

    at = _app()
    at.query_params["lang"] = "en"
    at.run()
    assert not at.exception
    assert at.sidebar.radio[0].value == "en"
    # Nom par défaut anglais : refusé comme « مبادر »
    assert at.sidebar.text_input[0].value == "Newcomer"
    _click(at, "Analyse")
    _click(at, "Save")
    assert any("real user name" in e.value for e in at.error)

    at.sidebar.text_input[0].set_value("Sidi").run()
    [t for t in at.sidebar.text_input if "Group" in t.label][0].set_value("nour").run()
    _click(at, "Analyse")
    _click(at, "Save")
    assert not at.exception and not at.error
    saved = dict(zip(storage.ALL_COLUMNS, fake_sheet.rows[-1]))
    assert saved["Name"] == "Sidi"
    # Les données restent en arabe : diagnostic enregistré tel quel
    assert _ARABIC.search(saved["Diagnosis"])
    at.run()
    assert any(m.label == "Members" and m.value == "4" for m in at.main.metric)

    allowed = {"العربية", "علي", "عمر", "زيد"}
    # Le verset de l'en-tête est cité en arabe dans les deux langues (traduction anglaise à côté)
    shown = [t.replace("\u00a0", " ") for t in _shown_texts(at._tree)]   # espaces insécables autour de ﴿ ﴾
    assert any(i18n.HERO_VERSE in t for t in shown)
    texts = [t.replace(i18n.HERO_VERSE, "") for t in shown]
    leftovers = {w for text in texts for w in _ARABIC.findall(text)} - allowed
    assert not leftovers, sorted(leftovers)


def test_language_switch_back_to_arabic(fake_sheet):
    at = _app()
    at.query_params["lang"] = "en"
    at.run()
    at.sidebar.radio[0].set_value("ar").run()
    assert not at.exception
    assert any("تحليل" in b.label for b in at.sidebar.button)
    assert "lang" not in at.query_params


def test_sidebar_is_on_the_right_in_arabic_only(fake_sheet):
    """En arabe, la barre latérale passe à droite (CSS) ; en anglais, elle reste à gauche."""
    def styles(at):
        return " ".join(m.value for m in at.markdown if "<style>" in m.value)

    at = _app().run()
    assert "flex-direction: row-reverse" in styles(at)
    at.sidebar.radio[0].set_value("en").run()
    assert not at.exception
    assert "flex-direction: row-reverse" not in styles(at)


def test_switching_language_keeps_the_answers(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي")
    at.sidebar.slider(key="d_hours").set_value(9.0)
    at.sidebar.number_input(key="projects").set_value(7)
    at.sidebar.checkbox(key="team").check()
    at.sidebar.select_slider(key="idea_focus").set_value("عالم الأفكار").run()
    at.sidebar.radio[0].set_value("en").run()
    assert not at.exception
    assert at.sidebar.slider(key="d_hours").value == 9.0
    assert at.sidebar.number_input(key="projects").value == 7
    assert at.sidebar.checkbox(key="team").value
    assert at.sidebar.select_slider(key="idea_focus").value == "عالم الأفكار"
    assert at.sidebar.text_input[0].value == "سيدي"


def test_goals_are_set_saved_and_shown(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    # « سيدي » n'a pas encore d'objectifs : invitation à en fixer
    assert any("حدّد أهدافك" in c.value for c in at.main.caption)
    at.sidebar.slider(key="goal_Score_Eff_سيدي").set_value(40)
    at.sidebar.slider(key="goal_days_سيدي").set_value(5).run()
    assert not at.exception
    assert any("تُحفظ مع قياسك القادم" in c.value for c in at.main.caption)
    texts = [p.proto.text for p in at.get("progress")]
    assert any("الفعالية" in t and "/ 40" in t for t in texts)
    assert any("1/5" in t or "0/5" in t for t in texts)   # jours enregistrés sur 7

    _click(at, "تحليل")
    _click(at, "حفظ")
    assert not at.exception and not at.error
    saved = dict(zip(storage.ALL_COLUMNS, fake_sheet.rows[-1]))
    assert saved["Goals"] == "eff=40;def=0;coh=0;days=5"

    # Nouvelle session : objectifs repris de la dernière mesure, plus rien en attente
    at2 = _app().run()
    at2.sidebar.text_input[0].set_value("سيدي").run()
    assert at2.sidebar.slider(key="goal_Score_Eff_سيدي").value == 40
    assert at2.sidebar.slider(key="goal_days_سيدي").value == 5
    assert not any("تُحفظ مع قياسك القادم" in c.value for c in at2.main.caption)
    assert any("1/5" in p.proto.text for p in at2.get("progress"))


def test_goal_card_is_up_to_date_right_after_saving(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("جديد").run()
    at.sidebar.slider(key="goal_days_جديد").set_value(1).run()
    _click(at, "تحليل")
    _click(at, "حفظ")
    assert not at.exception and not at.error
    # Même exécution que la sauvegarde : le jour enregistré compte, plus rien en attente
    assert any("1/1" in p.proto.text for p in at.get("progress"))
    assert not any("تُحفظ مع قياسك القادم" in c.value for c in at.main.caption)


def test_note_is_saved_and_only_the_owner_reads_it(fake_sheet, monkeypatch):
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    at = _auth_app(monkeypatch, "ali@example.com").run()
    at.sidebar.text_input[0].set_value("علي").run()
    _click(at, "تحليل")
    at.text_area(key=f"note_{date.today().isoformat()}").input("ساعدني <b>الورد</b> الصباحي").run()
    _click(at, "حفظ")
    assert not at.exception and not at.error
    assert dict(zip(storage.ALL_COLUMNS, fake_sheet.rows[-1]))["Note"] == "ساعدني <b>الورد</b> الصباحي"
    # Journal du propriétaire, texte échappé (pas de HTML interprété)
    journal = [m.value for m in at.main.markdown if 'class="note-item"' in m.value]
    assert journal and "&lt;b&gt;الورد&lt;/b&gt;" in journal[0]

    # Quelqu'un d'autre (anonyme) qui tape le nom ne voit ni le journal ni la note
    other = _auth_app(monkeypatch, None).run()
    other.sidebar.text_input[0].set_value("علي").run()
    assert not any('class="note-item"' in m.value for m in other.main.markdown)
    assert not any("ملاحظاتي" in e.label for e in other.expander)


def test_anonymous_cannot_write_a_note_and_claiming_a_name_reveals_no_note(fake_sheet, monkeypatch):
    fake_sheet.rows[0] = storage.ALL_COLUMNS
    # Ancienne ligne anonyme avec une note (écrite avant ce correctif, ou directement dans la feuille)
    row = _owned_row("حر", "2026-01-05", "")
    row[storage.ALL_COLUMNS.index("Note")] = "سرّ قديم"
    fake_sheet.rows.append(row)

    anon = _auth_app(monkeypatch, None).run()
    anon.sidebar.text_input[0].set_value("حر").run()
    _click(anon, "تحليل")
    assert not anon.text_area                                   # pas de note sans compte
    assert any("ادخل بحساب Google لتكتب ملاحظة" in c.value for c in anon.main.caption)

    # Un compte réserve ce nom libre en enregistrant : il ne voit pas la note anonyme
    at = _auth_app(monkeypatch, "eve@example.com").run()
    at.sidebar.text_input[0].set_value("حر").run()
    _click(at, "تحليل")
    _click(at, "حفظ")
    assert not at.exception and not at.error
    assert not any("سرّ قديم" in m.value for m in at.main.markdown)
    assert not any('class="note-item"' in m.value for m in at.main.markdown)


def test_no_note_field_without_google_sign_in_configured(fake_sheet):
    at = _app().run()
    at.sidebar.text_input[0].set_value("سيدي").run()
    _click(at, "تحليل")
    assert not at.text_area
