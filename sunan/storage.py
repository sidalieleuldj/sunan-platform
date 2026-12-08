"""Lecture / écriture de l'historique dans Google Sheets.

Les fonctions de conversion sont pures (testables sans réseau) ; seule
`open_sheet` parle à Google.

Format de la feuille : les 6 premières colonnes sont celles d'origine, pour rester
compatible avec les lignes déjà enregistrées ; les colonnes suivantes ajoutent
toutes les réponses, afin de pouvoir recalculer les scores si les formules évoluent.
"""
from datetime import datetime

import pandas as pd

from .auth import ACCOUNT_COLUMN
from .groups import GROUP_COLUMN, normalize_group_code
from .scoring import FORMULA_VERSION, Inputs, Scores, normalize_user_name

SHEET_KEY = "1uXX-R40l8JQrPX8lcAxWbzxeeSs8Q5zaMF_DZ-R8TmE"

BASE_COLUMNS = ['Name', 'Date', 'Score_Eff', 'Score_Def', 'Score_Coh', 'Diagnosis']
INPUT_COLUMNS = list(Inputs().to_dict().keys())
# Nouvelles colonnes : toujours ajoutées à la fin, la lecture se fait par position.
EXTRA_COLUMNS = ['Timestamp', 'Formula_Version'] + INPUT_COLUMNS + [GROUP_COLUMN, ACCOUNT_COLUMN]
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


def build_row(user_name, inputs: Inputs, scores: Scores, now=None, group="", account=""):
    """Ligne à ajouter dans la feuille, dans l'ordre de ALL_COLUMNS."""
    now = now or datetime.now()
    values = inputs.to_dict()
    return [
        user_name, now.strftime("%Y-%m-%d"),
        str(scores.eff), str(scores.def_s), str(scores.coh), scores.diag,
        now.strftime("%Y-%m-%d %H:%M:%S"), str(FORMULA_VERSION),
    ] + [str(values[c]) for c in INPUT_COLUMNS] + [normalize_group_code(group), account]


def ensure_header(sheet):
    """Complète la ligne d'en-tête si la feuille utilise encore l'ancien format."""
    header = sheet.row_values(1)
    if header[:len(ALL_COLUMNS)] != ALL_COLUMNS:
        if header and header[:len(BASE_COLUMNS)] != BASE_COLUMNS:
            raise ValueError(f"En-tête inattendu dans la feuille : {header}")
        sheet.update(range_name="A1", values=[ALL_COLUMNS])


def append_measure(sheet, user_name, inputs: Inputs, scores: Scores, now=None, group="", account=""):
    """`account` : empreinte du compte connecté (voir auth.account_id), "" si anonyme."""
    ensure_header(sheet)
    sheet.append_row(build_row(user_name, inputs, scores, now, group, account), value_input_option="RAW")


def account_row_numbers(rows, account):
    """Numéros de ligne (1 = en-tête) des mesures d'un compte, dans les valeurs brutes de la feuille.

    Appartiennent au compte : les lignes enregistrées avec ce compte, et les lignes anonymes
    des noms qu'il possède (elles lui sont attribuées dans l'application, voir auth.name_owner).
    """
    from .auth import name_owner  # import local : auth importe déjà ce module indirectement

    if not account or not rows or len(rows) <= 1:
        return []
    df = parse_history(rows)
    mine = df[df[ACCOUNT_COLUMN] == account]["Name"].unique()
    owned = {n for n in mine if name_owner(df, n) == account}
    acc_idx = ALL_COLUMNS.index(ACCOUNT_COLUMN)
    numbers = []
    for n, raw in enumerate(rows[1:], start=2):
        r = list(raw) + [''] * len(ALL_COLUMNS)
        acc = str(r[acc_idx]).strip()
        if acc == account or (acc == "" and normalize_user_name(r[0]) in owned):
            numbers.append(n)
    return numbers


def _ranges(numbers):
    """[2, 3, 4, 7] -> [(7, 7), (2, 4)] : plages contiguës, de la dernière à la première."""
    out = []
    for n in sorted(numbers):
        if out and n == out[-1][1] + 1:
            out[-1] = (out[-1][0], n)
        else:
            out.append((n, n))
    return out[::-1]


def delete_account(sheet, account):
    """Supprime toutes les mesures d'un compte ; retourne le nombre de lignes supprimées.

    Relit la feuille juste avant, et supprime de bas en haut : les lignes ajoutées entre-temps
    (toujours en bas) ne décalent pas celles qui restent à supprimer.
    """
    if not account:
        raise ValueError("compte manquant")
    numbers = account_row_numbers(sheet.get_all_values(), account)
    for start, end in _ranges(numbers):
        sheet.delete_rows(start, end)
    return len(numbers)
