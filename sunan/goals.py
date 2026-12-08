"""Objectifs personnels : une cible par indicateur et un nombre de jours enregistrés par semaine.

Les objectifs sont enregistrés avec chaque mesure (colonne « Goals », texte court « eff=60;def=0;coh=70;days=5 ») :
les objectifs en vigueur sont ceux de la dernière mesure enregistrée. 0 = pas d'objectif.

La progression se mesure sur les 7 derniers jours du calendrier, avec les seules mesures enregistrées :
moyenne des moyennes quotidiennes pour les indicateurs, nombre de jours enregistrés pour la régularité.
"""
from dataclasses import dataclass
from datetime import timedelta

import pandas as pd

from .scoring import INDICATORS

GOALS_COLUMN = "Goals"
WINDOW_DAYS = 7
SCORE_STEP = 5           # cibles des indicateurs : multiples de 5, de 0 (aucune) à 100
# Clé courte de chaque cible dans la colonne, dans l'ordre des indicateurs
_KEYS = {"Score_Eff": "eff", "Score_Def": "def", "Score_Coh": "coh"}


@dataclass(frozen=True)
class Goals:
    eff: int = 0
    def_s: int = 0
    coh: int = 0
    days: int = 0        # jours enregistrés sur 7

    @property
    def scores(self):
        """{colonne: cible} des indicateurs, 0 compris."""
        return {"Score_Eff": self.eff, "Score_Def": self.def_s, "Score_Coh": self.coh}

    @property
    def any(self):
        return bool(self.days or any(self.scores.values()))

    def encode(self):
        """Texte enregistré dans la feuille ; vide s'il n'y a aucun objectif."""
        if not self.any:
            return ""
        parts = [f"{_KEYS[col]}={value}" for col, value in self.scores.items()]
        return ";".join(parts + [f"days={self.days}"])

    @classmethod
    def decode(cls, text):
        """Lecture tolérante : valeurs manquantes ou invalides → 0, bornées à leur plage."""
        values = {}
        for part in str(text or "").split(";"):
            key, _, raw = part.partition("=")
            try:
                values[key.strip()] = int(float(raw))
            except ValueError:
                continue

        def score(key):
            return min(100, max(0, values.get(key, 0)))

        return cls(eff=score("eff"), def_s=score("def"), coh=score("coh"),
                   days=min(WINDOW_DAYS, max(0, values.get("days", 0))))


def latest_goals(user_df):
    """Objectifs de la dernière mesure enregistrée (Goals() s'il n'y en a pas)."""
    if user_df is None or user_df.empty or GOALS_COLUMN not in user_df:
        return Goals()
    df = user_df.dropna(subset=["Date"])
    if df.empty:
        return Goals()
    order = ["Date"] + (["Timestamp"] if "Timestamp" in df else [])
    last = df.sort_values(order, kind="stable").iloc[-1]
    return Goals.decode(last[GOALS_COLUMN])


@dataclass(frozen=True)
class GoalProgress:
    key: str             # colonne de l'indicateur, ou "days"
    label: str           # libellé arabe (traduit à l'affichage)
    current: float       # valeur sur les 7 derniers jours ; None si aucune mesure
    target: int

    @property
    def ratio(self):
        return 0.0 if self.current is None or not self.target else min(self.current / self.target, 1.0)

    @property
    def reached(self):
        return self.current is not None and self.current >= self.target


def goal_progress(user_df, goals, today):
    """Progression de chaque objectif fixé (les cibles à 0 sont ignorées), sur les 7 derniers jours."""
    start = pd.Timestamp(today - timedelta(days=WINDOW_DAYS - 1))
    end = pd.Timestamp(today)
    recent = None
    if user_df is not None and not user_df.empty:
        df = user_df.dropna(subset=["Date"])
        dates = df["Date"].dt.normalize()
        recent = df[(dates >= start) & (dates <= end)]
    has_data = recent is not None and not recent.empty
    daily = recent.groupby(recent["Date"].dt.normalize())[[c for c, _ in INDICATORS]].mean() if has_data else None

    items = []
    for col, label in INDICATORS:
        target = goals.scores[col]
        if target:
            items.append(GoalProgress(col, label, float(daily[col].mean()) if has_data else None, target))
    if goals.days:
        items.append(GoalProgress("days", "أيام الحفظ", len(daily) if has_data else 0, goals.days))
    return items
