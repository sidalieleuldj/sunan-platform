from datetime import date, timedelta
import io

import pandas as pd
import pytest
from pypdf import PdfReader

from sunan.report import build_report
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
