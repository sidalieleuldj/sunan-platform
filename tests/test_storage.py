from datetime import datetime

import pytest

from sunan import storage
from sunan.scoring import FORMULA_VERSION, Inputs, compute_scores

NOW = datetime(2026, 12, 7, 14, 30, 0)


class FakeSheet:
    def __init__(self, rows):
        self.rows = [list(r) for r in rows]

    def row_values(self, n):
        return list(self.rows[n - 1]) if len(self.rows) >= n else []

    def update(self, range_name, values):
        assert range_name == "A1"
        if self.rows:
            self.rows[0] = list(values[0])
        else:
            self.rows.append(list(values[0]))

    def append_row(self, row, value_input_option=None):
        self.rows.append(list(row))

    def get_all_values(self):
        return [list(r) for r in self.rows]

    def delete_rows(self, start, end=None):
        end = end or start
        assert 2 <= start <= end <= len(self.rows), (start, end)
        del self.rows[start - 1:end]


def test_parse_history_old_and_new_rows():
    rows = [
        storage.BASE_COLUMNS,
        [" سيدي ", "2026-01-01", "40,5", "30", "50", "x"],     # ancien format, virgule décimale
        ["autre", "2026-01-02", "60", "abc", "50", "x", "extra"],
        ["", "", "", "", "", ""],                                # ligne vide ignorée
    ]
    df = storage.parse_history(rows)
    assert list(df.columns) == storage.ALL_COLUMNS
    assert list(df["Name"]) == ["سيدي", "autre"]
    assert df["Score_Eff"].tolist() == [40.5, 60.0]
    assert df["Score_Def"].tolist() == [30.0, 0.0]
    assert str(df["Date"].dtype).startswith("datetime64")


def test_parse_history_empty():
    assert storage.parse_history([]).empty
    assert storage.parse_history([storage.BASE_COLUMNS]).empty


def test_build_row_contains_all_inputs():
    inputs = Inputs(team=True, projects=3)
    row = storage.build_row("سيدي", inputs, compute_scores(inputs), NOW)
    assert len(row) == len(storage.ALL_COLUMNS)
    record = dict(zip(storage.ALL_COLUMNS, row))
    assert record["Date"] == "2026-12-07"
    assert record["Timestamp"] == "2026-12-07 14:30:00"
    assert record["Formula_Version"] == str(FORMULA_VERSION)
    assert record["team"] == "True" and record["projects"] == "3"


def test_append_measure_upgrades_old_header_and_roundtrips():
    sheet = FakeSheet([storage.BASE_COLUMNS, ["ancien", "2026-01-01", "10", "10", "10", "x"]])
    inputs = Inputs()
    storage.append_measure(sheet, "سيدي", inputs, compute_scores(inputs), NOW)
    assert sheet.rows[0] == storage.ALL_COLUMNS
    df = storage.parse_history(sheet.get_all_values())
    assert list(df["Name"]) == ["ancien", "سيدي"]
    assert df.loc[1, "Score_Eff"] == 12.6
    assert df.loc[1, "d_hours"] == "4.0"


def test_append_measure_on_empty_sheet_writes_header():
    sheet = FakeSheet([])
    inputs = Inputs()
    storage.append_measure(sheet, "سيدي", inputs, compute_scores(inputs), NOW)
    assert sheet.rows[0] == storage.ALL_COLUMNS and len(sheet.rows) == 2


def test_append_measure_refuses_unknown_header():
    import pytest
    sheet = FakeSheet([["foo", "bar"]])
    with pytest.raises(ValueError):
        storage.append_measure(sheet, "x", Inputs(), compute_scores(Inputs()), NOW)
    assert len(sheet.rows) == 1  # rien n'a été écrit


def test_append_measure_upgrades_header_from_previous_version():
    """Une feuille déjà au format v2 (sans `days_recorded`) reçoit le nouvel en-tête complet."""
    v2_header = [c for c in storage.ALL_COLUMNS if c != "days_recorded"]
    sheet = FakeSheet([v2_header, ["ancien", "2026-01-01", "10", "10", "10", "x"]])
    inputs = Inputs(days_recorded=2)
    storage.append_measure(sheet, "سيدي", inputs, compute_scores(inputs), NOW)
    assert sheet.rows[0] == storage.ALL_COLUMNS
    df = storage.parse_history(sheet.get_all_values())
    assert df.loc[1, "days_recorded"] == "2"
    assert df.loc[0, "days_recorded"] == ""  # anciennes lignes : colonne vide


def test_group_is_saved_at_the_end_and_normalized():
    sheet = FakeSheet([storage.ALL_COLUMNS])
    inputs = Inputs()
    storage.append_measure(sheet, "سيدي", inputs, compute_scores(inputs), NOW, group="  Fariq  NOUR ")
    # Nouvelles colonnes toujours ajoutées à la fin : les anciennes lignes restent lisibles par position
    assert storage.ALL_COLUMNS[-4:] == ["Group", "Account", "Goals", "Note"]
    saved = dict(zip(storage.ALL_COLUMNS, sheet.rows[-1]))
    assert saved["Group"] == "fariq nour" and saved["Account"] == ""
    df = storage.parse_history(sheet.get_all_values())
    assert df.loc[0, "Group"] == "fariq nour"


def _acc_row(name, day, account=""):
    base = [name, day, "50", "50", "50", "x"]
    width = len(storage.ALL_COLUMNS)
    row = (base + [""] * width)[:width]
    row[storage.ALL_COLUMNS.index("Account")] = account
    return row


def test_delete_account_removes_its_rows_and_anonymous_rows_of_its_names():
    sheet = FakeSheet([
        storage.ALL_COLUMNS,
        _acc_row("علي", "2026-01-01"),            # anonyme, nom ensuite réservé par A
        _acc_row("autre", "2026-01-01"),
        _acc_row("علي", "2026-01-02", "A"),
        _acc_row(" علي ", "2026-01-03", "A"),
        _acc_row("مريم", "2026-01-03", "B"),
        _acc_row("libre", "2026-01-04"),
        _acc_row("مريم", "2026-01-05", "A"),      # nom possédé par B : seule la ligne de A part
    ])
    assert storage.account_row_numbers(sheet.get_all_values(), "A") == [2, 4, 5, 8]
    assert storage.delete_account(sheet, "A") == 4
    names = [(r[0], r[storage.ALL_COLUMNS.index("Account")]) for r in sheet.rows[1:]]
    assert names == [("autre", ""), ("مريم", "B"), ("libre", "")]
    assert storage.delete_account(sheet, "A") == 0


def test_delete_account_needs_an_account_and_old_rows_are_safe():
    sheet = FakeSheet([storage.BASE_COLUMNS, ["سيدي", "2026-01-01", "40", "30", "50", "x"]])
    assert storage.account_row_numbers(sheet.get_all_values(), "A") == []
    with pytest.raises(ValueError):
        storage.delete_account(sheet, "")
    assert len(sheet.rows) == 2


def test_ranges_are_contiguous_and_bottom_up():
    assert storage._ranges([2, 3, 4, 7, 9, 10]) == [(9, 10), (7, 7), (2, 4)]
    assert storage._ranges([]) == []


def test_concurrent_deletions_never_touch_other_users_rows():
    """Deux suppressions en parallèle (scénario de la revue) : les mesures de C restent intactes."""
    import threading

    sheet = FakeSheet([
        storage.ALL_COLUMNS,
        _acc_row("b", "2026-01-01", "B"),
        _acc_row("a", "2026-01-01", "A"),
        _acc_row("c", "2026-01-01", "C"),
    ])
    real_read = sheet.get_all_values
    a_has_read, b_done = threading.Event(), threading.Event()

    def read_then_wait():
        rows = real_read()
        if threading.current_thread().name == "A" and not a_has_read.is_set():
            a_has_read.set()
            b_done.wait(1)  # laisse B tenter sa suppression pendant que A a ses numéros de ligne
        return rows

    sheet.get_all_values = read_then_wait
    ta = threading.Thread(target=storage.delete_account, args=(sheet, "A"), name="A")
    ta.start()
    a_has_read.wait(1)
    tb = threading.Thread(target=lambda: (storage.delete_account(sheet, "B"), b_done.set()), name="B")
    tb.start()
    ta.join(5); tb.join(5)
    assert [r[0] for r in sheet.rows[1:]] == ["c"]


def test_history_csv_is_readable_and_has_no_account():
    import io
    import pandas as pd
    rows = [storage.ALL_COLUMNS,
            _acc_row("سيدي", "2026-12-02", "A"),
            _acc_row("سيدي", "2026-12-01", "A")]
    df = storage.parse_history(rows)
    data = storage.history_csv(df)
    assert data.startswith(b"\xef\xbb\xbf")                     # BOM : Excel lit l'arabe correctement
    back = pd.read_csv(io.BytesIO(data), encoding="utf-8-sig", dtype=str)
    assert list(back["التاريخ"]) == ["2026-12-01", "2026-12-02"]
    assert "الفعالية" in back.columns and "رمز المجموعة" in back.columns
    assert "Account" not in back.columns and "A" not in data.decode("utf-8-sig").split("\n")[1].split(",")
    assert set(storage.INPUT_COLUMNS) <= {c for c, _ in storage.EXPORT_COLUMNS}   # toutes les entrées du calcul
    assert len(storage.history_csv(df.iloc[0:0]).decode("utf-8-sig").strip().splitlines()) == 1   # en-tête seul


def test_history_csv_neutralizes_formulas_but_keeps_numbers():
    import io
    import pandas as pd
    df = storage.parse_history([storage.ALL_COLUMNS, _acc_row("سيدي", "2026-12-01", "A")])
    df[storage.GROUP_COLUMN] = "=1+1"
    df["Score_Eff"] = -3.5
    back = pd.read_csv(io.BytesIO(storage.history_csv(df)), encoding="utf-8-sig", dtype=str)
    assert back["رمز المجموعة"][0] == "'=1+1"
    assert back["الفعالية"][0] == "-3.5"
