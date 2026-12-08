"""Rappel quotidien : état du jour (bandeau) et fichier d'agenda (.ics) répété chaque jour.

Aucun envoi de courriel ni serveur : le rappel du téléphone vient de l'agenda de la personne,
qui importe une fois l'événement répété ; le bandeau, lui, s'affiche à chaque visite.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from sunan.badges import _days, current_streak

DEFAULT_TIME = time(20, 0)
EVENT_MINUTES = 10
REMINDER_UID = "daily-reminder@sunan-platform"


@dataclass(frozen=True)
class DayStatus:
    saved_today: bool
    streak: int          # série en cours (terminée aujourd'hui, ou hier si rien n'est encore enregistré)
    total_days: int

    @property
    def streak_at_risk(self):
        """Une série existe et se rompra si rien n'est enregistré aujourd'hui."""
        return not self.saved_today and self.streak > 0


def day_status(saved_dates, today):
    days = _days(saved_dates, today)
    return DayStatus(saved_today=today in days, streak=current_streak(days, today), total_days=len(days))


def _escape(text):
    """Échappement d'une valeur texte iCalendar (RFC 5545, 3.3.11)."""
    return (str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def _fold(line):
    """Coupe une ligne à 75 octets au plus, sans couper un caractère UTF-8 (RFC 5545, 3.1)."""
    out, current = [], ""
    for ch in line:
        limit = 75 if not out else 74   # les lignes de continuation commencent par une espace
        if len((current + ch).encode("utf-8")) > limit:
            out.append(current)
            current = ch
        else:
            current += ch
    out.append(current)
    return "\r\n ".join(out)


# Textes de l'événement : (titre, description, alarme) par langue
_TEXTS = {
    "ar": ("🕌 قياس اليوم — منصة السُّنَن", "احفظ قياسك اليوم لتحافظ على سلسلتك وترتفع تراكميتك.", "حان وقت قياس اليوم"),
    "en": ("🕌 Today's check-in — Sunan Platform", "Save today's measurement to keep your streak and raise your accumulation.",
           "Time for today's check-in"),
}


def ics_calendar(at=DEFAULT_TIME, app_url="", start=None, stamp=None, lang="ar"):
    """Octets d'un agenda .ics : un événement chaque jour à l'heure `at`, avec une alarme.

    L'heure est « flottante » (sans fuseau) : elle reste la même heure locale où que soit la personne.
    """
    start = start or date.today()
    stamp = stamp or datetime.now(timezone.utc)
    begin = datetime.combine(start, at.replace(second=0, microsecond=0))
    end = begin + timedelta(minutes=EVENT_MINUTES)
    en = lang == "en"
    summary, description, alarm = _TEXTS["en" if en else "ar"]
    if app_url:
        description += f"\n{app_url}"
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//Sunan Platform//Daily reminder//{'EN' if en else 'AR'}", "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{REMINDER_UID}",
        f"DTSTAMP:{stamp:%Y%m%dT%H%M%SZ}",
        f"DTSTART:{begin:%Y%m%dT%H%M%S}",
        f"DTEND:{end:%Y%m%dT%H%M%S}",
        "RRULE:FREQ=DAILY",
        f"SUMMARY:{_escape(summary)}",
        f"DESCRIPTION:{_escape(description)}",
    ]
    if app_url:
        lines.append(f"URL:{app_url}")
    lines += [
        "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_escape(alarm)}", "TRIGGER:PT0M", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return ("\r\n".join(_fold(line) for line in lines) + "\r\n").encode("utf-8")
