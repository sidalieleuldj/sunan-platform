from sunan import storage
from sunan.history import HistoryCache


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def _row(name, day="2026-12-01"):
    return ([name, day, "50", "40", "60", "x"] + [""] * len(storage.ALL_COLUMNS))[:len(storage.ALL_COLUMNS)]


def _reader(rows):
    calls = {"n": 0}

    def read():
        calls["n"] += 1
        return [list(r) for r in rows]
    read.calls = calls
    return read


def test_reads_once_within_ttl_and_again_after():
    clock = Clock()
    rows = [storage.ALL_COLUMNS, _row("a")]
    read = _reader(rows)
    cache = HistoryCache(ttl=300, clock=clock)
    df = cache.frame(read)
    assert list(df["Name"]) == ["a"]
    assert cache.frame(read) is df and read.calls["n"] == 1      # même objet, pas d'analyse
    clock.t = 299
    cache.rows(read)
    assert read.calls["n"] == 1
    clock.t = 300
    cache.frame(read)
    assert read.calls["n"] == 2 and cache.reads == 2


def test_saved_row_is_added_without_reading_the_sheet():
    clock = Clock()
    read = _reader([storage.ALL_COLUMNS, _row("a")])
    cache = HistoryCache(clock=clock)
    cache.frame(read)
    clock.t = 10
    since = cache.now()
    cache.add_row(_row("b"), since)
    assert list(cache.frame(read)["Name"]) == ["a", "b"]
    assert read.calls["n"] == 1
    assert cache.rows(read)[-1][0] == "b"


def test_reload_during_save_drops_the_cache_instead_of_duplicating():
    clock = Clock()
    rows = [storage.ALL_COLUMNS, _row("a")]
    read = _reader(rows)
    cache = HistoryCache(ttl=5, clock=clock)
    cache.frame(read)
    clock.t = 10
    since = cache.now()
    rows.append(_row("b"))      # écrit dans la feuille…
    cache.frame(read)           # …une autre session recharge (TTL dépassé) et voit déjà la ligne
    cache.add_row(_row("b"), since)
    assert list(cache.frame(read)["Name"]) == ["a", "b"]      # pas de doublon
    assert read.calls["n"] == 3


def test_old_header_or_empty_cache_is_reloaded():
    clock = Clock()
    read = _reader([storage.BASE_COLUMNS, _row("a")[:6]])
    cache = HistoryCache(clock=clock)
    cache.frame(read)
    clock.t = 1
    cache.add_row(_row("b"), 0.5)          # l'en-tête vient d'être complété dans la feuille
    cache.frame(read)
    assert read.calls["n"] == 2

    empty = HistoryCache(clock=clock)
    empty.add_row(_row("b"), 0)            # rien en cache : rien à compléter
    assert list(empty.frame(read)["Name"]) == ["a"]


def test_invalidate_and_errors_are_not_cached():
    clock = Clock()
    cache = HistoryCache(clock=clock)

    def broken():
        raise RuntimeError("quota")
    try:
        cache.frame(broken)
    except RuntimeError:
        pass
    read = _reader([storage.ALL_COLUMNS, _row("a")])
    assert list(cache.frame(read)["Name"]) == ["a"]
    cache.invalidate()
    cache.frame(read)
    assert read.calls["n"] == 2


def test_concurrent_saves_keep_the_sheet_order():
    """Scénario de la revue : A écrit avant B mais sa réponse arrive après celle de B."""
    import threading

    sheet = [storage.ALL_COLUMNS, _row("x")]
    read = _reader(sheet)
    cache = HistoryCache()
    cache.frame(read)
    a_written, b_started = threading.Event(), threading.Event()

    def write_a():
        sheet.append(_row("a"))
        a_written.set()
        b_started.wait(0.5)       # réponse de A retardée pendant que B essaie d'écrire
        return _row("a")

    def write_b():
        b_started.set()
        sheet.append(_row("b"))
        return _row("b")

    ta = threading.Thread(target=cache.write, args=(write_a,))
    ta.start()
    a_written.wait(1)
    tb = threading.Thread(target=cache.write, args=(write_b,))
    tb.start()
    ta.join(5); tb.join(5)
    assert [r[0] for r in sheet[1:]] == ["x", "a", "b"]
    assert list(cache.frame(read)["Name"]) == ["x", "a", "b"]


def test_failed_write_drops_the_cache():
    read = _reader([storage.ALL_COLUMNS, _row("a")])
    cache = HistoryCache()
    cache.frame(read)

    def boom():
        raise RuntimeError("quota")
    try:
        cache.write(boom)
    except RuntimeError:
        pass
    cache.frame(read)
    assert read.calls["n"] == 2
