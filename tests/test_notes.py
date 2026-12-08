import pandas as pd

from sunan import storage
from sunan.notes import MAX_NOTE_LENGTH, normalize_note, recent_notes


def test_normalize_note():
    assert normalize_note(None) == "" and normalize_note("   ") == ""
    assert normalize_note("  ساعدني   الورد\r\n\r\n\r\nعطّلني  الهاتف \x00​") == "ساعدني الورد\n\nعطّلني الهاتف"
    assert len(normalize_note("x" * 1000)) == MAX_NOTE_LENGTH


def test_recent_notes_newest_first_and_skips_empty():
    df = pd.DataFrame([
        dict(Date="2026-12-01", Timestamp="2026-12-01 08:00:00", Note="أول"),
        dict(Date="2026-12-03", Timestamp="2026-12-03 08:00:00", Note=""),
        dict(Date="2026-12-03", Timestamp="2026-12-03 21:00:00", Note="مساءً"),
        dict(Date="2026-12-02", Timestamp="2026-12-02 08:00:00", Note="  "),
    ])
    df["Date"] = pd.to_datetime(df["Date"])
    assert [(d.isoformat(), n) for d, n in recent_notes(df)] == [("2026-12-03", "مساءً"), ("2026-12-01", "أول")]
    assert recent_notes(df, limit=1) == recent_notes(df)[:1]
    assert recent_notes(pd.DataFrame()) == []


def test_note_is_saved_normalized_and_exported_only_on_request():
    from tests.test_storage import FakeSheet
    from sunan.scoring import Inputs, compute_scores
    sheet = FakeSheet([storage.ALL_COLUMNS])
    i = Inputs()
    storage.append_measure(sheet, "سيدي", i, compute_scores(i), note="=HYPERLINK(x)  ")
    df = storage.parse_history(sheet.get_all_values())
    assert df.loc[0, "Note"] == "=HYPERLINK(x)"
    assert "ملاحظة اليوم" not in storage.history_csv(df).decode("utf-8-sig")
    with_notes = storage.history_csv(df, include_notes=True).decode("utf-8-sig")
    assert "ملاحظة اليوم" in with_notes and "'=HYPERLINK(x)" in with_notes   # formule neutralisée
