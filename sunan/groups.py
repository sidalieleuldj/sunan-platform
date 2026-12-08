"""Groupes (fonctions pures, sans Streamlit).

Un groupe est identifié par un code libre, partagé entre ses membres : toute personne
qui enregistre une mesure avec ce code rejoint le groupe. Le groupe d'une personne est
celui de sa mesure la plus récente : enregistrer avec un autre code (ou sans code)
fait quitter le groupe.

Pour encourager sans mettre en concurrence, la vue de groupe montre la régularité de
chacun (présence, série, défis) mais seulement des moyennes collectives pour les scores.
"""
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from .scoring import INDICATORS, weekly_challenges

GROUP_COLUMN = "Group"
MAX_GROUP_CODE_LENGTH = 40
# En dessous de ce nombre de membres, les moyennes du groupe dévoileraient des scores individuels.
MIN_MEMBERS_FOR_AVERAGES = 3


def normalize_group_code(code):
    """Code de groupe comparable : espaces superflus supprimés, casse ignorée."""
    return " ".join(str(code or "").split()).casefold()[:MAX_GROUP_CODE_LENGTH]


def current_groups(df):
    """Groupe actuel de chaque personne (Series nom -> code), d'après sa dernière mesure."""
    if df is None or df.empty or GROUP_COLUMN not in df:
        return pd.Series(dtype=str)
    # Tri stable : à date égale, la dernière ligne enregistrée dans la feuille l'emporte.
    ordered = df.sort_values("Date", na_position="first", kind="stable")
    last = ordered.groupby("Name")[GROUP_COLUMN].last()
    return last.map(normalize_group_code)


@dataclass(frozen=True)
class GroupSummary:
    code: str
    members: pd.DataFrame        # une ligne par membre : régularité uniquement, pas de scores
    active_today: int            # membres ayant enregistré une mesure aujourd'hui
    challenges_7: int            # défis du jour accomplis par le groupe sur 7 jours
    accumulation: float          # moyenne des accumulations des membres, 0-10
    averages: dict | None        # moyenne récente du groupe par indicateur, None si trop peu de membres


def _regularity(days, today):
    """(jours actifs sur 7, série en cours) d'après les seuls jours enregistrés.

    Une série qui s'arrête hier reste en cours : le membre peut encore enregistrer aujourd'hui.
    """
    days_7 = sum(1 for d in days if (today - d).days < 7)
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return days_7, streak


MEMBER_COLUMNS = ["الاسم", "اليوم", "أيام الأسبوع", "أيام متتالية", "تحديات الأسبوع"]


def group_summary(df, code, today=None, recent_n=5):
    """Résumé du groupe `code`, ou None si personne n'y appartient."""
    today = today or date.today()
    code = normalize_group_code(code)
    if not code:
        return None
    groups = current_groups(df)
    names = sorted(groups[groups == code].index)
    if not names:
        return None

    rows, accs = [], []
    challenges = active = 0
    for name in names:
        person = df[df["Name"] == name]
        days = {d.date() for d in person["Date"].dropna() if d.date() <= today}
        saved_today = today in days
        days_7, streak = _regularity(days, today)
        done = weekly_challenges(person, today)
        accs.append(10 * (0.5 * days_7 / 7 + 0.5 * min(streak, 7) / 7))  # cf. measure_accumulation
        challenges += done
        active += saved_today
        rows.append([name, "✅" if saved_today else "—", f"{days_7}/7", streak, f"{done}/7"])

    members = pd.DataFrame(rows, columns=MEMBER_COLUMNS)

    averages = None
    if len(names) >= MIN_MEMBERS_FOR_AVERAGES:
        member_rows = df[df["Name"].isin(names)].sort_values("Date", na_position="first", kind="stable")
        averages = {}
        for col, _ in INDICATORS:
            per_user = member_rows.groupby("Name")[col].apply(lambda s: s.tail(recent_n).mean())
            averages[col] = float(per_user.mean())

    return GroupSummary(
        code=code, members=members, active_today=active, challenges_7=challenges,
        accumulation=round(sum(accs) / len(accs), 1), averages=averages,
    )
