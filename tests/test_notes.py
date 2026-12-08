import pandas as pd

from sunan import storage
from sunan.notes import MAX_NOTE_LENGTH, normalize_note, recent_notes


def test_normalize_note():
    assert normalize_note(None) == "" and normalize_note("   ") == ""
    assert normalize_note("  ساعدني   الورد\r\n\r\n\r\nعطّلني  الهاتف \x00​") == "ساعدني الورد\n\nعطّلني الهاتف"
    assert len(normalize_note("x" * 1000)) == MAX_NOTE_LENGTH


def test_recent_notes_newest_first_and_only_those_of_the_account():
    df = pd.DataFrame([
        dict(Date="2026-12-01", Timestamp="2026-12-01 08:00:00", Note="أول", Account="me"),
        dict(Date="2026-12-03", Timestamp="2026-12-03 08:00:00", Note="", Account="me"),
        dict(Date="2026-12-03", Timestamp="2026-12-03 21:00:00", Note="مساءً", Account="me"),
        dict(Date="2026-12-02", Timestamp="2026-12-02 08:00:00", Note="  ", Account="me"),
        dict(Date="2026-12-04", Timestamp="2026-12-04 08:00:00", Note="ملاحظة مجهول", Account=""),
        dict(Date="2026-12-05", Timestamp="2026-12-05 08:00:00", Note="ملاحظة غيري", Account="other"),
    ])
    df["Date"] = pd.to_datetime(df["Date"])
    assert [(d.isoformat(), n) for d, n in recent_notes(df, "me")] == [("2026-12-03", "مساءً"), ("2026-12-01", "أول")]
    assert recent_notes(df, "me", limit=1) == recent_notes(df, "me")[:1]
    assert recent_notes(df, "") == []                       # anonyme : aucune note, pas même les anonymes
    assert recent_notes(pd.DataFrame(), "me") == []


def test_note_is_saved_normalized_and_exported_only_for_its_account():
    from tests.test_storage import FakeSheet
    from sunan.scoring import Inputs, compute_scores
    sheet = FakeSheet([storage.ALL_COLUMNS])
    i = Inputs()
    storage.append_measure(sheet, "سيدي", i, compute_scores(i), account="me", note="=HYPERLINK(x)  ")
    storage.append_measure(sheet, "سيدي", i, compute_scores(i), note="سرّ مجهول")
    df = storage.parse_history(sheet.get_all_values())
    assert df.loc[0, "Note"] == "=HYPERLINK(x)"
    assert "ملاحظة اليوم" not in storage.history_csv(df).decode("utf-8-sig")
    mine = storage.history_csv(df, notes_account="me").decode("utf-8-sig")
    assert "ملاحظة اليوم" in mine and "'=HYPERLINK(x)" in mine     # formule neutralisée
    assert "سرّ مجهول" not in mine                                  # la note d'une ligne anonyme reste cachée
    other = storage.history_csv(df, notes_account="other").decode("utf-8-sig")
    assert "HYPERLINK" not in other and "سرّ مجهول" not in other
