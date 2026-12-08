import itertools
from datetime import date, timedelta

import pandas as pd
import pytest

from sunan.scoring import (
    DIAG_EFFECTIVE, DIAG_EXPOSED, DIAG_STAGNATION, DIAG_THINGS, DIAG_WASTE,
    DAILY_SUNAN, DAILY_SUNNA_BONUS, FORMULA_VERSION, NEW_USER_DAYS, Inputs, daily_sunna_for, weekly_challenges, calculate_time_audit, compare_to_cohort, compute_scores,
    daily_trend, explain_scores, get_civilization_stage, get_resources, measure_accumulation,
    normalize_user_name, validate_inputs,
)


def legacy_scores(idea_focus, accumulation, d_hours, p_ratio, projects, quality, orig, replies, emotion, align, team):
    """Copie exacte des formules de l'ancien app.py (avant le découpage en modules)."""
    focus_map = {"عالم الأشياء": 0.5, "عالم الأشخاص": 0.9, "عالم الأفكار": 1.4}
    bennabi_factor = focus_map[idea_focus]
    berghouth_factor = 0.8 + (accumulation / 25)
    raw_points = (p_ratio * 80) + (projects * 20)
    eff = max(min(round(((raw_points * (quality / 5)) - (d_hours * 3) + 15) * berghouth_factor, 2), 100), 5)
    total_int = orig + replies + 0.1
    def_s = max(min(round((((orig / total_int) * 60) + ((emotion / 10) * 40)) * bennabi_factor, 2), 100), 5)
    coh = min(round(((align * 10) * (1.2 if team else 1.0)) + (10 if idea_focus == "عالم الأفكار" and accumulation > 7 else 0), 2), 100)
    if idea_focus == "عالم الأشياء": diag = "🛑 التشيؤ (Chosification)"
    elif accumulation < 3: diag = "🌪️ الهدر الزمني"
    elif eff < 45: diag = "🛑 ركود حضاري"
    elif def_s < 45: diag = "⚠️ جهد مكشوف"
    else: diag = "🌟 فعالية سننية"
    return eff, def_s, coh, diag


GRID = list(itertools.product(
    ["عالم الأشياء", "عالم الأشخاص", "عالم الأفكار"],  # idea_focus
    [0, 2, 5, 8, 10],                                  # accumulation
    [0.0, 4.0, 12.0],                                  # d_hours
    [0.0, 0.5, 1.0],                                   # p_ratio
    [0, 3],                                            # projects
    [1, 5],                                            # quality
    [0, 10],                                           # orig
    [0, 20],                                           # replies
    [0, 10],                                           # emotion
    [3, 10],                                           # align
    [False, True],                                     # team
))


def test_same_results_as_legacy_formula():
    """Le découpage en modules ne doit changer aucun score."""
    for combo in GRID:
        s = compute_scores(Inputs(*combo))
        assert (s.eff, s.def_s, s.coh, s.diag) == legacy_scores(*combo), combo


def test_scores_stay_in_range():
    for combo in GRID:
        s = compute_scores(Inputs(*combo))
        assert 5 <= s.eff <= 100
        assert 5 <= s.def_s <= 100
        assert 0 <= s.coh <= 100


@pytest.mark.parametrize("inputs, expected", [
    (Inputs(idea_focus="عالم الأشياء"), DIAG_THINGS),
    (Inputs(accumulation=1), DIAG_WASTE),
    (Inputs(), DIAG_STAGNATION),
    (Inputs(projects=5, quality=5, d_hours=1, orig=0, replies=10, emotion=0), DIAG_EXPOSED),
    (Inputs(projects=5, quality=5, d_hours=1, orig=10, replies=0, emotion=10), DIAG_EFFECTIVE),
])
def test_diagnosis(inputs, expected):
    assert compute_scores(inputs).diag == expected


def test_default_inputs_known_values():
    s = compute_scores(Inputs())
    assert (s.eff, s.def_s, s.coh) == (12.6, 26.85, 50.0)


def test_time_audit_counts_only_unproductive_hours():
    assert calculate_time_audit(4, 0.2) == (96.0, 13, 6)
    assert calculate_time_audit(4) == (120, 17, 8)
    assert calculate_time_audit(5, 1.0)[0] == 0


@pytest.mark.parametrize("avg, prefix, pct", [(10, "🌑", 15), (40, "🌱", 40), (60, "🚀", 70), (80, "🏰", 90), (95, "⚖️", 100)])
def test_civilization_stage(avg, prefix, pct):
    name, value, _ = get_civilization_stage(avg, avg, avg)
    assert name.startswith(prefix) and value == pct


def test_resources_fallback():
    assert len(get_resources(DIAG_EFFECTIVE)) == 2
    assert get_resources("inconnu")[0].startswith("📖")


def test_normalize_user_name():
    assert normalize_user_name("  سيد   علي ") == "سيد علي"
    assert normalize_user_name("") == ""


def test_validate_inputs():
    errors, _ = validate_inputs("", Inputs())
    assert len(errors) == 1
    errors, _ = validate_inputs("x", Inputs(d_hours=0, p_ratio=0, projects=0, orig=0, replies=0))
    assert len(errors) == 1
    errors, warnings = validate_inputs("x", Inputs(d_hours=12, p_ratio=0.8, projects=0, quality=5))
    assert errors == [] and len(warnings) == 2


def _df(rows):
    df = pd.DataFrame(rows, columns=["Name", "Date", "Score_Eff"])
    df["Date"] = pd.to_datetime(df["Date"])
    return df


def test_compare_to_cohort_uses_recent_average_not_best_score():
    df = _df([
        ("a", "2026-01-01", 100),  # ancien pic, ne doit plus dominer
        ("a", "2026-01-02", 20), ("a", "2026-01-03", 20), ("a", "2026-01-04", 20),
        ("a", "2026-01-05", 20), ("a", "2026-01-06", 20),
        ("b", "2026-01-01", 60),
    ])
    user, cohort = compare_to_cohort(df, "a")
    assert user == 20
    assert cohort == 40  # moyenne de a (20) et b (60) : un utilisateur actif ne pèse pas plus


def test_compare_to_cohort_unknown_user_and_empty():
    df = _df([("b", "2026-01-01", 60)])
    assert compare_to_cohort(df, "a") == (None, 60)
    assert compare_to_cohort(pd.DataFrame(), "a") == (None, None)


def test_compare_to_cohort_keeps_save_order_for_same_day_measures():
    """Plusieurs mesures le même jour : les 5 dernières sont celles enregistrées en dernier."""
    df = _df([("a", "2026-01-01", score) for score in range(17)])
    user, _ = compare_to_cohort(df, "a")
    assert user == 14  # moyenne de 12, 13, 14, 15, 16


# --- Phase 2 : accumulation mesurée, explications, tendance ---

TODAY = date(2026, 1, 10)


def _days_ago(*offsets):
    return [TODAY - timedelta(days=o) for o in offsets]


def test_formula_version_is_4():
    assert FORMULA_VERSION == 4


@pytest.mark.parametrize("saved, score, streak, days_7", [
    ([], 1.4, 1, 1),                                  # premier jour
    (_days_ago(1), 2.9, 2, 2),                        # hier + aujourd'hui
    (_days_ago(1, 2, 3, 4, 5, 6), 10.0, 7, 7),        # semaine complète
    (_days_ago(1, 2, 3, 4, 5, 6, 7, 8, 9), 10.0, 10, 7),  # série plafonnée à 7
    (_days_ago(2, 3, 4), 3.6, 1, 4),                  # série cassée hier
    (_days_ago(8, 9, 10), 1.4, 1, 1),                 # activité trop ancienne
    (_days_ago(0, 0, 1), 2.9, 2, 2),                  # plusieurs mesures le même jour
])
def test_measure_accumulation(saved, score, streak, days_7):
    acc = measure_accumulation(saved, TODAY)
    assert (acc.score, acc.streak, acc.days_7) == (score, streak, days_7)


def test_measure_accumulation_accepts_timestamps_and_ignores_missing_or_future():
    saved = [pd.Timestamp(TODAY - timedelta(days=1)), pd.NaT, None, TODAY + timedelta(days=3)]
    acc = measure_accumulation(saved, TODAY)
    assert (acc.streak, acc.days_7) == (2, 2)


def test_explanations_add_up_to_each_score():
    """Pour chaque indicateur, la somme des facteurs expliqués = le score affiché."""
    for combo in GRID[::7]:
        i = Inputs(*combo)
        s = compute_scores(i)
        parts = explain_scores(i)
        for key, final in (("eff", s.eff), ("def_s", s.def_s), ("coh", s.coh)):
            assert sum(v for _, v in parts[key]) == pytest.approx(final, abs=0.01), (combo, key)


def test_explanation_mentions_clamp_only_when_needed():
    low = explain_scores(Inputs(d_hours=16, p_ratio=0))  # score plancher à 5
    assert low["eff"][-1][0].startswith("حدّ المقياس")
    normal = explain_scores(Inputs())
    assert not any(label.startswith("حدّ المقياس") for label, _ in normal["eff"])


def test_daily_trend_averages_per_day_and_over_7_days():
    df = pd.DataFrame({
        "Name": ["a"] * 4,
        "Date": pd.to_datetime(["2026-01-01", "2026-01-01", "2026-01-03", "2026-01-20"]),
        "Score_Eff": [10, 30, 50, 90], "Score_Def": [0, 0, 0, 0], "Score_Coh": [100, 100, 100, 100],
    })
    t = daily_trend(df)
    assert list(t.index.strftime("%Y-%m-%d")) == ["2026-01-01", "2026-01-03", "2026-01-20"]
    assert t["Score_Eff"].tolist() == [20, 50, 90]           # moyenne du jour
    assert t["Score_Eff_trend"].tolist() == [20, 35, 90]     # fenêtre de 7 jours
    assert daily_trend(df.iloc[0:0]).empty


# --- Période de démarrage : pas de « gaspillage du temps » les premiers jours ---

@pytest.mark.parametrize("days_recorded, expected", [
    (1, DIAG_STAGNATION),   # 1er jour : la règle suivante s'applique (ici, fonctionnement < 45)
    (2, DIAG_STAGNATION),
    (3, DIAG_WASTE),        # à partir du 3e jour enregistré, le diagnostic s'applique
    (99, DIAG_WASTE),       # utilisateur installé après une interruption
])
def test_waste_diagnosis_waits_for_new_users(days_recorded, expected):
    assert NEW_USER_DAYS == 3
    assert compute_scores(Inputs(accumulation=1.4, days_recorded=days_recorded)).diag == expected


def test_new_user_with_good_scores_can_be_effective_from_day_one():
    i = Inputs(accumulation=1.4, days_recorded=1, projects=5, quality=5, d_hours=1, orig=10, replies=0, emotion=10)
    assert compute_scores(i).diag == DIAG_EFFECTIVE


def test_grace_period_changes_only_the_diagnosis_not_the_scores():
    early = compute_scores(Inputs(accumulation=1.4, days_recorded=1))
    later = compute_scores(Inputs(accumulation=1.4, days_recorded=5))
    assert (early.eff, early.def_s, early.coh) == (later.eff, later.def_s, later.coh)


def test_measure_accumulation_counts_total_days():
    assert measure_accumulation([], TODAY).total_days == 1
    assert measure_accumulation(_days_ago(0, 1, 30, 30, 200), TODAY).total_days == 4


# --- Sunna du jour ---

def test_daily_sunna_is_the_same_all_day_and_cycles_through_the_list():
    assert daily_sunna_for(TODAY) == daily_sunna_for(TODAY)
    week = [daily_sunna_for(TODAY + timedelta(days=k)).id for k in range(len(DAILY_SUNAN))]
    assert sorted(week) == sorted(d.id for d in DAILY_SUNAN)  # chaque sunna une fois par cycle


@pytest.mark.parametrize("sunna", DAILY_SUNAN, ids=lambda d: d.id)
def test_done_sunna_adds_bonus_to_its_indicator_only(sunna):
    base = compute_scores(Inputs(daily_sunna=sunna.id, daily_done=False))
    done = compute_scores(Inputs(daily_sunna=sunna.id, daily_done=True))
    for key in ("eff", "def_s", "coh"):
        expected = getattr(base, key) + (DAILY_SUNNA_BONUS if key == sunna.indicator else 0)
        assert getattr(done, key) == pytest.approx(expected)


def test_no_bonus_for_unknown_sunna_and_bonus_capped_at_100():
    assert compute_scores(Inputs(daily_sunna="inconnue", daily_done=True)) == compute_scores(Inputs())
    top = Inputs(align=10, team=True, daily_sunna="help_someone", daily_done=True)  # cohésion déjà à 100
    assert compute_scores(top).coh == 100
    coh_parts = explain_scores(top)["coh"]
    assert coh_parts[-1] == ("سُنّة اليوم ✅", pytest.approx(0))
    assert sum(v for _, v in coh_parts) == pytest.approx(100)


def test_explanations_add_up_with_daily_sunna_done():
    for k, combo in enumerate(GRID[::23]):
        sunna = DAILY_SUNAN[k % len(DAILY_SUNAN)]
        i = Inputs(*combo, daily_sunna=sunna.id, daily_done=True)
        s = compute_scores(i)
        parts = explain_scores(i)
        for key, final in (("eff", s.eff), ("def_s", s.def_s), ("coh", s.coh)):
            assert sum(v for _, v in parts[key]) == pytest.approx(final, abs=0.01), (combo, key)
        assert parts[sunna.indicator][-1][0] == "سُنّة اليوم ✅"


def test_weekly_challenges_counts_distinct_recent_days():
    df = pd.DataFrame({
        "Date": pd.to_datetime([TODAY - timedelta(days=d) for d in (1, 1, 3, 6, 7)]),
        "daily_done": ["True", "True", "False", "True", "True"],
    })
    assert weekly_challenges(df, TODAY) == 2                   # jours 1 et 6 (le 7e jour est hors fenêtre)
    assert weekly_challenges(df, TODAY, done_today=True) == 3
    assert weekly_challenges(pd.DataFrame(), TODAY, done_today=True) == 1
    assert weekly_challenges(df.drop(columns="daily_done"), TODAY) == 0  # anciennes feuilles
