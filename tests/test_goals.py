from datetime import date, timedelta

import pandas as pd

from sunan import storage
from sunan.goals import Goals, goal_progress, latest_goals
from sunan.scoring import Inputs, compute_scores

DAY = date(2026, 12, 8)


def _df(rows):
    df = pd.DataFrame(rows)
    df["Date"] = pd.to_datetime(df["Date"])
    return df


def test_encode_decode_round_trip_and_tolerance():
    g = Goals(eff=60, def_s=0, coh=75, days=5)
    assert g.encode() == "eff=60;def=0;coh=75;days=5"
    assert Goals.decode(g.encode()) == g
    assert Goals().encode() == "" and not Goals().any
    assert Goals.decode("") == Goals() and Goals.decode(None) == Goals()
    # Valeurs invalides ou hors plage : ignorées ou bornées
    assert Goals.decode("eff=abc;def=150;coh=-3;days=9;x") == Goals(eff=0, def_s=100, coh=0, days=7)


def test_latest_goals_come_from_the_last_saved_measurement():
    df = _df([
        dict(Date="2026-12-01", Timestamp="2026-12-01 08:00:00", Goals="eff=50;def=0;coh=0;days=3"),
        dict(Date="2026-12-05", Timestamp="2026-12-05 09:00:00", Goals="eff=70;def=0;coh=0;days=5"),
        dict(Date="2026-12-03", Timestamp="2026-12-03 09:00:00", Goals=""),
    ])
    assert latest_goals(df) == Goals(eff=70, days=5)
    # Dernière mesure sans objectif : les objectifs ont été retirés
    df.loc[len(df)] = dict(Date=pd.Timestamp("2026-12-06"), Timestamp="2026-12-06 09:00:00", Goals="")
    assert latest_goals(df) == Goals()
    assert latest_goals(pd.DataFrame()) == Goals()


def test_progress_over_the_last_7_days_with_daily_means():
    rows = [dict(Date=(DAY - timedelta(days=d)).isoformat(), Score_Eff=v, Score_Def=50, Score_Coh=80)
            for d, v in ((0, 40), (0, 80), (2, 70), (6, 50), (7, 0), (20, 0))]
    items = goal_progress(_df(rows), Goals(eff=60, coh=70, days=5), DAY)
    by_key = {i.key: i for i in items}
    assert set(by_key) == {"Score_Eff", "Score_Coh", "days"}       # immunité sans objectif : absente
    assert by_key["Score_Eff"].current == 60                         # (60 + 70 + 50) / 3 : le jour 7 est exclu
    assert by_key["Score_Eff"].reached and by_key["Score_Coh"].reached
    days = by_key["days"]
    assert days.current == 3 and not days.reached and abs(days.ratio - 0.6) < 1e-9


def test_progress_without_recent_measurements():
    rows = [dict(Date="2026-10-01", Score_Eff=90, Score_Def=90, Score_Coh=90)]
    items = goal_progress(_df(rows), Goals(def_s=50, days=2), DAY)
    assert [(i.key, i.current, i.reached, i.ratio) for i in items] == [("Score_Def", None, False, 0.0),
                                                                       ("days", 0, False, 0.0)]


def test_goals_are_saved_with_the_measurement():
    from tests.test_storage import FakeSheet
    sheet = FakeSheet([storage.ALL_COLUMNS])
    i = Inputs()
    storage.append_measure(sheet, "سيدي", i, compute_scores(i), goals=Goals(eff=60, days=4).encode())
    df = storage.parse_history(sheet.get_all_values())
    assert latest_goals(df) == Goals(eff=60, days=4)
