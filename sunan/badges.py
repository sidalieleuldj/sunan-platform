"""Badges d'assiduité, calculés à partir des jours où une mesure a été enregistrée.

Deux familles :
- continuité : la plus longue série de jours consécutifs (une fois obtenu, un badge reste acquis) ;
- accumulation : le nombre total de jours enregistrés.

Seuls les jours enregistrés comptent : l'analyse du jour compte une fois sauvegardée.
"""
from dataclasses import dataclass
from datetime import date, timedelta

from .i18n import tr


@dataclass(frozen=True)
class Badge:
    key: str
    icon: str
    name: str
    threshold: int   # jours
    family: str      # "streak" (série) ou "total" (cumul)

    @property
    def label(self):
        return f"{self.icon} {tr(self.name)}"


STREAK_BADGES = (
    Badge("streak_3", "🌱", "بذرة الثبات", 3, "streak"),
    Badge("streak_7", "🔥", "أسبوع كامل", 7, "streak"),
    Badge("streak_14", "⭐", "أسبوعان متتاليان", 14, "streak"),
    Badge("streak_30", "🏅", "شهر من الثبات", 30, "streak"),
    Badge("streak_40", "🕌", "الأربعون", 40, "streak"),
)
TOTAL_BADGES = (
    Badge("total_10", "🧱", "عشر لبنات", 10, "total"),
    Badge("total_50", "🏛️", "خمسون يوماً", 50, "total"),
    Badge("total_100", "🌳", "مئة يوم", 100, "total"),
)
ALL_BADGES = STREAK_BADGES + TOTAL_BADGES


@dataclass(frozen=True)
class BadgeStatus:
    earned: tuple          # badges obtenus, dans l'ordre de ALL_BADGES
    best_streak: int       # plus longue série
    current_streak: int    # série en cours (se terminant aujourd'hui ou hier)
    total_days: int
    next_streak: Badge = None   # prochain badge de série, ou None si tous obtenus
    next_total: Badge = None


def _days(saved_dates, today):
    days = {d.date() if hasattr(d, "date") else d for d in saved_dates if d is not None and d == d}
    return {d for d in days if isinstance(d, date) and d <= today}


def best_streak(days):
    best = run = 0
    previous = None
    for d in sorted(days):
        run = run + 1 if previous is not None and d - previous == timedelta(days=1) else 1
        best = max(best, run)
        previous = d
    return best


def current_streak(days, today):
    """Série en cours : elle se termine aujourd'hui, ou hier si rien n'est encore enregistré aujourd'hui."""
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def badge_status(saved_dates, today=None):
    today = today or date.today()
    days = _days(saved_dates, today)
    best, total = best_streak(days), len(days)
    earned = tuple(b for b in ALL_BADGES if (best if b.family == "streak" else total) >= b.threshold)
    next_streak = next((b for b in STREAK_BADGES if best < b.threshold), None)
    next_total = next((b for b in TOTAL_BADGES if total < b.threshold), None)
    return BadgeStatus(earned, best, current_streak(days, today), total, next_streak, next_total)


def badges_if_saved_today(saved_dates, today=None):
    """Badges que l'enregistrement d'aujourd'hui ferait gagner (tuple vide s'il n'y en a pas)."""
    today = today or date.today()
    before = badge_status(saved_dates, today).earned
    after = badge_status(list(saved_dates) + [today], today).earned
    return tuple(b for b in after if b not in before)
