from datetime import date

import pandas as pd

from sunan.groups import (
    MIN_MEMBERS_FOR_AVERAGES, current_groups, group_summary, normalize_group_code,
)

TODAY = date(2026, 12, 8)


def _df(rows):
    """rows : (nom, date, groupe, eff, daily_done)"""
    df = pd.DataFrame(rows, columns=["Name", "Date", "Group", "Score_Eff", "daily_done"])
    df["Date"] = pd.to_datetime(df["Date"])
    df["Score_Def"] = df["Score_Eff"]
    df["Score_Coh"] = df["Score_Eff"]
    return df


def test_normalize_group_code():
    assert normalize_group_code("  Fariq   Annour ") == "fariq annour"
    assert normalize_group_code(None) == ""
    assert normalize_group_code("x" * 100) == "x" * 40


def test_current_group_is_the_one_of_the_latest_measure():
    df = _df([
        ("a", "2026-12-01", "nour", 50, "False"),
        ("a", "2026-12-05", "", 50, "False"),          # a a quitté le groupe
        ("b", "2026-12-05", "nour", 50, "False"),
        ("b", "2026-12-05", "Badr", 50, "False"),      # même jour : la dernière ligne l'emporte
        ("c", "2026-12-07", "NOUR", 50, "False"),
    ])
    assert current_groups(df).to_dict() == {"a": "", "b": "badr", "c": "nour"}


def test_group_summary_regularity_without_scores():
    df = _df([
        ("a", "2026-12-06", "nour", 40, "True"),
        ("a", "2026-12-07", "nour", 40, "False"),
        ("a", "2026-12-08", "nour", 40, "True"),
        ("b", "2026-12-07", "nour", 80, "False"),
        ("x", "2026-12-08", "autre", 10, "False"),
    ])
    s = group_summary(df, " Nour ", TODAY)
    assert s.code == "nour"
    assert list(s.members["الاسم"]) == ["a", "b"]
    assert list(s.members["اليوم"]) == ["✅", "—"]
    # b n'a pas encore enregistré aujourd'hui : sa série d'hier reste en cours
    assert list(s.members["أيام متتالية"]) == [3, 1]
    assert list(s.members["أيام الأسبوع"]) == ["3/7", "1/7"]
    assert s.active_today == 1 and s.challenges_7 == 2
    assert s.averages is None                         # 2 membres : pas de moyennes
    assert not any("Score" in c for c in s.members.columns)
    assert s.accumulation == round((10 * (0.5 * 3 / 7 + 0.5 * 3 / 7) + 10 * (0.5 / 7 + 0.5 / 7)) / 2, 1)
    # Défi de la semaine : 5 jours par membre -> a 3, b 1 sur 10
    assert (s.challenge.done, s.challenge.target, s.challenge.members_done) == (4, 10, 0)


def test_group_averages_once_enough_members():
    rows = [(f"m{k}", "2026-12-08", "nour", 30 + 20 * k, "False") for k in range(MIN_MEMBERS_FOR_AVERAGES)]
    s = group_summary(_df(rows), "nour", TODAY)
    assert s.averages["Score_Eff"] == 50.0


def test_no_group_or_unknown_group():
    df = _df([("a", "2026-12-08", "nour", 40, "False")])
    assert group_summary(df, "", TODAY) is None
    assert group_summary(df, "inconnu", TODAY) is None
    assert group_summary(pd.DataFrame(), "nour", TODAY) is None


def test_group_challenge_caps_each_member_share():
    from sunan.groups import group_challenge
    c = group_challenge([7, 2, 5])
    assert (c.done, c.target, c.members_done, c.members) == (5 + 2 + 5, 15, 2, 3)
    assert not c.complete and round(c.progress, 2) == 0.8
    assert group_challenge([5, 6]).complete
    empty = group_challenge([])
    assert empty.progress == 0 and not empty.complete


def test_leader_dashboard_helpers():
    from datetime import timedelta
    from sunan.groups import daily_participation, member_days, members_to_encourage, weekly_goal_history
    df = _df([
        ("a", "2026-12-08", "nour", 50, "False"),
        ("a", "2026-12-07", "nour", 50, "False"),
        ("b", "2026-12-04", "nour", 50, "False"),
        ("c", "2026-11-20", "nour", 50, "False"),
        ("c", "2026-12-09", "nour", 50, "False"),   # futur : ignoré
        ("x", "2026-12-08", "autre", 50, "False"),
    ])
    days = member_days(df, "Nour", TODAY)
    assert sorted(days) == ["a", "b", "c"]
    part = daily_participation(days, TODAY, days=7)
    assert len(part) == 7 and part.iloc[-1] == 1 and part.iloc[-2] == 1 and part.iloc[-5] == 1
    assert members_to_encourage(days, TODAY) == [("c", 18), ("b", 4)]
    hist = weekly_goal_history(days, TODAY, weeks=4)
    assert [end for end, _ in hist] == [TODAY - timedelta(days=7 * w) for w in (3, 2, 1, 0)]
    assert hist[-1][1].done == 3 and hist[-1][1].target == 15     # a 2, b 1, c 0
