"""Note du jour : une courte réflexion enregistrée avec la mesure (ce qui a aidé, ce qui a freiné).

La note est privée : elle n'apparaît ni dans les groupes ni dans le tableau du responsable. On ne l'écrit
que connecté à un compte Google, et chaque note n'est relue (application, export CSV) que par le compte qui
l'a enregistrée : posséder un nom ne donne pas accès aux notes que d'autres y auraient laissées.
"""
import unicodedata

NOTE_COLUMN = "Note"
ACCOUNT_COLUMN = "Account"   # même colonne que auth.ACCOUNT_COLUMN (empreinte du compte)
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


def own_note(row_account, account):
    """Vrai si la note d'une ligne appartient au compte `account` (jamais pour une ligne anonyme)."""
    return bool(account) and str(row_account or "").strip() == account


def recent_notes(user_df, account, limit=30):
    """[(date, note)] des notes enregistrées par `account`, de la plus récente à la plus ancienne."""
    if not account or user_df is None or user_df.empty or NOTE_COLUMN not in user_df or ACCOUNT_COLUMN not in user_df:
        return []
    df = user_df.dropna(subset=["Date"])
    df = df[df[ACCOUNT_COLUMN].map(lambda a: own_note(a, account))]
    df = df[df[NOTE_COLUMN].map(lambda v: bool(normalize_note(v)))]
    if df.empty:
        return []
    order = ["Date"] + (["Timestamp"] if "Timestamp" in df else [])
    df = df.sort_values(order, ascending=False, kind="stable").head(limit)
    return [(row["Date"].date(), normalize_note(row[NOTE_COLUMN])) for _, row in df.iterrows()]
