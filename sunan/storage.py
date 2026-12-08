"""Lecture / écriture de l'historique dans Google Sheets.

Les fonctions de conversion sont pures (testables sans réseau) ; seule
`open_sheet` parle à Google.

Format de la feuille : les 6 premières colonnes sont celles d'origine, pour rester
compatible avec les lignes déjà enregistrées ; les colonnes suivantes ajoutent
toutes les réponses, afin de pouvoir recalculer les scores si les formules évoluent.
"""
import threading
from datetime import datetime

import pandas as pd

from .auth import ACCOUNT_COLUMN
from .goals import GOALS_COLUMN
from .groups import GROUP_COLUMN, normalize_group_code
from .notes import NOTE_COLUMN, normalize_note, own_note
from .scoring import FORMULA_VERSION, Inputs, Scores, normalize_user_name

SHEET_KEY = "1uXX-R40l8JQrPX8lcAxWbzxeeSs8Q5zaMF_DZ-R8TmE"

BASE_COLUMNS = ['Name', 'Date', 'Score_Eff', 'Score_Def', 'Score_Coh', 'Diagnosis']
INPUT_COLUMNS = list(Inputs().to_dict().keys())
# Nouvelles colonnes : toujours ajoutées à la fin, la lecture se fait par position.
EXTRA_COLUMNS = ['Timestamp', 'Formula_Version'] + INPUT_COLUMNS + [GROUP_COLUMN, ACCOUNT_COLUMN, GOALS_COLUMN, NOTE_COLUMN]
ALL_COLUMNS = BASE_COLUMNS + EXTRA_COLUMNS
SCORE_COLUMNS = ['Score_Eff', 'Score_Def', 'Score_Coh']


def open_sheet(creds_info, key=SHEET_KEY):
    """Ouvre la première feuille du classeur avec un compte de service."""
    import gspread  # import local : les tests des fonctions pures n'en ont pas besoin

    creds_info = dict(creds_info)
    creds_info["private_key"] = creds_info["private_key"].replace("\\n", "\n")
    client = gspread.service_account_from_dict(creds_info)
    return client.open_by_key(key).sheet1


def _to_number(series):
    return pd.to_numeric(series.astype(str).str.replace(',', '.'), errors='coerce')


def parse_history(rows):
    """Transforme les valeurs brutes de la feuille (en-tête inclus) en DataFrame.

    Accepte les anciennes lignes à 6 colonnes comme les nouvelles, plus longues.
    """
    if not rows or len(rows) <= 1:
        return pd.DataFrame(columns=ALL_COLUMNS)
    width = len(ALL_COLUMNS)
    data = [(list(r) + [''] * width)[:width] for r in rows[1:]]
    df = pd.DataFrame(data, columns=ALL_COLUMNS)
    df['Name'] = df['Name'].map(normalize_user_name)
    df = df[df['Name'] != '']
    df[GROUP_COLUMN] = df[GROUP_COLUMN].map(normalize_group_code)
    for c in SCORE_COLUMNS:
        df[c] = _to_number(df[c]).fillna(0)
    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
    return df.reset_index(drop=True)


def build_row(user_name, inputs: Inputs, scores: Scores, now=None, group="", account="", goals="", note=""):
    """Ligne à ajouter dans la feuille, dans l'ordre de ALL_COLUMNS (`goals` : goals.Goals.encode())."""
    now = now or datetime.now()
    values = inputs.to_dict()
    return [
        user_name, now.strftime("%Y-%m-%d"),
        str(scores.eff), str(scores.def_s), str(scores.coh), scores.diag,
        now.strftime("%Y-%m-%d %H:%M:%S"), str(FORMULA_VERSION),
    ] + [str(values[c]) for c in INPUT_COLUMNS] + [normalize_group_code(group), account, goals, normalize_note(note)]


def ensure_header(sheet):
    """Complète la ligne d'en-tête si la feuille utilise encore l'ancien format."""
    header = sheet.row_values(1)
    if header[:len(ALL_COLUMNS)] != ALL_COLUMNS:
        if header and header[:len(BASE_COLUMNS)] != BASE_COLUMNS:
            raise ValueError(f"En-tête inattendu dans la feuille : {header}")
        sheet.update(range_name="A1", values=[ALL_COLUMNS])


def append_measure(sheet, user_name, inputs: Inputs, scores: Scores, now=None, group="", account="", goals="", note=""):
    """Enregistre une mesure et retourne la ligne écrite.

    `account` : empreinte du compte connecté (voir auth.account_id), "" si anonyme.
    """
    ensure_header(sheet)
    row = build_row(user_name, inputs, scores, now, group, account, goals, note)
    sheet.append_row(row, value_input_option="RAW")
    return row


def account_row_numbers(rows, account, owned=None):
    """Numéros de ligne (1 = en-tête) des mesures d'un compte, dans les valeurs brutes de la feuille.

    Appartiennent au compte : les lignes enregistrées avec ce compte, et les lignes anonymes
    des noms qu'il possède (elles lui sont attribuées dans l'application, voir auth.name_owner).
    """
    if not account or not rows or len(rows) <= 1:
        return []
    if owned is None:
        owned = owned_names(rows, account)
    acc_idx = ALL_COLUMNS.index(ACCOUNT_COLUMN)
    numbers = []
    for n, raw in enumerate(rows[1:], start=2):
        r = list(raw) + [''] * len(ALL_COLUMNS)
        acc = str(r[acc_idx]).strip()
        if acc == account or (acc == "" and normalize_user_name(r[0]) in owned):
            numbers.append(n)
    return numbers


def owned_names(rows, account):
    """Noms possédés par le compte (voir auth.name_owner), d'après les valeurs brutes de la feuille."""
    from .auth import name_owner

    if not account or not rows or len(rows) <= 1:
        return set()
    df = parse_history(rows)
    mine = df[df[ACCOUNT_COLUMN] == account]["Name"].unique()
    return {n for n in mine if name_owner(df, n) == account}


def _ranges(numbers):
    """[2, 3, 4, 7] -> [(7, 7), (2, 4)] : plages contiguës, de la dernière à la première."""
    out = []
    for n in sorted(numbers):
        if out and n == out[-1][1] + 1:
            out[-1] = (out[-1][0], n)
        else:
            out.append((n, n))
    return out[::-1]


# Une seule suppression à la fois dans ce processus serveur (toutes les sessions Streamlit le partagent) :
# sinon une suppression décale les lignes qu'une autre vient de repérer, et efface des mesures d'autrui.
_DELETE_LOCK = threading.Lock()


def delete_account(sheet, account):
    """Supprime toutes les mesures d'un compte ; retourne le nombre de lignes supprimées.

    Sous verrou, et en relisant la feuille avant chaque plage supprimée (la plus basse d'abord) :
    les numéros de ligne utilisés viennent toujours de la lecture qui précède immédiatement.
    Une mesure ajoutée entre-temps (toujours en bas) ne décale pas les lignes au-dessus.
    """
    if not account:
        raise ValueError("compte manquant")
    deleted = 0
    with _DELETE_LOCK:
        rows = sheet.get_all_values()
        # Noms fixés au départ : une fois ses propres lignes supprimées, le compte ne « possède »
        # plus le nom, mais les anciennes lignes anonymes de ce nom doivent partir aussi.
        owned = owned_names(rows, account)
        numbers = account_row_numbers(rows, account, owned)
        for _ in range(len(numbers)):  # au plus une plage par ligne : la boucle se termine toujours
            if not numbers:
                break
            start, end = _ranges(numbers)[0]
            sheet.delete_rows(start, end)
            deleted += end - start + 1
            numbers = account_row_numbers(sheet.get_all_values(), account, owned)
    return deleted


# Export de l'historique d'une personne (CSV lisible dans Excel, en-têtes en arabe).
# L'empreinte du compte (Account) n'est pas exportée : c'est un identifiant interne.
EXPORT_COLUMNS = [
    ("Date", "التاريخ"), ("Timestamp", "الوقت"),
    ("Score_Eff", "الفعالية"), ("Score_Def", "المناعة"), ("Score_Coh", "التماسك"), ("Diagnosis", "التشخيص"),
    ("idea_focus", "محور التركيز"), ("accumulation", "التراكمية"), ("days_recorded", "أيام مسجلة"), ("d_hours", "ساعات التصفح"),
    ("p_ratio", "نسبة الإنتاج"), ("projects", "مشاريع منجزة"), ("quality", "جودة المخرج"),
    ("orig", "بصمة أصلية"), ("replies", "ردود"), ("emotion", "الاتزان"), ("align", "وضوح الغاية"),
    ("team", "عمل جماعي"), ("daily_sunna", "سُنّة اليوم"), ("daily_done", "أُنجزت السُّنّة"),
    (GROUP_COLUMN, "رمز المجموعة"), (GOALS_COLUMN, "الأهداف"), (NOTE_COLUMN, "ملاحظة اليوم"),
    ("Formula_Version", "نسخة المعادلة"),
]
EXPORT_LABELS_EN = {
    "Date": "Date", "Timestamp": "Time", "Score_Eff": "Effectiveness", "Score_Def": "Immunity",
    "Score_Coh": "Cohesion", "Diagnosis": "Diagnosis", "idea_focus": "Focus", "accumulation": "Accumulation",
    "days_recorded": "Days recorded", "d_hours": "Browsing hours", "p_ratio": "Production ratio",
    "projects": "Completed projects", "quality": "Output quality", "orig": "Original posts", "replies": "Replies",
    "emotion": "Composure", "align": "Clarity of purpose", "team": "Teamwork", "daily_sunna": "Today's sunna",
    "daily_done": "Sunna done", GROUP_COLUMN: "Group code", GOALS_COLUMN: "Goals", NOTE_COLUMN: "Note", "Formula_Version": "Formula version",
}
# Colonnes dont les valeurs sont des textes du domaine, traduits dans l'export anglais
_TRANSLATED_VALUES = ("Diagnosis", "idea_focus")
# Un tableur exécute une cellule texte qui commence par l'un de ces caractères (injection CSV).
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_safe(value):
    """Texte rendu inerte dans un tableur (apostrophe devant), nombres et dates inchangés."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def history_csv(user_df, lang="ar", notes_account=""):
    """Octets CSV (UTF-8 avec BOM, pour Excel) des mesures d'une personne, de la plus ancienne à la plus récente.

    En anglais (`lang="en"`), les en-têtes, le diagnostic et le focus sont traduits ; le reste est inchangé.
    Les notes du jour ne sont exportées que si `notes_account` est donné, et seulement celles que ce compte
    a enregistrées (les autres lignes ont une note vide).
    """
    from .i18n import tr

    en = lang == "en"
    cols = [(c, EXPORT_LABELS_EN[c] if en else label) for c, label in EXPORT_COLUMNS
            if c in user_df.columns and (notes_account or c != NOTE_COLUMN)]
    out = user_df.sort_values("Date", na_position="first", kind="stable")[[c for c, _ in cols]].copy()
    if NOTE_COLUMN in out:
        mine = user_df.loc[out.index, ACCOUNT_COLUMN].map(lambda a: own_note(a, notes_account)) \
            if ACCOUNT_COLUMN in user_df else False
        out[NOTE_COLUMN] = out[NOTE_COLUMN].where(mine, "")
    if "Date" in out:
        out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.strftime("%Y-%m-%d").fillna("")
    if en:
        for col in _TRANSLATED_VALUES:
            if col in out:
                out[col] = out[col].map(lambda v: tr(v, "en"))
    out.columns = [label for _, label in cols]
    for col in out.columns:
        if not pd.api.types.is_numeric_dtype(out[col]):
            out[col] = out[col].map(_csv_safe)
    return out.to_csv(index=False).encode("utf-8-sig")
