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


# Défi de groupe : chaque membre enregistre au moins ce nombre de jours sur les 7 derniers.
# La part de chacun est plafonnée : un membre très assidu ne peut pas « porter » le groupe seul.
CHALLENGE_DAYS = 5


@dataclass(frozen=True)
class GroupChallenge:
    goal_per_member: int   # jours à enregistrer par membre sur 7 jours
    done: int              # jours comptés pour le groupe (plafonnés par membre)
    target: int            # membres × objectif
    members_done: int      # membres ayant atteint l'objectif
    members: int

    @property
    def progress(self):
        return self.done / self.target if self.target else 0.0

    @property
    def complete(self):
        return self.target > 0 and self.done >= self.target


def group_challenge(days_7_per_member, goal=CHALLENGE_DAYS):
    """Défi de la semaine à partir des jours actifs (sur 7) de chaque membre."""
    counts = list(days_7_per_member)
    return GroupChallenge(
        goal_per_member=goal,
        done=sum(min(d, goal) for d in counts),
        target=goal * len(counts),
        members_done=sum(1 for d in counts if d >= goal),
        members=len(counts),
    )


@dataclass(frozen=True)
class GroupSummary:
    code: str
    members: pd.DataFrame        # une ligne par membre : régularité uniquement, pas de scores
    active_today: int            # membres ayant enregistré une mesure aujourd'hui
    challenges_7: int            # défis du jour accomplis par le groupe sur 7 jours
    accumulation: float          # moyenne des accumulations des membres, 0-10
    averages: dict | None        # moyenne récente du groupe par indicateur, None si trop peu de membres
    challenge: GroupChallenge = None  # défi de la semaine (jours enregistrés par membre)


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

    rows, accs, days_7_all = [], [], []
    challenges = active = 0
    for name in names:
        person = df[df["Name"] == name]
        days = {d.date() for d in person["Date"].dropna() if d.date() <= today}
        saved_today = today in days
        days_7, streak = _regularity(days, today)
        done = weekly_challenges(person, today)
        accs.append(10 * (0.5 * days_7 / 7 + 0.5 * min(streak, 7) / 7))  # cf. measure_accumulation
        challenges += done
        days_7_all.append(days_7)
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
        challenge=group_challenge(days_7_all),
    )


# --- Espace responsable de groupe (participation seulement, jamais de scores) ---

def member_days(df, code, today=None):
    """{nom: jours enregistrés (<= today)} pour les membres actuels du groupe `code`."""
    today = today or date.today()
    code = normalize_group_code(code)
    groups = current_groups(df)
    names = sorted(groups[groups == code].index) if code else []
    return {n: {d.date() for d in df[df["Name"] == n]["Date"].dropna() if d.date() <= today} for n in names}


def daily_participation(days_by_member, today=None, days=28):
    """Nombre de membres ayant enregistré chaque jour, sur les `days` derniers jours (Series date -> n)."""
    today = today or date.today()
    span = [today - timedelta(days=k) for k in range(days - 1, -1, -1)]
    return pd.Series([sum(1 for ds in days_by_member.values() if d in ds) for d in span],
                     index=pd.to_datetime(span), dtype=int)


def weekly_goal_history(days_by_member, today=None, weeks=4, goal=CHALLENGE_DAYS):
    """[(fin de semaine, GroupChallenge)] pour les `weeks` dernières périodes de 7 jours, la plus récente en dernier."""
    today = today or date.today()
    out = []
    for w in range(weeks - 1, -1, -1):
        end = today - timedelta(days=7 * w)
        counts = [sum(1 for d in ds if 0 <= (end - d).days < 7) for ds in days_by_member.values()]
        out.append((end, group_challenge(counts, goal)))
    return out


def members_to_encourage(days_by_member, today=None, min_days=3):
    """[(nom, jours depuis la dernière mesure)] pour les membres absents depuis au moins `min_days` jours."""
    today = today or date.today()
    out = []
    for name, ds in days_by_member.items():
        since = (today - max(ds)).days if ds else None
        if since is not None and since >= min_days:
            out.append((name, since))
    return sorted(out, key=lambda x: (-x[1], x[0]))
