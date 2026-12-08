"""Connexion Google (st.login), optionnelle.

Sans section [auth] dans les secrets, l'application reste anonyme comme avant.
Avec la connexion, un nom enregistré par un compte lui appartient : le premier compte qui
enregistre une mesure sous un nom le réserve, et ce nom (historique, sauvegarde, groupe)
n'est plus accessible qu'à ce compte. Les noms jamais enregistrés avec un compte restent libres.

La feuille ne garde pas l'e-mail : seulement une empreinte (colonne `Account`).
"""
import hashlib
from dataclasses import dataclass

from .groups import GROUP_COLUMN, current_groups, normalize_group_code

ACCOUNT_COLUMN = "Account"
AUTH_REQUIRED_KEYS = ("client_id", "client_secret", "redirect_uri", "cookie_secret", "server_metadata_url")


@dataclass(frozen=True)
class Account:
    id: str      # empreinte de l'e-mail, enregistrée dans la feuille
    name: str    # nom affiché par Google
    email: str   # affiché à l'utilisateur, jamais enregistré


def account_id(email):
    return hashlib.sha256(str(email).strip().lower().encode()).hexdigest()[:16]


def auth_configured(secrets):
    """Vrai si la section [auth] des secrets est complète."""
    try:
        section = secrets["auth"]
        return all(section.get(k) for k in AUTH_REQUIRED_KEYS)
    except Exception:  # pas de fichier de secrets, ou pas de section [auth]
        return False


def current_account():
    """Compte Google connecté, ou None."""
    import streamlit as st

    try:
        if not st.user.is_logged_in:
            return None
        email = st.user.get("email")
        verified = st.user.get("email_verified", True)
    except Exception:
        return None
    if not email or verified is False:
        return None
    return Account(account_id(email), st.user.get("name") or "", email)


def _ordered(df):
    return df.sort_values("Date", na_position="first", kind="stable")


def _has_accounts(df):
    return df is not None and not df.empty and ACCOUNT_COLUMN in df


def name_owner(df, name):
    """Compte propriétaire d'un nom : le premier à l'avoir enregistré connecté ("" si libre)."""
    if not _has_accounts(df):
        return ""
    owned = _ordered(df[(df["Name"] == name) & (df[ACCOUNT_COLUMN] != "")])
    return owned[ACCOUNT_COLUMN].iloc[0] if not owned.empty else ""


def account_last_row(df, acc_id):
    """Dernière mesure enregistrée par ce compte (Series), ou None."""
    if not acc_id or not _has_accounts(df):
        return None
    rows = _ordered(df[df[ACCOUNT_COLUMN] == acc_id])
    return rows.iloc[-1] if not rows.empty else None


def account_name(df, acc_id):
    """Nom de la dernière mesure du compte, ou ""."""
    row = account_last_row(df, acc_id)
    return row["Name"] if row is not None else ""


def account_group(df, acc_id):
    """Groupe de la dernière mesure du compte, ou ""."""
    row = account_last_row(df, acc_id)
    if row is None or GROUP_COLUMN not in row:
        return ""
    return normalize_group_code(row[GROUP_COLUMN])


def group_leader(df, code):
    """Compte responsable du groupe : le premier compte (par date) ayant enregistré avec ce code,
    parmi les membres actuels. "" si aucun membre connecté. Si le responsable quitte le groupe ou
    supprime ses données, le compte suivant prend le relais."""
    code = normalize_group_code(code)
    if not code or not _has_accounts(df) or GROUP_COLUMN not in df:
        return ""
    groups = current_groups(df)
    members = set(groups[groups == code].index)
    rows = df[(df[GROUP_COLUMN].map(normalize_group_code) == code) & (df[ACCOUNT_COLUMN] != "")
              & df["Name"].isin(members)]
    rows = _ordered(rows)
    return rows[ACCOUNT_COLUMN].iloc[0] if not rows.empty else ""
