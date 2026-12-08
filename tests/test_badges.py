from datetime import date, timedelta

import pandas as pd

from sunan import badges

TODAY = date(2026, 12, 8)


def _days(*offsets):
    return [TODAY - timedelta(days=o) for o in offsets]


def test_no_measure_no_badge():
    s = badges.badge_status([], TODAY)
    assert s.earned == () and s.best_streak == 0 and s.current_streak == 0
    assert s.next_streak.threshold == 3 and s.next_total.threshold == 10


def test_streak_badge_stays_earned_after_a_break():
    # 7 jours d'affilée il y a deux semaines, puis une pause, puis 2 jours
    s = badges.badge_status(_days(*range(14, 21), 1, 0), TODAY)
    assert s.best_streak == 7 and s.current_streak == 2 and s.total_days == 9
    assert [b.key for b in s.earned] == ["streak_3", "streak_7"]
    assert s.next_streak.key == "streak_14" and s.next_total.key == "total_10"


def test_current_streak_still_alive_until_today_is_saved():
    assert badges.badge_status(_days(1, 2, 3), TODAY).current_streak == 3
    assert badges.badge_status(_days(2, 3), TODAY).current_streak == 0


def test_forty_days_and_totals_with_timestamps_and_missing_dates():
    dates = pd.Series(pd.to_datetime(_days(*range(40)) + _days(*range(50, 70)))).tolist() + [pd.NaT, None]
    s = badges.badge_status(dates, TODAY)
    keys = [b.key for b in s.earned]
    assert "streak_40" in keys and "total_50" in keys and "total_100" not in keys
    assert s.next_streak is None and s.next_total.key == "total_100"


def test_same_day_counted_once_and_future_ignored():
    s = badges.badge_status(_days(0, 0, 1, 2, -1), TODAY)
    assert s.total_days == 3 and s.best_streak == 3


def test_badges_won_by_saving_today():
    won = badges.badges_if_saved_today(_days(1, 2), TODAY)
    assert [b.key for b in won] == ["streak_3"]
    assert badges.badges_if_saved_today(_days(0, 1, 2), TODAY) == ()   # déjà enregistré
    assert badges.badges_if_saved_today([], TODAY) == ()
