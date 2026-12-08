"""Bilan mensuel personnel : le mois en cours comparé au mois précédent.

Calculé sur les seules mesures enregistrées (une valeur par jour : la moyenne du jour).
Le mois en cours est partiel : la régularité se compare en taux (jours enregistrés / jours écoulés).
"""
import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from .i18n import tr
from .scoring import INDICATORS

MONTH_NAMES = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
               "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


@dataclass(frozen=True)
class MonthStats:
    year: int
    month: int
    days_saved: int        # jours avec au moins une mesure
    days_elapsed: int      # jours du mois écoulés (tout le mois s'il est terminé)
    averages: dict         # {colonne: moyenne des moyennes quotidiennes}, vide si aucun jour
    sunna_done: int        # jours où la sunna du jour a été accomplie
    best_streak: int       # plus longue série de jours consécutifs dans le mois

    @property
    def label(self):
        return f"{tr(MONTH_NAMES[self.month - 1])} {self.year}"

    @property
    def rate(self):
        """Taux de régularité, 0-1."""
        return self.days_saved / self.days_elapsed if self.days_elapsed else 0.0


@dataclass(frozen=True)
class MonthlyReview:
    current: MonthStats
    previous: MonthStats

    def delta(self, col):
        """Écart de moyenne avec le mois précédent, ou None si l'un des deux mois n'a pas de mesure."""
        if col in self.current.averages and col in self.previous.averages:
            return self.current.averages[col] - self.previous.averages[col]
        return None

    @property
    def most_improved(self):
        """(colonne, libellé, écart) de l'indicateur le plus amélioré, ou None si aucun n'a progressé."""
        best = None
        for col, label in INDICATORS:
            d = self.delta(col)
            if d is not None and d >= 0.5 and (best is None or d > best[2]):
                best = (col, label, d)
        return best


def _previous_month(year, month):
    return (year - 1, 12) if month == 1 else (year, month - 1)


def month_stats(user_df, year, month, today):
    """Statistiques du mois (year, month), jusqu'à `today` inclus."""
    first = date(year, month, 1)
    last = date(year, month, calendar.monthrange(year, month)[1])
    end = min(last, today)
    elapsed = max((end - first).days + 1, 0)

    averages, days, sunna = {}, [], 0
    if user_df is not None and not user_df.empty:
        df = user_df.dropna(subset=["Date"])
        day = df["Date"].dt.date
        df = df[(day >= first) & (day <= end)]
        if not df.empty:
            cols = [c for c, _ in INDICATORS]
            daily = df.groupby(df["Date"].dt.date)[cols].mean()
            averages = {c: float(daily[c].mean()) for c in cols}
            days = sorted(daily.index)
            if "daily_done" in df:
                done = df[df["daily_done"].astype(str) == "True"]
                sunna = done["Date"].dt.date.nunique()

    best = run = 0
    for k, d in enumerate(days):
        run = run + 1 if k and d - days[k - 1] == timedelta(days=1) else 1
        best = max(best, run)
    return MonthStats(year, month, len(days), elapsed, averages, sunna, best)


def monthly_review(user_df, today):
    """Mois en cours (jusqu'à aujourd'hui) et mois précédent (complet)."""
    prev_year, prev_month = _previous_month(today.year, today.month)
    return MonthlyReview(
        current=month_stats(user_df, today.year, today.month, today),
        previous=month_stats(user_df, prev_year, prev_month, today),
    )
