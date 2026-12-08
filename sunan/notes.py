"""Note du jour : une courte réflexion enregistrée avec la mesure (ce qui a aidé, ce qui a freiné).

La note est privée : elle n'apparaît ni dans les groupes ni dans le tableau du responsable, et on ne la
relit dans l'application, ou dans l'export CSV, que connecté au compte Google qui possède le nom
(un nom non protégé peut être tapé par n'importe qui).
"""
import unicodedata

NOTE_COLUMN = "Note"
MAX_NOTE_LENGTH = 280


def normalize_note(text):
    """Texte enregistré : sans caractères de contrôle (sauf retours à la ligne), espaces réduits, 280 caractères au plus."""
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch for ch in text if ch == "\n" or unicodedata.category(ch)[0] != "C")
    lines = [" ".join(line.split()) for line in text.split("\n")]
    # Au plus une ligne vide entre deux paragraphes
    kept = []
    for line in lines:
        if line or (kept and kept[-1]):
            kept.append(line)
    return "\n".join(kept).strip()[:MAX_NOTE_LENGTH].strip()


def recent_notes(user_df, limit=30):
    """[(date, note)] des mesures enregistrées avec une note, de la plus récente à la plus ancienne."""
    if user_df is None or user_df.empty or NOTE_COLUMN not in user_df:
        return []
    df = user_df.dropna(subset=["Date"])
    df = df[df[NOTE_COLUMN].map(lambda v: bool(normalize_note(v)))]
    if df.empty:
        return []
    order = ["Date"] + (["Timestamp"] if "Timestamp" in df else [])
    df = df.sort_values(order, ascending=False, kind="stable").head(limit)
    return [(row["Date"].date(), normalize_note(row[NOTE_COLUMN])) for _, row in df.iterrows()]
