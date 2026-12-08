from datetime import date, timedelta

import pandas as pd

from sunan.monthly import month_stats, monthly_review

TODAY = date(2026, 12, 8)


def _df(rows):
    """rows : [(date, eff, def, coh, sunna_done)]"""
    return pd.DataFrame([dict(Name="سيدي", Date=pd.Timestamp(d), Score_Eff=e, Score_Def=f, Score_Coh=c,
                              daily_done=str(done)) for d, e, f, c, done in rows])


def test_current_month_counts_days_averages_sunna_and_streak():
    rows = [(date(2026, 12, d), 60, 50, 40, d % 2 == 0) for d in (1, 2, 3, 6, 7)]
    rows.append((date(2026, 12, 7), 80, 50, 40, False))     # 2 mesures le même jour : moyenne du jour
    rows.append((date(2026, 11, 30), 10, 10, 10, True))     # mois précédent : ignoré
    rows.append((date(2026, 12, 9), 99, 99, 99, True))      # futur : ignoré
    st = month_stats(_df(rows), 2026, 12, TODAY)
    assert st.days_saved == 5 and st.days_elapsed == 8 and abs(st.rate - 5 / 8) < 1e-9
    assert st.averages["Score_Eff"] == (60 * 4 + 70) / 5
    assert st.sunna_done == 2 and st.best_streak == 3
    assert st.label == "ديسمبر 2026"


def test_review_compares_with_full_previous_month():
    rows = [(date(2026, 11, d), 40, 60, 50, False) for d in range(1, 31, 3)]
    rows += [(date(2026, 12, d), 55, 58, 50.2, False) for d in range(1, 9)]
    review = monthly_review(_df(rows), TODAY)
    assert review.previous.label == "نوفمبر 2026" and review.previous.days_elapsed == 30
    assert review.previous.days_saved == 10 and review.current.best_streak == 8
    assert review.delta("Score_Eff") == 15 and review.delta("Score_Def") == -2
    assert review.most_improved[1] == "الفعالية"


def test_january_compares_with_december_and_empty_months():
    review = monthly_review(_df([(date(2026, 12, 31), 50, 50, 50, False)]), date(2027, 1, 3))
    assert review.previous.label == "ديسمبر 2026" and review.previous.days_saved == 1
    assert review.current.days_saved == 0 and review.current.averages == {}
    assert review.delta("Score_Eff") is None and review.most_improved is None
    empty = monthly_review(pd.DataFrame(), TODAY)
    assert empty.current.days_saved == 0 and empty.current.rate == 0


def test_no_most_improved_when_nothing_progresses():
    rows = [(date(2026, 11, 5), 60, 60, 60, False), (date(2026, 12, 5), 60.2, 50, 40, False)]
    assert monthly_review(_df(rows), TODAY).most_improved is None
