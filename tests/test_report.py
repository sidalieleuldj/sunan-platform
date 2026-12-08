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
    assert "+5" in text                           # bonus de la sunna accomplie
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
