from datetime import date, timedelta
import re
import io

import pandas as pd
import pytest
from pypdf import PdfReader

from sunan import storage
from sunan.groups import group_summary, member_days
from sunan.report import build_group_report, build_report
from sunan.scoring import (
    DIAG_EFFECTIVE, DIAG_EXPOSED, DIAG_STAGNATION, DIAG_THINGS, DIAG_WASTE, Accumulation, Inputs, Scores,
    compute_scores, daily_sunna_for, daily_trend,
)

DAY = date(2026, 12, 8)
ACC = Accumulation(score=4.3, streak=3, days_7=3, total_days=10)


def _text(pdf_bytes):
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() for page in reader.pages), len(reader.pages)


def _history(days=20):
    rows = [dict(Name="سيدي", Date=pd.Timestamp(DAY - timedelta(days=d)),
                 Score_Eff=40 + d, Score_Def=50, Score_Coh=60) for d in range(days, 0, -1)]
    return pd.DataFrame(rows)


def test_report_contains_scores_regularity_and_numbers_left_to_right():
    i = Inputs(daily_sunna=daily_sunna_for(DAY).id, daily_done=True, d_hours=6, projects=2)
    s = compute_scores(i)
    pdf = build_report("سيدي", DAY, i, s, ACC, 2, daily_trend(_history()))
    assert pdf.startswith(b"%PDF")
    text, pages = _text(pdf)
    assert "2026-12-08" in text
    assert f"{s.eff:.0f} / 100" in text          # pas « 100 / 44 »
    assert "4.3 / 10" in text and "2 / 7" in text and "3 / 7" in text
    # Détail des scores (pypdf n'extrait pas toujours les signes des textes mis en forme par HarfBuzz)
    assert "18.0" in text and "24.0" in text
    # Bonus de la sunna accomplie (signe vérifié à l'œil et avec pdftotext ; pypdf le perd parfois)
    assert any("مكافأة" in line and line.endswith("5") for line in text.splitlines())
    assert pages >= 1


def test_report_without_history_has_no_chart_section():
    i = Inputs()
    with_chart, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, daily_trend(_history())))
    without, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, None))
    no_rows = pd.DataFrame(columns=["Name", "Date", "Score_Eff", "Score_Def", "Score_Coh"])
    empty, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, daily_trend(no_rows)))
    assert len(without) < len(with_chart) and len(empty) == len(without)


@pytest.mark.parametrize("diag", [DIAG_THINGS, DIAG_WASTE, DIAG_STAGNATION, DIAG_EXPOSED, DIAG_EFFECTIVE])
def test_every_diagnosis_renders(diag):
    pdf = build_report("a", DAY, Inputs(), Scores(10, 20, 30, diag), ACC, 0, None)
    assert pdf.startswith(b"%PDF")


def test_chart_covers_the_30_calendar_days_before_the_report():
    """Mesures espacées : seules celles des 30 jours avant le rapport sont tracées."""
    dates = ["2026-06-01", "2026-10-15", "2026-11-20", "2026-12-01", "2026-12-20"]   # 12-20 : après le rapport
    df = pd.DataFrame(dict(Name="a", Date=pd.to_datetime(dates), Score_Eff=50, Score_Def=50, Score_Coh=50))
    i = Inputs()
    text, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, daily_trend(df)))
    assert "20/11" in text and "01/12" in text
    assert "01/06" not in text and "15/10" not in text and "20/12" not in text

    old = df[df["Date"] < "2026-11-01"]
    with_old_only, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, daily_trend(old)))
    without, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, None))
    assert len(with_old_only) == len(without)     # rien dans les 30 jours : pas de courbe


def test_row_at_the_bottom_of_a_page_moves_whole_to_the_next_page():
    from sunan.report import _Report
    r = _Report()
    r.pdf.set_y(r.pdf.h - r.pdf.b_margin - 3)    # moins de 7 mm avant le saut de page
    r.row("الفعالية", "44 / 100")
    assert r.pdf.page_no() == 2                   # pas de 3e page : libellé et valeur ensemble
    text, pages = _text(bytes(r.pdf.output()))
    assert pages == 2 and "44 / 100" in PdfReader(io.BytesIO(bytes(r.pdf.output()))).pages[1].extract_text()


def test_report_badges_section():
    from sunan import badges
    i = Inputs()
    state = badges.badge_status([DAY - timedelta(days=d) for d in range(1, 8)], DAY)
    text, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, None, badges=state))
    assert "الشارات" in text
    assert "بذرة الثبات" in text and "أسبوع كامل" in text
    assert "7 / 14" in text and "7 / 10" in text        # prochaines : série et cumul, de gauche à droite

    none, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, None, badges=badges.badge_status([], DAY)))
    assert "لا شارات بعد" in none
    omitted, _ = _text(build_report("a", DAY, i, compute_scores(i), ACC, 0, None))
    assert "الشارات" not in omitted


def _group_df():
    rows = [storage.ALL_COLUMNS]

    def add(name, days_ago, eff="60"):
        r = dict.fromkeys(storage.ALL_COLUMNS, "")
        r.update(Name=name, Date=(DAY - timedelta(days=days_ago)).isoformat(), Score_Eff=eff, Score_Def="55",
                 Score_Coh="70", Diagnosis="x", Group="nour")
        rows.append([r[c] for c in storage.ALL_COLUMNS])
    for d in range(0, 9):
        add("سيدي", d, eff="91")
    for d in (5, 6):
        add("مريم", d)
    for d in range(0, 6):
        add("يوسف", d)
    return storage.parse_history(rows)


def test_group_report_has_participation_goals_members_and_no_individual_scores():
    df = _group_df()
    summary = group_summary(df, "nour", DAY)
    pdf = build_group_report("nour", DAY, summary, member_days(df, "nour", DAY), leader="سيدي")
    assert pdf.startswith(b"%PDF")
    text, pages = _text(pdf)
    assert "nour" in text and "2026-12-08" in text and pages >= 1
    assert "2 / 3" in text                       # présents aujourd'hui
    assert "12 / 15" in text and "80%" in text   # objectif de la semaine
    assert "02/12 – 08/12" in text and "25/11 – 01/12" in text   # 4 semaines
    assert "مريم" in text and "يوسف" in text
    assert "91" not in text                      # jamais la note d'un membre
    lines = [line for line in text.splitlines() if "مريم" in line]
    assert any(line.rstrip().endswith("5") or line.lstrip().startswith("5") for line in lines)   # absente depuis 5 j


def test_group_report_small_group_without_averages_and_nobody_absent():
    df = _group_df()
    df = df[df["Name"] != "مريم"]
    summary = group_summary(df, "nour", DAY)
    assert summary.averages is None              # moins de 3 membres : pas de moyennes
    text, _ = _text(build_group_report("nour", DAY, summary, member_days(df, "nour", DAY)))
    assert "متوسط" not in text and "كل الأعضاء حفظوا" in text and "المشرف" not in text


def test_report_monthly_section():
    from sunan.monthly import monthly_review
    hist = _history(40)
    hist["daily_done"] = "False"
    i = Inputs()
    s = compute_scores(i)
    text, _ = _text(build_report("سيدي", DAY, i, s, ACC, 0, daily_trend(hist), monthly=monthly_review(hist, DAY)))
    # (pypdf n'extrait pas le titre mêlant arabe et chiffres ; vérifié à l'œil et avec pdftotext)
    assert "7 / 8 · 88%" in text                 # 1-7 décembre enregistrés (le 8 : non)
    assert "(-18.5)" in text and "(+0.0)" not in text   # écart avec novembre ; aucun écart nul affiché
    no_month, _ = _text(build_report("سيدي", DAY, i, s, ACC, 0))
    assert "الأيام المحفوظة" in text and "الأيام المحفوظة" not in no_month


_ARABIC = re.compile(r"[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff]")


def _without_verse(text):
    """Retire le verset de l'en-tête (il reste en arabe dans les deux langues), après avoir vérifié qu'il est là."""
    lines = text.splitlines()
    verse = [line for line in lines if "﴿" in line or "فاطر" in line]
    assert len(verse) == 2 and "(Fatir 35:43)" in text
    return "\n".join(line for line in lines if line not in verse)


def test_english_report_is_in_english_left_to_right():
    from sunan import badges
    from sunan.monthly import monthly_review
    hist = _history(40)
    hist["daily_done"] = "False"
    i = Inputs(daily_sunna=daily_sunna_for(DAY).id, daily_done=True, d_hours=6, projects=2)
    s = compute_scores(i)
    state = badges.badge_status([DAY - timedelta(days=d) for d in range(1, 8)], DAY)
    text, _ = _text(build_report("Sidi", DAY, i, s, ACC, 2, daily_trend(hist), badges=state,
                                 monthly=monthly_review(hist, DAY), lang="en"))
    assert "Measurement report" in text and "Effectiveness" in text and "Why these scores?" in text
    assert "December 2026 review (compared with November 2026)" in text
    assert "Seed of steadfastness" in text or "Earned:" in text
    assert "Today's sunna:" in text and "Rescue plan" in text
    assert f"{s.eff:.0f} / 100" in text and "4.3 / 10" in text and "7 / 8 · 88%" in text
    text = _without_verse(text)
    assert not _ARABIC.search(text), [line for line in text.splitlines() if _ARABIC.search(line)]
    # Libellé au début de la ligne (à gauche), valeur à la fin
    assert any(line.startswith("Date") and line.endswith("2026-12-08") for line in text.splitlines())


@pytest.mark.parametrize("diag", [DIAG_EFFECTIVE, DIAG_EXPOSED, DIAG_STAGNATION, DIAG_THINGS, DIAG_WASTE])
def test_every_diagnosis_renders_in_english(diag):
    text, _ = _text(build_report("a", DAY, Inputs(), Scores(10, 20, 30, diag), ACC, 0, None, lang="en"))
    text = _without_verse(text)
    assert not _ARABIC.search(text)
    assert "\ufe0f" not in text and "( " not in text      # emoji retiré entièrement, sans espace orphelin


def test_english_group_report_keeps_member_names():
    df = _group_df()
    summary = group_summary(df, "nour", DAY)
    text, _ = _text(build_group_report("nour", DAY, summary, member_days(df, "nour", DAY), leader="سيدي", lang="en"))
    assert "Group report" in text and "Members' regularity" in text and "Present today" in text
    assert "12 / 15" in text and "02/12 – 08/12" in text and "91" not in text
    assert "مريم" in text and "يوسف" in text         # les noms restent tels quels
    names_removed = re.sub(r"(مريم|يوسف|سيدي)", "", _without_verse(text))
    assert not _ARABIC.search(names_removed)


def test_history_csv_in_english():
    from sunan.scoring import FOCUS_OPTIONS
    df = pd.DataFrame([{"Date": pd.Timestamp(DAY), "Score_Eff": 40.0, "Diagnosis": DIAG_WASTE,
                        "idea_focus": FOCUS_OPTIONS[2], "daily_done": "True"}])
    back = pd.read_csv(io.BytesIO(storage.history_csv(df, "en")), encoding="utf-8-sig", dtype=str)
    assert list(back.columns) == ["Date", "Effectiveness", "Diagnosis", "Focus", "Sunna done"]
    assert back.loc[0, "Date"] == "2026-12-08" and back.loc[0, "Focus"] == "World of ideas"
    assert not _ARABIC.search(back.loc[0, "Diagnosis"])


def test_report_goals_section_in_both_languages():
    from sunan.goals import Goals, goal_progress
    hist = _history(10)
    items = goal_progress(hist, Goals(eff=40, coh=90, days=5), DAY)
    i = Inputs()
    s = compute_scores(i)
    ar, _ = _text(build_report("سيدي", DAY, i, s, ACC, 0, None, goals=items))
    assert "أهدافي" in ar and "44 / 40" in ar and "60 / 90" in ar and "6 / 5" in ar   # 7 derniers jours : 41..46
    en, _ = _text(build_report("Sidi", DAY, i, s, ACC, 0, None, goals=items, lang="en"))
    assert "My goals (last 7 days)" in en and "Effectiveness — reached" in en and "2 of 3 reached." in en
    assert not _ARABIC.search(_without_verse(en))
    omitted, _ = _text(build_report("سيدي", DAY, i, s, ACC, 0, None, goals=[]))
    assert "أهدافي" not in omitted


def test_report_note_section():
    i = Inputs()
    s = compute_scores(i)
    en, _ = _text(build_report("Sidi", DAY, i, s, ACC, 0, None, note="Morning reading helped 📖", lang="en"))
    assert "Today's note" in en and "Morning reading helped" in en
    without, _ = _text(build_report("Sidi", DAY, i, s, ACC, 0, None, lang="en"))
    assert "Today's note" not in without


def test_report_header_shows_the_verse_in_both_languages():
    i = Inputs()
    s = compute_scores(i)
    for lang in ("ar", "en"):
        for pdf in (build_report("سيدي", DAY, i, s, ACC, 0, None, lang=lang),
                    build_group_report("nour", DAY, group_summary(_group_df(), "nour", DAY),
                                       member_days(_group_df(), "nour", DAY), lang=lang)):
            text, _ = _text(pdf)
            assert "﴿" in text and "﴾" in text and "فاطر" in text
            assert ("(Fatir 35:43)" in text) == (lang == "en")
