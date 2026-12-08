"""Cache de l'historique, partagé par toutes les sessions d'un processus serveur.

Avant : chaque visite relisait la feuille au plus toutes les 5 minutes, mais chaque sauvegarde
vidait le cache (relecture complète de la feuille par Google Sheets) et chaque interaction
ré-analysait toutes les lignes avec pandas.

Maintenant :
- la feuille est lue au plus une fois par `ttl` secondes (ou après une suppression) ;
- une sauvegarde ajoute sa ligne au cache, sans relire la feuille ;
- le DataFrame analysé est gardé : une interaction ne coûte plus d'analyse.

Le DataFrame renvoyé est partagé entre les sessions : ne jamais le modifier sur place.
"""
import threading
import time

from .storage import ALL_COLUMNS, parse_history

DEFAULT_TTL = 300  # secondes : délai maximal pour voir une modification faite hors de l'application


class HistoryCache:
    def __init__(self, ttl=DEFAULT_TTL, clock=time.monotonic):
        self.ttl = ttl
        self._clock = clock
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()  # une écriture à la fois (voir write)
        self._rows = None      # valeurs brutes de la feuille, en-tête inclus
        self._df = None        # DataFrame analysé (partagé, lecture seule)
        self._loaded_at = None
        self.reads = 0         # nombre de lectures complètes de la feuille (suivi et tests)

    def _fresh(self):
        return self._rows is not None and self._clock() - self._loaded_at < self.ttl

    def _load(self, read_rows):
        rows = [list(r) for r in read_rows()]
        self.reads += 1
        self._rows, self._df, self._loaded_at = rows, parse_history(rows), self._clock()

    def rows(self, read_rows):
        """Valeurs brutes (copie). `read_rows()` lit la feuille ; ses exceptions sont propagées."""
        with self._lock:
            if not self._fresh():
                self._load(read_rows)
            return [list(r) for r in self._rows]

    def frame(self, read_rows):
        """DataFrame de l'historique (partagé : ne pas le modifier)."""
        with self._lock:
            if not self._fresh():
                self._load(read_rows)
            return self._df

    def now(self):
        """Heure du cache, à noter juste avant d'écrire dans la feuille (voir add_row)."""
        return self._clock()

    def add_row(self, row, written_since):
        """Ajoute une ligne venant d'être enregistrée, sans relire la feuille.

        `written_since` : valeur de `now()` prise avant l'écriture. Si le cache a été rechargé
        depuis (par une autre session), la ligne y est peut-être déjà : on l'oublie plutôt que
        de risquer un doublon. De même si le cache est vide ou si l'en-tête vient d'être
        complété (ancien format) : la prochaine lecture reprendra la feuille telle qu'elle est.
        """
        with self._lock:
            stale = (self._rows is None or not self._rows or self._loaded_at >= written_since
                     or self._rows[0][:len(ALL_COLUMNS)] != ALL_COLUMNS)
            if stale:
                self._rows = self._df = self._loaded_at = None
                return
            self._rows.append(list(row))
            self._df = parse_history(self._rows)

    def write(self, do_write):
        """Écrit dans la feuille (`do_write()` retourne la ligne écrite) puis l'ajoute au cache.

        Les écritures passent une par une : sinon deux sauvegardes simultanées pourraient se
        terminer dans l'ordre inverse de celui de la feuille, et le cache les rangerait mal
        (dernier groupe, dernière mesure). Les lectures ne sont pas bloquées pendant l'écriture.
        En cas d'erreur, le cache est vidé (l'écriture a peut-être eu lieu) et l'erreur propagée.
        """
        with self._write_lock:
            since = self.now()
            try:
                row = do_write()
            except Exception:
                self.invalidate()
                raise
            self.add_row(row, since)
            return row

    def invalidate(self):
        with self._lock:
            self._rows = self._df = self._loaded_at = None
