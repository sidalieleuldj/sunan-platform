import pandas as pd

from sunan import auth


def _df(rows):
    """rows : (nom, date, groupe, compte)"""
    df = pd.DataFrame(rows, columns=["Name", "Date", "Group", "Account"])
    df["Date"] = pd.to_datetime(df["Date"])
    return df


def test_account_id_is_stable_and_hides_the_email():
    a = auth.account_id(" Ali@Example.com ")
    assert a == auth.account_id("ali@example.com")
    assert len(a) == 16 and "@" not in a and a != auth.account_id("other@example.com")


def test_auth_configured_needs_a_complete_section():
    full = {k: "x" for k in auth.AUTH_REQUIRED_KEYS}
    assert auth.auth_configured({"auth": full})
    assert not auth.auth_configured({"auth": {**full, "client_secret": ""}})
    assert not auth.auth_configured({})

    class NoSecrets:
        def __getitem__(self, key):
            raise FileNotFoundError

    assert not auth.auth_configured(NoSecrets())


def test_first_account_to_save_a_name_owns_it():
    df = _df([
        ("ali", "2026-12-01", "", ""),        # ancienne mesure anonyme : ne réserve pas
        ("ali", "2026-12-03", "", "B"),
        ("ali", "2026-12-02", "", "A"),       # A l'a enregistré avant B
        ("libre", "2026-12-04", "", ""),
    ])
    assert auth.name_owner(df, "ali") == "A"
    assert auth.name_owner(df, "libre") == ""
    assert auth.name_owner(df, "inconnu") == ""
    assert auth.name_owner(pd.DataFrame(), "ali") == ""


def test_account_last_name_and_group():
    df = _df([
        ("ali", "2026-12-01", "nour", "A"),
        ("ali b", "2026-12-05", " Badr ", "A"),
        ("autre", "2026-12-06", "x", "B"),
    ])
    assert auth.account_name(df, "A") == "ali b"
    assert auth.account_group(df, "A") == "badr"
    assert auth.account_name(df, "C") == "" and auth.account_group(df, "C") == ""
    assert auth.account_name(df, "") == ""


def test_login_dependencies_are_installed():
    """st.login a besoin d'Authlib et d'un client HTTP (httpx) : sinon « Internal server error » au clic.

    Ce test tourne en CI dans un environnement installé depuis requirements.txt uniquement.
    """
    from authlib.integrations import starlette_client  # noqa: F401
    from authlib.integrations.httpx_client import AsyncOAuth2Client  # noqa: F401


def test_group_leader_is_first_connected_current_member():
    import pandas as pd
    from sunan import auth
    df = pd.DataFrame([
        dict(Name="a", Date="2026-12-01", Group="nour", Account=""),      # anonyme : pas responsable
        dict(Name="b", Date="2026-12-02", Group="Nour", Account="B"),
        dict(Name="c", Date="2026-12-03", Group="nour", Account="C"),
        dict(Name="d", Date="2026-11-01", Group="nour", Account="D"),
        dict(Name="d", Date="2026-12-04", Group="autre", Account="D"),    # d a quitté le groupe
    ])
    df["Date"] = pd.to_datetime(df["Date"])
    assert auth.group_leader(df, "NOUR") == "B"
    assert auth.group_leader(df[df["Name"] != "b"], "nour") == "C"      # b supprimé : relais
    assert auth.group_leader(df, "") == "" and auth.group_leader(df, "inconnu") == ""
