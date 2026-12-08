from datetime import date, datetime, time, timedelta

from sunan import reminder

TODAY = date(2026, 12, 8)


def test_day_status_saved_today():
    st = reminder.day_status([TODAY, TODAY - timedelta(days=1)], TODAY)
    assert st.saved_today and st.streak == 2 and not st.streak_at_risk


def test_day_status_streak_at_risk_until_saved():
    st = reminder.day_status([TODAY - timedelta(days=1), TODAY - timedelta(days=2)], TODAY)
    assert not st.saved_today and st.streak == 2 and st.streak_at_risk and st.total_days == 2


def test_day_status_broken_streak_and_empty_history():
    st = reminder.day_status([TODAY - timedelta(days=3)], TODAY)
    assert st.streak == 0 and not st.streak_at_risk
    empty = reminder.day_status([], TODAY)
    assert empty.total_days == 0 and not empty.saved_today and not empty.streak_at_risk


def _unfold(data):
    text = data.decode("utf-8")
    assert "\r\n" in text and "\n" not in text.replace("\r\n", "")   # fins de ligne CRLF seulement
    return text.replace("\r\n ", "").split("\r\n")


def test_ics_is_a_daily_floating_event_with_alarm():
    data = reminder.ics_calendar(time(21, 30), "https://sunan.example.app", start=TODAY,
                                 stamp=datetime(2026, 12, 8, 10, 0, 0))
    lines = _unfold(data)
    assert lines[0] == "BEGIN:VCALENDAR" and lines[-2] == "END:VCALENDAR" and lines[-1] == ""
    assert "DTSTART:20261208T213000" in lines and "DTEND:20261208T214000" in lines   # sans Z : heure locale
    assert "RRULE:FREQ=DAILY" in lines and "BEGIN:VALARM" in lines and "TRIGGER:PT0M" in lines
    assert "URL:https://sunan.example.app" in lines
    desc = [line for line in lines if line.startswith("DESCRIPTION:احفظ")][0]
    assert "\\nhttps://sunan.example.app" in desc


def test_ics_lines_are_folded_to_75_bytes():
    data = reminder.ics_calendar(start=TODAY, app_url="https://example.app/" + "x" * 120)
    assert all(len(line.encode("utf-8")) <= 75 for line in data.decode("utf-8").split("\r\n"))
    assert "x" * 120 in "".join(_unfold(data))


def test_ics_event_near_midnight_ends_next_day():
    lines = _unfold(reminder.ics_calendar(time(23, 55), start=TODAY))
    assert "DTEND:20261209T000500" in lines and not any(line.startswith("URL:") for line in lines)


def test_escape():
    assert reminder._escape("a,b;c\\d\ne") == "a\\,b\;c\\\\d\\ne"


def test_calendar_in_english():
    text = reminder.ics_calendar(time(7, 0), start=date(2026, 3, 1), lang="en").decode()
    assert "SUMMARY:🕌 Today's check-in — Sunan Platform" in text
    assert "Time for today's check-in" in text
    assert not any("؀" <= ch <= "ۿ" for ch in text)
