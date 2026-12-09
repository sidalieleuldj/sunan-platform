import base64
import html
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from sunan import auth, badges, goals, history, i18n, monthly, notes, privacy, reminder, report, storage
from sunan.i18n import T, tr
from sunan.groups import (
    MAX_GROUP_CODE_LENGTH, MIN_MEMBERS_FOR_AVERAGES, current_groups, daily_participation, group_summary,
    member_days, members_to_encourage, normalize_group_code, weekly_goal_history,
)
from sunan.scoring import (
    DAILY_SUNNA_BONUS, DEFAULT_USER_NAME, FOCUS_OPTIONS, INDICATOR_NAMES, NEW_USER_DAYS,
    daily_sunna_for, weekly_challenges, INDICATORS, Inputs, calculate_time_audit, compare_to_cohort,
    compute_scores, daily_trend, explain_scores, get_civilization_stage, get_resources,
    measure_accumulation, normalize_user_name, validate_inputs,
)

# --- 1. CONFIGURATION INITIALE ---
DEFAULT_NAME_EN = "Newcomer"   # nom par défaut de l'interface anglaise (jamais enregistré)

# Langue : choisie dans la barre latérale (clé « lang »), ou par le lien ?lang=en ; l'arabe par défaut
if "lang" not in st.session_state:
    st.session_state["lang"] = "en" if st.query_params.get("lang") == "en" else "ar"
i18n.set_lang(st.session_state["lang"])
DIR, ALIGN = ("ltr", "left") if i18n.is_en() else ("rtl", "right")
# Icône de l'app (étoile à huit branches) : onglet du navigateur et logo de la barre latérale
ICON_PATH = Path(__file__).resolve().parent / "assets" / "icon.png"
ICON_URI = "data:image/png;base64," + base64.b64encode(ICON_PATH.read_bytes()).decode()
st.set_page_config(page_title=T("منصة السُّنَن الرقمية", "Sunan Digital Platform"), page_icon=str(ICON_PATH), layout="wide")

# --- 2. THÈME & CSS ---
# Le thème (clair / sombre) est géré par Streamlit : voir .streamlit/config.toml.
# Changer de thème dans le menu ⋮ ne relance pas ce script : aucune couleur ne doit donc
# dépendre du thème ici. Les textes des graphiques prennent la couleur du thème actif
# (thème Plotly de Streamlit), et les couleurs ci-dessous sont lisibles sur les deux fonds.
SERIES_COLORS = ["#a8327f", "#e69b00", "#2a9d8f"]  # prune, ambre, sarcelle : lisibles sur fond clair et sombre
GAUGE_BAR = "#a8327f"
# Jauges et radar : sans barre d'outils Plotly (sur téléphone, elle reste affichée par-dessus le graphique)
STATIC_CHART = {"displayModeBar": False}
PLUM, PLUM_DARK, AMBER, CREAM = "#6d0051", "#4a0037", "#ffb300", "#fee8ba"
# Motif d'étoiles à huit branches, très discret, en fond de page (gris translucide : clair et sombre)
PATTERN = ("url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='56' viewBox='0 0 56 56'%3E"
           "%3Cg fill='none' stroke='rgba(128,128,128,0.10)' stroke-width='1'%3E%3Crect x='18' y='18' width='20' height='20'/%3E"
           "%3Crect x='18' y='18' width='20' height='20' transform='rotate(45 28 28)'/%3E%3C/g%3E%3C/svg%3E\")")

# Mise en page de droite à gauche en arabe : la barre latérale passe à droite (Streamlit la place
# toujours à gauche). Repliée, elle a une largeur nulle : on la masque au lieu de la décaler hors de
# l'écran vers la gauche. La poignée de redimensionnement, prévue pour le bord droit, est retirée.
RTL_LAYOUT = """
    [data-testid="stAppViewContainer"] { flex-direction: row-reverse; }
    [data-testid="stSidebar"] { transform: none !important; overflow: hidden; }
    [data-testid="stSidebar"] > div:nth-child(2) { display: none; }
    [data-testid="stSidebarHeader"] { flex-direction: row-reverse; }
    [data-testid="stHeader"], [data-testid="stToolbar"] { direction: rtl; }
    [data-testid="stSidebarCollapseButton"] button, [data-testid="stExpandSidebarButton"] { transform: scaleX(-1); }
""" if DIR == "rtl" else ""

st.markdown(f"""
<style>
    {RTL_LAYOUT}
    html, body, [class*="css"] {{ text-align: {ALIGN}; }}
    .stMarkdown, p, h1, h2, h3, h4, label, .stAlert, ul, ol, li {{ text-align: {ALIGN} !important; direction: {DIR} !important; }}
    .block-container {{ padding-top: 3.6rem; max-width: 1180px; }}
    .stApp {{ background-image: {PATTERN}; }}

    /* Titres de section : texte en Amiri suivi d'une barre ambre */
    .stMain h3 {{ font-weight: 700 !important; display: flex; align-items: center; gap: 14px; }}
    .stMain h3::after {{ content: ""; flex: 1; min-width: 40px; height: 7px; border-radius: 2px; background: {AMBER}; }}

    /* Cartes : fond translucide (clair et sombre), liseré ambre en haut */
    [data-testid="stMetric"] {{ background: rgba(128,128,128,0.06); border: 1px solid rgba(128,128,128,0.16);
        border-top: 3px solid {AMBER}; border-radius: 6px; padding: 12px 16px; }}
    [class*="st-key-card"] {{ background: rgba(128,128,128,0.04); border-top: 4px solid {AMBER} !important;
        box-shadow: 0 4px 18px rgba(0,0,0,0.05); }}
    [class*="st-key-card"] h3, [class*="st-key-card"] h4 {{ margin-top: 0; padding-top: 0; }}

    /* En-tête : bandeau prune, verset dans un cartouche crème, filet ambre */
    .hero {{ position: relative; overflow: hidden; border-radius: 8px; margin-bottom: 1.4rem; direction: {DIR};
        display: flex; align-items: center; gap: 22px; flex-wrap: wrap; padding: 26px 30px 24px;
        background: linear-gradient(135deg, {PLUM_DARK} 0%, {PLUM} 60%, #86105f 100%);
        border-bottom: 6px solid {AMBER}; box-shadow: 0 10px 28px rgba(74,0,55,0.28); }}
    .hero::after {{ content: ""; position: absolute; inset: 0; background-image: {PATTERN.replace("128,128,128,0.10", "255,255,255,0.07")};
        pointer-events: none; }}
    .hero .title {{ flex: 1 1 300px; position: relative; z-index: 1; }}
    .hero h1 {{ color: #fff !important; margin: 0; padding: 0; font-weight: 700; font-size: 2.3rem; line-height: 1.4; }}
    .hero p.sub {{ color: rgba(255,255,255,0.88) !important; margin: 2px 0 14px; font-size: 1.05rem; }}
    .hero .verse {{ flex: 1 1 340px; position: relative; z-index: 1; background: {CREAM}; color: {PLUM} !important;
        border: 2px solid {AMBER}; border-radius: 999px; padding: 12px 26px; text-align: center !important;
        font-family: "Amiri", serif; font-size: 1.3rem; line-height: 1.9; }}
    .hero .verse small {{ display: block; font-family: "Cairo", sans-serif; font-size: 0.78rem; line-height: 1.5; color: #7a5a1a; }}
    .chips {{ display: flex; flex-wrap: wrap; gap: 8px; direction: {DIR}; }}
    .chip {{ background: rgba(255,179,0,0.16); border: 1px solid rgba(255,179,0,0.7); color: #fff;
        border-radius: 3px; padding: 3px 12px; font-size: 0.9rem; font-weight: 600; }}

    /* Lien d'ancre des titres : inutile ici, et toujours visible sur écran tactile */
    [data-testid="stHeaderActionElements"] {{ display: none !important; }}

    @media (max-width: 640px) {{
        .hero {{ padding: 16px 14px 14px; gap: 10px; margin-bottom: 1rem; }}
        .hero h1 {{ font-size: 1.45rem; line-height: 1.3; }}
        .hero p.sub {{ font-size: 0.9rem; margin-bottom: 10px; }}
        .hero .verse {{ border-radius: 16px; font-size: 1rem; line-height: 1.7; padding: 8px 12px; }}
        .chip {{ font-size: 0.82rem; padding: 2px 9px; }}
        .stTabs [data-testid="stTab"] {{ padding: 8px 10px !important; }}
        .stTabs [data-testid="stTab"] p {{ font-size: 0.9rem !important; }}
    }}

    /* Barre latérale */
    .brand {{ display: flex; align-items: center; gap: 12px; direction: {DIR}; margin: -8px 0 8px;
        padding-bottom: 10px; border-bottom: 4px solid {AMBER}; }}
    .brand .logo {{ width: 48px; height: 48px; flex: none; border-radius: 11px; box-shadow: 0 3px 10px rgba(74,0,55,0.25); }}
    .brand b {{ display: block; font-size: 1.2rem; font-weight: 700; font-family: "Amiri", serif; }}
    .brand small {{ opacity: 0.65; }}
    [data-testid="stSidebar"] h3 {{ font-size: 1.1rem !important; padding-bottom: 0.2rem; }}
    [data-testid="stSidebar"] hr {{ border: none; height: 3px; background: rgba(255,179,0,0.55); }}
    .sunna-card {{ border-radius: 6px; padding: 12px 16px; margin-bottom: 10px; line-height: 1.8;
        background: rgba(255,179,0,0.14); border: 1px solid rgba(255,179,0,0.45); border-inline-start: 5px solid {AMBER}; }}

    /* Onglets : barre de navigation prune, onglet actif en ambre */
    .stTabs {{ direction: {DIR}; }}
    .stTabs [data-testid="stPlotlyChart"], .stTabs [data-testid="stDataFrame"] {{ direction: ltr; }}
    .stTabs [role="tablist"] {{ gap: 2px; margin-bottom: 0.8rem; padding: 0 4px; background: {PLUM};
        border-bottom: 4px solid {AMBER}; border-radius: 6px 6px 0 0; box-shadow: none; }}
    .stTabs [role="tablist"]::before, .stTabs [role="tablist"]::after {{ display: none; }}
    .stTabs [data-testid="stTab"] {{ border: none !important; box-shadow: none !important; border-radius: 0 !important;
        padding: 10px 20px; height: auto; background: transparent; }}
    .stTabs [data-testid="stTab"]::before, .stTabs [data-testid="stTab"]::after {{ display: none !important; }}
    .stTabs [data-testid="stTab"] p {{ font-weight: 700; font-size: 1rem; color: #fff !important; }}
    .stTabs [data-testid="stTab"]:hover {{ background: rgba(255,255,255,0.12); }}
    .stTabs [data-testid="stTab"][aria-selected="true"] {{ background: {AMBER} !important; }}
    .stTabs [data-testid="stTab"][aria-selected="true"] p {{ color: #2b2228 !important; }}

    /* Bouton principal : ambre et texte foncé dans les deux thèmes (en sombre, Streamlit écrirait en blanc sur l'ambre) */
    [data-testid^="stBaseButton-primary"] {{ background: {AMBER} !important; border-color: {AMBER} !important; color: #2b2228 !important; }}
    [data-testid^="stBaseButton-primary"]:hover {{ background: #e69b00 !important; border-color: #e69b00 !important; }}
    [data-testid^="stBaseButton-primary"] p {{ color: #2b2228 !important; font-weight: 700; }}
    [data-testid^="stBaseButton-primary"]:disabled {{ opacity: 0.45; }}

    /* Rappel du jour */
    .reminder {{ display: flex; gap: 14px; align-items: center; direction: {DIR}; border-radius: 6px; padding: 14px 18px;
        margin: -0.4rem 0 1rem; background: rgba(255,179,0,0.16); border: 1px solid rgba(255,179,0,0.6);
        border-inline-start: 6px solid {AMBER}; }}
    .reminder.calm {{ background: rgba(168,50,127,0.12); border-color: rgba(168,50,127,0.45); border-inline-start-color: #a8327f; }}
    .reminder .icon {{ font-size: 1.9rem; line-height: 1; }}
    .reminder b {{ display: block; font-size: 1.05rem; }}
    .reminder span {{ opacity: 0.8; font-size: 0.92rem; }}

    /* Accueil avant la première analyse */
    .step {{ font-size: 2rem; line-height: 1; margin-bottom: 6px; }}

    /* Plan d'action */
    .challenge-box {{ background: rgba(255,179,0,0.07); border-radius: 6px; padding: 18px 22px;
        border: 1px solid rgba(255,179,0,0.55); border-top: 5px solid {AMBER}; margin: 8px 0 16px; }}
    .challenge-box h3 {{ margin-top: 0; }}
    .note-item {{ background: rgba(128,128,128,0.08); border-radius: 6px; padding: 8px 12px; margin-top: 8px;
                  border-inline-start: 3px solid rgba(168,50,127,0.6);
                  white-space: pre-wrap; unicode-bidi: plaintext; text-align: start !important; }}
    .note-item .when {{ display: block; opacity: 0.7; font-size: 0.85em; }}
    .task-item {{ background: rgba(128,128,128,0.08); border-radius: 6px; padding: 8px 12px; margin-top: 8px;
                  border-inline-start: 3px solid {AMBER}; }}

    /* Résumé anglais de la page de confidentialité : de gauche à droite */
    .st-key-privacy_en .stMarkdown, .st-key-privacy_en p, .st-key-privacy_en h2, .st-key-privacy_en ul, .st-key-privacy_en li {{ direction: ltr !important; text-align: left !important; }}

    /* Cycle de vie */
    .cycle-bar {{ width: 100%; height: 16px; background-color: rgba(128, 128, 128, 0.18); border-radius: 3px; margin-top: 10px; overflow: hidden; direction: {DIR}; }}
    .cycle-fill {{ height: 100%; border-radius: 3px; transition: width 1s ease-in-out; }}
    .cycle-steps {{ display: flex; justify-content: space-between; direction: {DIR}; font-size: 0.85rem; opacity: 0.75; margin-top: 6px; }}
    .cycle-steps .on {{ opacity: 1; font-weight: 800; }}
</style>
""", unsafe_allow_html=True)

# --- 3. ACCÈS AUX DONNÉES (Google Sheets, avec cache) ---
@st.cache_resource(show_spinner=False)
def _open_sheet(key_id):
    """Ouvre la feuille une seule fois par processus serveur (lève une exception en cas d'échec).

    `key_id` (identifiant de la clé du compte de service) fait partie de la clé du cache :
    quand la clé change dans les secrets, une nouvelle connexion est ouverte sans redémarrage.
    """
    return storage.open_sheet(st.secrets["service_account"])

def get_google_sheet():
    """Retourne (sheet, message_erreur). sheet vaut None si la connexion échoue."""
    try:
        key_id = st.secrets["service_account"].get("private_key_id", "")
        return _open_sheet(key_id), None
    except Exception as e:
        _open_sheet.clear()  # ne pas garder un échec en cache
        return None, f"{type(e).__name__}: {e}"

@st.cache_resource(show_spinner=False)
def _history_cache():
    """Historique partagé par toutes les sessions (voir sunan/history.py)."""
    return history.HistoryCache()

def _read_sheet_rows():
    sheet, err = get_google_sheet()
    if err:
        raise RuntimeError(err)
    return sheet.get_all_values()

def load_history_data():
    """Retourne (DataFrame partagé, message_erreur). Ne pas modifier le DataFrame sur place."""
    try:
        return _history_cache().frame(_read_sheet_rows), None
    except Exception as e:
        # Connexion ouverte mais devenue invalide (ex. clé supprimée) : on la rouvrira à la prochaine visite
        _open_sheet.clear()
        return pd.DataFrame(columns=storage.ALL_COLUMNS), str(e)

# --- 4. GRAPHIQUES ---
def create_gauge(value, title):
    fig = go.Figure(go.Indicator(
        mode = "gauge+number", value = value,
        domain = {'x': [0, 1], 'y': [0, 1]},
        title = {'text': title, 'font': {'size': 22, 'color': "#e69b00", 'family': "Amiri"}},
        gauge = {
            'axis': {'range': [None, 100], 'tickwidth': 1},
            'bar': {'color': GAUGE_BAR},
            'bgcolor': "rgba(0,0,0,0)", 'borderwidth': 2, 'bordercolor': "#e69b00",
            'steps': [{'range': [0, 45], 'color': 'rgba(255, 69, 0, 0.2)'}, {'range': [45, 75], 'color': 'rgba(255, 215, 0, 0.2)'}, {'range': [75, 100], 'color': 'rgba(30, 86, 49, 0.2)'}],
        }))
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', font={'family': "Cairo"}, height=230, margin=dict(l=30, r=30, t=56, b=20))
    return fig

def show_explanation(parts):
    """Affiche ce qui compose un score : une ligne par facteur, avec son effet en points."""
    with st.expander(T("🔍 لماذا هذه النتيجة؟", "🔍 Why this score?")):
        # \u2066 ... \u2069 : isole le nombre en gauche-à-droite pour que le signe reste devant (« +15.0 »)
        lines = [f"- {tr(label)}: **\u2066{value:+.1f}\u2069**" for label, value in parts if abs(value) >= 0.05]
        st.markdown("\n".join(lines) if lines else T("- لا توجد عوامل مؤثرة", "- No contributing factors"))
        st.caption(T("المجموع", "Total") + f" = \u2066{sum(v for _, v in parts):.1f}\u2069")

def spread_labels(points, min_gap):
    """Écarte verticalement des étiquettes [(y, texte)] d'au moins `min_gap`, en restant dans [0, 100]."""
    ordered = sorted(points)
    ys = [y for y, _ in ordered]
    for k in range(1, len(ys)):
        ys[k] = max(ys[k], ys[k - 1] + min_gap)
    overflow = ys[-1] - 100 if ys else 0
    if overflow > 0:
        ys = [y - overflow for y in ys]
    return [(y, label) for y, (_, label) in zip(ys, ordered)]

# Page « الخصوصية والشروط » (?page=privacy) : publique, sans connexion ni lecture de la feuille.
# Son adresse est donnée à Google (écran de consentement OAuth) pour publier la connexion.
if privacy.is_privacy_request(st.query_params):
    st.markdown(privacy.arabic_text(privacy.contact_from(st.secrets)))
    st.divider()
    with st.container(key="privacy_en"):  # résumé anglais, de gauche à droite (voir CSS)
        st.markdown(privacy.english_text(privacy.contact_from(st.secrets)))
    st.markdown(f"[{T('↩️ العودة إلى التطبيق', '↩️ Back to the app')}]({privacy.app_base_url(st.secrets) or './'})")
    st.stop()

def delete_account_panel(account):
    """Suppression, par un compte connecté, de toutes ses mesures (irréversible)."""
    try:
        count = len(storage.account_row_numbers(_history_cache().rows(_read_sheet_rows), account.id))
    except Exception:
        st.caption(T("⚠️ تعذّر تحميل السجل: الحذف غير متاح الآن، حاول لاحقاً.",
                     "⚠️ Could not load the history: deletion is unavailable for now, try again later."))
        return
    if not count:
        st.caption(T("لا توجد قياسات محفوظة لحسابك.", "No measurements are saved for your account."))
        return
    st.caption(T(f"سيُحذف نهائياً كل ما حفظته بهذا الحساب: {count} قياس، مع رموز المجموعات، "
                 "ويصبح اسمك متاحاً من جديد. لا يمكن التراجع.",
                 f"Everything saved with this account will be permanently deleted: {count} measurement(s), "
                 "with group codes, and your name becomes available again. This cannot be undone."))
    sure = st.checkbox(T("أفهم أن الحذف نهائي", "I understand the deletion is permanent"), key="confirm_delete")
    if st.button(T("🗑️ حذف كل بياناتي نهائياً", "🗑️ Permanently delete all my data"), disabled=not sure, type="primary"):
        sheet, err = get_google_sheet()
        if err:
            st.error(T("تعذّر الاتصال بالأرشيف السحابي، لم يُحذف شيء.", "Could not reach the cloud archive; nothing was deleted.") + f" ({err})")
            return
        try:
            n = storage.delete_account(sheet, account.id)
        except Exception as e:
            _history_cache().invalidate()  # suppression peut-être partielle : relire la feuille
            st.error(T("فشل الحذف", "Deletion failed") + f": {type(e).__name__}: {e}")
            return
        _history_cache().invalidate()
        # Oublier ce qui était affiché pour ce compte : nom, groupe, dernière analyse
        for key in (f"user_name_{account.id}", f"group_code_{account.id}", "confirm_delete"):
            st.session_state.pop(key, None)
        st.session_state["res"] = None
        st.session_state["account_deleted"] = n
        st.rerun()

def show_badges(state):
    """Badges obtenus, puis progression vers les prochains."""
    if state.earned:
        st.markdown(" · ".join(f"**{b.label}**" for b in state.earned))
    else:
        st.caption(T("لا شارات بعد: احفظ قياسك ثلاثة أيام متتالية لتنال أولاها.",
                     "No badges yet: save your measurement three days in a row to earn the first one."))
    st.caption(T(f"🔗 أطول سلسلة: {state.best_streak} يوم · 📆 مجموع الأيام: {state.total_days}",
                 f"🔗 Longest streak: {state.best_streak} days · 📆 Total days: {state.total_days}"))
    nxt = state.next_streak
    if nxt:
        st.progress(min(state.current_streak / nxt.threshold, 1.0),
                    text=f"{nxt.label}: {state.current_streak}/{nxt.threshold} " + T("يوماً متتالياً", "days in a row"))
    nxt = state.next_total
    if nxt:
        st.progress(state.total_days / nxt.threshold, text=f"{nxt.label}: {state.total_days}/{nxt.threshold} " + T("يوماً", "days"))
    if not (state.next_streak or state.next_total):
        st.success(T("🌟 نلت كل الشارات: ثبّت الله خطاك!", "🌟 You have earned every badge: may God keep you steadfast!"))

def show_leader_dashboard(code):
    """Participation du groupe pour son responsable : jours d'activité, objectif, absences. Jamais de scores."""
    days = member_days(df_all, code, today)
    part = daily_participation(days, today, days=28)
    fig = go.Figure(go.Bar(x=part.index, y=part.values, marker_color=SERIES_COLORS[0],
                           hovertemplate="%{x|%Y-%m-%d}: %{y}<extra></extra>"))
    fig.update_layout(title=T("الأعضاء الذين حفظوا قياسهم كل يوم (آخر 28 يوماً)", "Members who saved their measurement each day (last 28 days)"), height=260,
                      margin=dict(l=20, r=20, t=40, b=20), yaxis=dict(dtick=1, rangemode="tozero"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Cairo"))
    st.plotly_chart(fig, width="stretch")

    st.markdown(T("**🎯 هدف المجموعة في الأسابيع الأربعة الأخيرة**", "**🎯 Group goal over the last four weeks**"))
    rows = [[f"\u2066{(end - timedelta(days=6)).isoformat()} – {end.isoformat()}\u2069",
             f"\u2066{round(100 * min(ch.progress, 1))}%\u2069", f"\u2066{ch.members_done}/{ch.members}\u2069",
             "✅" if ch.complete else "—"]
            for end, ch in weekly_goal_history(days, today, weeks=4)]
    st.dataframe(pd.DataFrame(rows, columns=[T("الأسبوع", "Week"), T("التقدّم", "Progress"), T("بلغوا الهدف", "Reached the goal"),
                                             T("تحقق", "Achieved")]).iloc[::-1],
                 hide_index=True, width="stretch")

    absent = members_to_encourage(days, today, min_days=3)
    if absent:
        st.markdown(T("**🤝 أعضاء يحتاجون تشجيعاً** (لم يحفظوا منذ 3 أيام أو أكثر)",
                      "**🤝 Members who need encouragement** (no measurement for 3 days or more)"))
        st.markdown("\n".join(T(f"- {name}: منذ {n} يوماً", f"- {name}: {n} days ago") for name, n in absent))
    else:
        st.caption(T("🌟 كل الأعضاء حفظوا قياسهم خلال الأيام الثلاثة الأخيرة.",
                     "🌟 Every member saved a measurement in the last three days."))
    st.caption(T("لا تظهر هنا درجات أحد: لوحة المشرف لمتابعة المشاركة والتشجيع فقط.",
                 "Nobody's scores appear here: the leader's panel is for following participation and encouraging only."))
    # Rapport PDF du groupe, généré seulement au clic
    summary_now = group_summary(df_all, code, today)
    report_lang = i18n.lang()   # le rapport est construit hors du fil de la session : langue figée ici
    st.download_button(
        T("📄 تقرير المجموعة (PDF)", "📄 Group report (PDF)"), on_click="ignore", width="stretch", mime="application/pdf",
        data=lambda: report.build_group_report(code, today, summary_now, days,
                                               leader=auth.account_name(df_all, account.id) if account else None,
                                               lang=report_lang),
        file_name=f"sunan-group-{today.isoformat()}{'-en' if report_lang == 'en' else ''}.pdf",
        help=T("ملخص المجموعة لمشاركته: الانتظام، المشاركة اليومية، هدف الأسابيع الأربعة، ومن يحتاج تشجيعاً. بلا درجات فردية.",
               "A group summary to share: regularity, daily participation, the four-week goal and who needs encouragement. "
               "No individual scores."),
    )

def show_hero(name, streak, n_badges, day):
    """Bandeau d'accueil : titre, salutation et repères du jour (série, badges, date)."""
    chips = [f"📅 \u2066{day.isoformat()}\u2069"]
    if streak:
        chips.insert(0, T(f"🔥 {streak} يوم متتالٍ", f"🔥 {streak}-day streak"))
    chips.insert(0, f"🏅 \u2066{n_badges}/{len(badges.ALL_BADGES)}\u2069 " + T("شارات", "badges"))
    named = name and name != DEFAULT_USER_NAME
    hello = (T(f"أهلاً {html.escape(name)}، ", f"Welcome, {html.escape(name)}. ") if named else "")
    # Espaces insécables autour des parenthèses ornées : ﴿ et ﴾ ne passent jamais seuls à la ligne
    verse_text = i18n.HERO_VERSE.replace("﴿ ", "﴿\u00a0").replace(" ﴾", "\u00a0﴾")
    verse = (f'<div class="verse" lang="ar" dir="rtl">{verse_text}'
             f'<small dir="{DIR}" lang="{"en" if i18n.is_en() else "ar"}">{T("[فاطر: 43]", "“You will never find any change in the way of God, nor any alteration.” (Fatir 35:43)")}</small></div>')
    st.markdown(
        f'<div class="hero"><div class="title"><h1>{T("منصة السُّنَن الرقمية", "Sunan Digital Platform")}</h1>'
        f'<p class="sub">{hello}{T("قِس فعاليتك ومناعتك وتماسكك، وابنِ على عمل الأمس.", "Measure your effectiveness, immunity and cohesion, and build on yesterday’s work.")}</p>'
        f'<div class="chips">{"".join(f"<span class=chip>{c}</span>" for c in chips)}</div></div>{verse}</div>',
        unsafe_allow_html=True,
    )

def show_reminder(status, to_win):
    """Bandeau du jour si le quiz n'est pas encore enregistré aujourd'hui (rien sinon)."""
    if status.saved_today:
        return
    if status.streak_at_risk:
        icon, cls = "🔥", ""
        n = status.streak
        title = T(f"لم تحفظ قياس اليوم بعد: احفظه لتحافظ على سلسلة {n} {'يوم' if n == 1 else 'أيام'}",
                  f"You haven't saved today's measurement yet: save it to keep your {n}-day streak")
    elif status.total_days:
        icon, cls = "⏰", "calm"
        title = T("لم تحفظ قياس اليوم بعد: ابدأ سلسلة جديدة", "You haven't saved today's measurement yet: start a new streak")
    else:
        return   # première visite : l'accueil en trois étapes suffit
    hint = T("حلّل ثم احفظ قبل نهاية اليوم.", "Analyse, then save before the end of the day.")
    if to_win:
        hint += T(" وستنال: ", " You will earn: ") + T("، ", ", ").join(b.label for b in to_win)
    st.markdown(f'<div class="reminder {cls}"><div class="icon">{icon}</div>'
                f'<div><b>{html.escape(title)}</b><span>{html.escape(hint)}</span></div></div>',
                unsafe_allow_html=True)

def show_monthly(review):
    """Bilan du mois en cours, comparé au mois précédent (jours enregistrés seulement)."""
    cur, prev = review.current, review.previous
    with st.container(border=True, key="card_month"):
        st.markdown(T(f"### 🗓️ حصيلة {cur.label}", f"### 🗓️ {cur.label} review"))
        if not cur.days_saved:
            st.caption(T(f"لم تحفظ أي قياس في {cur.label} بعد: احفظ قياس اليوم لتبدأ حصيلة الشهر.",
                         f"No measurement saved in {cur.label} yet: save today's to start this month's review."))
            return
        has_prev = prev.days_saved > 0
        st.caption(T(f"مقارنة بـ{prev.label}", f"Compared with {prev.label}") if has_prev
                   else T(f"لا قياسات في {prev.label} للمقارنة.", f"No measurements in {prev.label} to compare with."))
        cols = st.columns(1 + len(INDICATORS))
        rate_diff = round(100 * (cur.rate - prev.rate))
        cols[0].metric(T("🧱 الانتظام", "🧱 Regularity"), f"\u2066{round(100 * cur.rate)}%\u2069",
                       delta=f"{rate_diff:+d}%" if has_prev and rate_diff else None,
                       help=T(f"{cur.days_saved} يوماً محفوظاً من {cur.days_elapsed} يوماً مضت من الشهر.",
                              f"{cur.days_saved} days saved out of {cur.days_elapsed} days so far this month."))
        for box, (col, label) in zip(cols[1:], INDICATORS):
            d = review.delta(col)
            box.metric(tr(label), f"{round(cur.averages[col])}%", delta=round(d, 1) if d is not None and round(d, 1) else None)
        st.caption(T(f"📅 {cur.days_saved} يوماً محفوظاً من {cur.days_elapsed} · 🔗 أطول سلسلة: {cur.best_streak} · "
                     f"🤲 سنن أُنجزت: {cur.sunna_done}",
                     f"📅 {cur.days_saved} of {cur.days_elapsed} days saved · 🔗 Longest streak: {cur.best_streak} · "
                     f"🤲 Sunnas done: {cur.sunna_done}"))
        best = review.most_improved
        if best:
            st.success(T(f"🌟 أكبر تقدّم هذا الشهر: {best[1]} (\u2066+{best[2]:.1f}\u2069 نقطة)",
                         f"🌟 Biggest progress this month: {tr(best[1])} (+{best[2]:.1f} points)"))

def show_goals(items, pending):
    """Progression des objectifs personnels sur les 7 derniers jours."""
    with st.container(border=True, key="card_goals"):
        st.markdown(T("### 🎯 أهدافي (آخر 7 أيام)", "### 🎯 My goals (last 7 days)"))
        if not items:
            st.caption(T("حدّد أهدافك في الشريط الجانبي (« 🎯 أهدافي »): هدف لكل مؤشر، وعدد أيام الحفظ في الأسبوع.",
                         "Set your goals in the sidebar (“🎯 My goals”): a target for each indicator, "
                         "and how many days a week to save."))
            return
        for item in items:
            if item.key == "days":
                label = T("📅 أيام الحفظ", "📅 Days saved")
                value = f"\u2066{item.current}/{item.target}\u2069" + T(" أيام", " days")
            else:
                label = tr(item.label)
                shown = "—" if item.current is None else f"{round(item.current)}"
                value = f"\u2066{shown} / {item.target}\u2069"
            mark = " ✅" if item.reached else ""
            st.progress(item.ratio, text=f"**{label}**{mark} · {value}")
        reached = sum(i.reached for i in items)
        if reached == len(items):
            st.success(T("🏆 بلغت كل أهدافك هذا الأسبوع: ثبّتها أو ارفعها قليلاً!",
                         "🏆 You reached all your goals this week: keep them or raise them a little!"))
        else:
            st.caption(T(f"بلغت \u2066{reached}/{len(items)}\u2069 من أهدافك. المؤشرات: متوسط قياساتك المحفوظة في آخر 7 أيام.",
                         f"{reached}/{len(items)} goals reached. Indicators: average of your saved measurements "
                         "over the last 7 days."))
        if pending:
            st.caption(T("✏️ أهداف جديدة: تُحفظ مع قياسك القادم.", "✏️ New goals: saved with your next measurement."))


def show_notes(entries):
    """Journal des notes du jour (les plus récentes d'abord), visible du seul compte propriétaire du nom."""
    with st.expander(T("📝 ملاحظاتي", "📝 My notes") + f" (\u2066{len(entries)}\u2069)"):
        if not entries:
            st.caption(T("لا ملاحظات بعد: اكتب ملاحظة اليوم قبل حفظ قياسك.",
                         "No notes yet: write today's note before saving your measurement."))
        for day, text in entries:
            st.markdown(f'<div class="note-item"><span class="when">📅 \u2066{day.isoformat()}\u2069</span>'
                        f'{html.escape(text)}</div>', unsafe_allow_html=True)


def show_welcome():
    """Avant la première analyse : les trois étapes, en cartes."""
    st.markdown(T("### 👋 ابدأ في ثلاث خطوات", "### 👋 Get started in three steps"))
    steps = [
        ("✍️", T("عرّف بنفسك", "Introduce yourself"),
         T("اكتب اسمك في الشريط الجانبي، ورمز مجموعتك إن أردت المتابعة مع زملائك.",
           "Enter your name in the sidebar, and a group code if you want to follow up with friends.")),
        ("🎚️", T("اضبط معاييرك", "Set your criteria"),
         T("حدّد محور تركيزك وأجب عن المعايير الرقمية بصدق: لا يراها غيرك.",
           "Choose your focus and answer the digital criteria honestly: nobody else sees them.")),
        ("🚀", T("حلّل ثم احفظ", "Analyse, then save"),
         T("اضغط « تحليل الوعي الحضاري »، ثم احفظ قياسك كل يوم لترتفع تراكميتك وتنال الشارات.",
           "Press “Analyse my civilizational awareness”, then save every day to raise your accumulation and earn badges.")),
    ]
    for col, (icon, title, text) in zip(st.columns(3), steps):
        with col, st.container(border=True, key=f"card_step_{icon}"):
            st.markdown(f'<div class="step">{icon}</div>', unsafe_allow_html=True)
            st.markdown(f"**{title}**")
            st.caption(text)

df_all, history_error = load_history_data()

# --- 5. SIDEBAR ---
today = date.today()
sunna = daily_sunna_for(today)

if 'res' not in st.session_state: st.session_state['res'] = None

with st.sidebar:
    st.markdown(f'<div class="brand"><img class="logo" src="{ICON_URI}" alt=""><div><b>{T("منصة السُّنَن", "Sunan Platform")}</b>'
                f'<small>{T("قِس فعاليتك الحضارية يوماً بيوم", "Measure your civilizational effectiveness, day by day")}</small></div></div>',
                unsafe_allow_html=True)
    # Langue de l'interface (la valeur est relue en haut du script au passage suivant)
    st.radio("🌐", list(i18n.LANGUAGES), format_func=i18n.LANGUAGES.get, key="lang", horizontal=True,
             label_visibility="collapsed")
    if st.session_state["lang"] == "en":
        st.query_params["lang"] = "en"     # lien partageable dans la langue choisie
    elif "lang" in st.query_params:
        del st.query_params["lang"]
    # Connexion Google (optionnelle) : active seulement si la section [auth] des secrets est remplie
    auth_on = auth.auth_configured(st.secrets)
    account = auth.current_account() if auth_on else None
    my_id = account.id if account else ""
    if account:
        st.caption(T("👤 متصل: ", "👤 Signed in: ") + account.email)
        if st.button(T("🚪 خروج", "🚪 Sign out")):
            st.logout()
        deleted = st.session_state.pop("account_deleted", None)
        if deleted is not None:
            st.success(T(f"🗑️ حُذفت بياناتك ({deleted} قياس). يمكنك البدء من جديد أو الخروج.",
                         f"🗑️ Your data was deleted ({deleted} measurement(s)). You can start again or sign out."))
        with st.expander(T("🗑️ حذف بياناتي", "🗑️ Delete my data")):
            delete_account_panel(account)
    elif auth_on:
        if st.button(T("🔐 الدخول بحساب Google", "🔐 Sign in with Google")):
            st.login()
        st.caption(T("اختياري: يحمي اسمك وسجلّك، ويحفظ رمز مجموعتك.",
                     "Optional: protects your name and history, and remembers your group code."))

    # Connecté : on reprend le nom de la dernière mesure du compte
    default_name = auth.account_name(df_all, my_id) or T(DEFAULT_USER_NAME, DEFAULT_NAME_EN)
    user_name = st.text_input(T("اسم المستخدم", "User name"), default_name, key=f"user_name_{my_id}")
    clean_user_name = normalize_user_name(user_name)
    if clean_user_name == DEFAULT_NAME_EN:   # nom par défaut affiché en anglais : même sens que « مبادر »
        clean_user_name = DEFAULT_USER_NAME
    # Un nom enregistré par un compte n'est accessible qu'à ce compte
    owner = auth.name_owner(df_all, clean_user_name)
    name_locked = owner not in ("", my_id)
    # Journal des notes : connecté seulement, et chaque note n'est relue que par le compte qui l'a écrite
    notes_visible = bool(my_id)
    if name_locked:
        st.warning(T("🔒 هذا الاسم محمي بحساب Google: سجّل الدخول بصاحبه أو اختر اسماً آخر.",
                     "🔒 This name is protected by a Google account: sign in with it or choose another name."))
        user_history = df_all.iloc[0:0]
    else:
        user_history = df_all[df_all['Name'] == clean_user_name] if not df_all.empty else df_all
        if account and not owner and clean_user_name and clean_user_name != DEFAULT_USER_NAME:
            st.caption(T("🔐 سيُحجز هذا الاسم لحسابك عند الحفظ.", "🔐 This name will be reserved for your account when you save."))
    my_group = "" if name_locked else current_groups(df_all).get(clean_user_name, "")
    # Anonyme : pas de préremplissage, car les noms ne sont pas vérifiés (il suffirait de taper le nom
    # d'un membre pour voir son groupe). Connecté : on reprend le groupe enregistré par ce compte.
    group_input = st.text_input(
        T("👥 رمز المجموعة (اختياري)", "👥 Group code (optional)"), auth.account_group(df_all, my_id),
        key=f"group_code_{my_id}", max_chars=MAX_GROUP_CODE_LENGTH,
        help=T("اكتب الرمز نفسه مع زملائك لتتابعوا انتظامكم معاً. تنضمّ عند حفظ قياسك، "
               "ويرى من يعرف الرمز اسمك وانتظامك (لا درجاتك). اتركه فارغاً لمغادرة المجموعة.",
               "Use the same code as your friends to follow your regularity together. You join when you save, "
               "and anyone with the code sees your name and regularity (not your scores). Leave it empty to leave the group."),
    )
    group_code = normalize_group_code(group_input)

    st.caption(T("🌓 لتغيير المظهر: القائمة ⋮ أعلى الصفحة ← Light (فاتح) أو Dark (داكن)",
                 "🌓 To change the theme: the ⋮ menu at the top → Light or Dark"))

    st.markdown("---")
    # Sunna du jour : la même pour tous aujourd'hui ; la case se remet à zéro chaque jour (clé datée)
    st.markdown(T("### 📅 سُنّة اليوم", "### 📅 Today's sunna"))
    st.markdown(f'<div class="sunna-card">{html.escape(tr(sunna.text))}</div>', unsafe_allow_html=True)
    strengthens = tr(INDICATOR_NAMES[sunna.indicator])
    daily_done = st.checkbox(T("✅ أنجزتُ سُنّة اليوم", "✅ I did today's sunna"), key=f"daily_done_{today.isoformat()}",
                             help=T(f"عند إنجازها تُضاف {DAILY_SUNNA_BONUS} نقاط إلى مؤشر {strengthens}.",
                                    f"Doing it adds {DAILY_SUNNA_BONUS} points to {strengthens}."))
    done_7 = weekly_challenges(user_history, today, daily_done)
    st.caption(T(f"🏅 {done_7}/7 تحديات أنجزتها هذا الأسبوع · تقوّي: {strengthens} (+{DAILY_SUNNA_BONUS})",
                 f"🏅 {done_7}/7 challenges done this week · strengthens: {strengthens} (+{DAILY_SUNNA_BONUS})"))
    st.markdown("---")

    st.markdown(T("### 🧠 المعايير السننية", "### 🧠 Sunan criteria"))
    idea_focus = st.select_slider(T("💡 محور التركيز (بن نبي)", "💡 Focus (Bennabi)"), options=FOCUS_OPTIONS,
                                  value="عالم الأشخاص", format_func=tr, key="idea_focus")
    # L'accumulation n'est plus déclarée : elle est mesurée à partir des jours enregistrés.
    acc = measure_accumulation(user_history['Date'] if not user_history.empty else [])
    st.metric(T("🧱 التراكمية (برغوث)", "🧱 Accumulation (Berghout)"), f"\u2066{acc.score:g} / 10\u2069",
              help=T("تُحسب من انتظام حفظ قياساتك: نصفها لعدد أيام الحفظ في آخر 7 أيام، ونصفها لعدد الأيام المتتالية (حتى 7). قياس اليوم محسوب.",
                     "Computed from how regularly you save: half from the days saved in the last 7 days, half from the "
                     "days in a row (up to 7). Today's measurement counts."))
    st.caption(T(f"🔗 {acc.streak} يوم متتالٍ · 📅 {acc.days_7}/7 أيام هذا الأسبوع",
                 f"🔗 {acc.streak} days in a row · 📅 {acc.days_7}/7 days this week"))
    if history_error:
        st.caption(T("⚠️ تعذّر تحميل السجل: التراكمية محسوبة على قياس اليوم فقط، والحفظ متوقف مؤقتاً.",
                     "⚠️ Could not load the history: accumulation counts today only, and saving is paused."))
    elif acc.total_days < NEW_USER_DAYS:
        st.caption(T(f"🌱 بداية الطريق (اليوم {acc.total_days} من {NEW_USER_DAYS}): احفظ قياسك كل يوم لترتفع تراكميتك. "
                     "لا يُطبَّق تشخيص « الهدر الزمني » قبل ذلك.",
                     f"🌱 Getting started (day {acc.total_days} of {NEW_USER_DAYS}): save every day to raise your "
                     "accumulation. The “Wasted time” diagnosis does not apply before then."))

    # Badges d'assiduité : jours enregistrés seulement (l'analyse du jour compte une fois sauvegardée)
    saved_dates = list(user_history['Date']) if not user_history.empty else []
    badge_state = badges.badge_status(saved_dates, today)
    can_save = not history_error and not name_locked and clean_user_name not in ("", DEFAULT_USER_NAME)
    badges_to_win = badges.badges_if_saved_today(saved_dates, today) if can_save else ()
    if badges_to_win:
        st.caption(T("🎯 احفظ قياسك اليوم لتنال: ", "🎯 Save today to earn: ") + T("، ", ", ").join(b.label for b in badges_to_win))
    with st.expander(T("🏅 شاراتي", "🏅 My badges") + f" (\u2066{len(badge_state.earned)}/{len(badges.ALL_BADGES)}\u2069)"):
        show_badges(badge_state)

    with st.expander(T("⏰ تذكير يومي", "⏰ Daily reminder")):
        st.caption(T("أضف إلى تقويم هاتفك موعداً يتكرر كل يوم ليذكّرك بحفظ قياسك. "
                     "افتح الملف بعد تحميله ثم اختر « إضافة » (Google Calendar أو تقويم iPhone أو Outlook).",
                     "Add a daily event to your phone's calendar to remind you to save your measurement. "
                     "Open the downloaded file and choose “Add” (Google Calendar, iPhone Calendar or Outlook)."))
        remind_at = st.time_input(T("ساعة التذكير", "Reminder time"), reminder.DEFAULT_TIME, step=timedelta(minutes=15),
                                  key="remind_at")
        ics_lang = i18n.lang()
        st.download_button(
            T("📅 أضف التذكير إلى تقويمي", "📅 Add the reminder to my calendar"), width="stretch", on_click="ignore",
            mime="text/calendar",
            data=lambda: reminder.ics_calendar(remind_at, privacy.app_base_url(st.secrets), start=today, lang=ics_lang),
            file_name="sunan-reminder.ics",
        )

    # Objectifs : préremplis avec ceux de la dernière mesure de ce nom, enregistrés avec la prochaine
    saved_goals = goals.latest_goals(user_history)
    with st.expander(T("🎯 أهدافي", "🎯 My goals")):
        st.caption(T("هدف لكل مؤشر (0 = بلا هدف) وعدد أيام الحفظ في الأسبوع. تُقاس على آخر 7 أيام.",
                     "A target for each indicator (0 = none) and how many days a week to save. Measured over the last 7 days."))
        goal_values = {}
        for col, label in INDICATORS:
            goal_values[col] = st.slider(tr(label), 0, 100, saved_goals.scores[col], step=goals.SCORE_STEP,
                                         key=f"goal_{col}_{clean_user_name}")
        goal_days = st.slider(T("📅 أيام الحفظ في الأسبوع", "📅 Days saved per week"), 0, 7, saved_goals.days,
                              key=f"goal_days_{clean_user_name}")
    my_goals = goals.Goals(eff=goal_values["Score_Eff"], def_s=goal_values["Score_Def"], coh=goal_values["Score_Coh"],
                           days=goal_days)

    with st.expander(T("⚙️ المعايير الرقمية", "⚙️ Digital criteria"), expanded=False):
        # Clés fixes : un libellé traduit ne doit pas réinitialiser les réponses quand on change de langue
        d_hours = st.slider(T("ساعات التصفح", "Browsing hours"), 0.0, 16.0, 4.0, key="d_hours")
        p_ratio = st.slider(T("نسبة الإنتاج", "Production ratio"), 0.0, 1.0, 0.2, key="p_ratio")
        projects = st.number_input(T("مشاريع منجزة", "Completed projects"), 0, 50, 0, key="projects")
        quality = st.select_slider(T("جودة المخرج", "Output quality"), [1, 2, 3, 4, 5], value=3, key="quality")
        orig = st.number_input(T("بصمة أصلية", "Original posts"), 0, 50, 1, key="orig")
        replies = st.number_input(T("ردود", "Replies"), 0, 100, 5, key="replies")
        emotion = st.slider(T("الاتزان", "Composure"), 0, 10, 5, key="emotion")
        align = st.slider(T("وضوح الغاية", "Clarity of purpose"), 0, 10, 5, key="align")
        team = st.checkbox(T("عمل جماعي", "Teamwork"), key="team")

    calc_btn = st.button(T("🚀 تحليل الوعي الحضاري", "🚀 Analyse my civilizational awareness"), type="primary", width="stretch")
    st.caption(f"[{T('🔒 الخصوصية والشروط', '🔒 Privacy and terms')}]({privacy.page_url(st.secrets)})")

inputs = Inputs(
    idea_focus=idea_focus, accumulation=acc.score, days_recorded=acc.total_days,
    daily_sunna=sunna.id, daily_done=bool(daily_done), d_hours=float(d_hours), p_ratio=float(p_ratio),
    projects=int(projects), quality=int(quality), orig=int(orig), replies=int(replies),
    emotion=int(emotion), align=int(align), team=bool(team),
)

# --- 6. DASHBOARD PRINCIPAL ---
show_hero(clean_user_name, badge_state.current_streak, len(badge_state.earned), today)
reminder_slot = st.empty()   # rempli à la fin : une sauvegarde faite plus bas compte déjà
saved_now = False
tab_today, tab_path, tab_group = st.tabs([T("🧭 تحليل اليوم", "🧭 Today's analysis"), T("📈 مساري", "📈 My path"),
                                         T("👥 مجموعتي", "👥 My group")])

with tab_today:
    if calc_btn:
        errors, warnings = validate_inputs(clean_user_name, inputs)
        for msg in warnings:
            st.warning(tr(msg))

        if errors:
            for msg in errors:
                st.error(tr(msg))
        else:
            st.toast(T('جاري حساب معادلة الزمن...', 'Computing the time equation...'), icon='⏳')
            time.sleep(0.5)
            # On garde les réponses avec les scores : c'est ce qui sera sauvegardé.
            # La date de l'analyse est gardée : la sunna du jour et l'accumulation n'y valent que ce jour-là.
            st.session_state['res'] = {"inputs": inputs, "scores": compute_scores(inputs), "date": today}

    res = st.session_state['res']
    if isinstance(res, dict):
        res_inputs, scores = res["inputs"], res["scores"]
        eff, def_s, coh, diag = scores.eff, scores.def_s, scores.coh, scores.diag

        # 1. TIME AUDIT - Équation du temps de Bennabi
        lost_h, lost_books, lost_khatm = calculate_time_audit(res_inputs.d_hours, res_inputs.p_ratio)

        # 2. CIVILIZATION CYCLE - Cycle d'Ibn Khaldoun
        stage_name, stage_val, stage_color = get_civilization_stage(eff, def_s, coh)
        with st.container(border=True, key="card_cycle"):
            st.markdown(T("### 🔄 موقعك في الدورة الحضارية: ", "### 🔄 Your place in the civilizational cycle: ") + tr(stage_name))
            steps = "".join(f'<span class="{"on" if stage_val >= at else ""}">{tr(name)}</span>'
                            for name, at in (("السبات", 15), ("الميلاد", 40), ("الصعود", 70), ("الاستواء", 90), ("الرشد", 100)))
            st.markdown(f"""
                <div class="cycle-bar"><div class="cycle-fill" style="width: {stage_val}%;
                    background: linear-gradient(270deg, {stage_color}aa, {stage_color});"></div></div>
                <div class="cycle-steps">{steps}</div>
            """, unsafe_allow_html=True)

        # 3. KPIs
        k1, k2, k3 = st.columns(3)
        explanation = explain_scores(res_inputs)
        for box, value, title, key in ((k1, eff, tr("الفعالية"), "eff"), (k2, def_s, tr("المناعة"), "def_s"),
                                       (k3, coh, tr("التماسك"), "coh")):
            with box, st.container(border=True, key=f"card_{key}"):
                st.plotly_chart(create_gauge(value, title), width="stretch", config=STATIC_CHART)
                show_explanation(explanation[key])

        # 1. TIME AUDIT - Équation du temps de Bennabi
        with st.container(border=True, key="card_time"):
            st.markdown(T("### ⏳ تدقيق الزمن (معادلة بن نبي)", "### ⏳ Time audit (Bennabi's equation)"))
            c1, c2, c3 = st.columns(3)
            c1.metric(T("الساعات المهدرة شهرياً", "Hours wasted per month"), f"{int(lost_h)}h",
                      delta=T("- وقت ضائع", "- lost time"), delta_color="inverse")
            c2.metric(T("كتب ضائعة", "Books not read"), T(f"{lost_books} كتاب", f"{lost_books} books"),
                      delta=T("فرصة معرفية", "a chance to learn"), delta_color="off")
            c3.metric(T("ختمات قرآن ضائعة", "Qur'an readings missed"), T(f"{lost_khatm} ختمة", f"{lost_khatm} khatmas"),
                      delta=T("فرصة روحية", "a spiritual chance"), delta_color="off")

        # 4. Rapport & Comparatif
        col_c, col_r = st.columns([1.2, 1])
        with col_c:
            my_res = get_resources(diag)
            plan = T("🚀 خطة الإنقاذ", "🚀 Rescue plan")
            items = "".join(f"<div class=task-item>💊 {tr(r)}</div>" for r in my_res)
            st.markdown(f'<div class="challenge-box"><h3>{plan} ({tr(diag)})</h3>{items}</div>', unsafe_allow_html=True)

        with col_r:
            axes = [tr("الفعالية"), tr("المناعة"), tr("التماسك")]
            fig = go.Figure(go.Scatterpolar(r=[eff, def_s, coh, eff], theta=axes + axes[:1], fill='toself', fillcolor='rgba(168, 50, 127, 0.22)', line=dict(color='#ffb300', width=4)))
            fig.update_layout(polar=dict(bgcolor='rgba(0,0,0,0)', radialaxis=dict(visible=True, range=[0, 100], showticklabels=False),
                                         angularaxis=dict(tickfont=dict(size=12))), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font=dict(family="Cairo"),
                              height=300, margin=dict(l=85, r=85, t=40, b=40))
            st.plotly_chart(fig, width="stretch", config=STATIC_CHART)

            # Note du jour : privée, relue seulement par le compte propriétaire du nom (voir sunan/notes.py)
            note_text = ""
            if account:   # note privée : seulement connecté, chaque note reste liée au compte qui l'écrit
                note_text = notes.normalize_note(st.text_area(
                    T("📝 ملاحظة اليوم (اختياري)", "📝 Today's note (optional)"), key=f"note_{today.isoformat()}",
                    max_chars=notes.MAX_NOTE_LENGTH, height=90,
                    placeholder=T("ما الذي ساعدك اليوم؟ وما الذي عطّلك؟", "What helped you today? What held you back?")))
                st.caption(T("🔒 تُحفظ مع قياسك ولا يراها غيرك (ولا المجموعة): تجدها في « 📈 مساري ».",
                             "🔒 Saved with your measurement, seen by nobody else (not even your group): "
                             "find it in “📈 My path”."))
            elif auth_on:
                st.caption(T("📝 ادخل بحساب Google لتكتب ملاحظة يومية خاصة بك.",
                             "📝 Sign in with Google to write a private daily note."))

            # Rapport PDF généré seulement au clic (fonction passée à `data`) : rien n'est calculé sinon
            report_history = user_history
            report_lang = i18n.lang()   # le rapport est construit hors du fil de la session : langue figée ici

            def make_report():
                return report.build_report(
                    clean_user_name, res.get("date", today), res_inputs, scores, acc,
                    weekly_challenges(report_history, res.get("date", today), res_inputs.daily_done),
                    daily_trend(report_history),
                    badges=badges.badge_status(list(report_history['Date']) if not report_history.empty else [],
                                               res.get("date", today)),
                    monthly=monthly.monthly_review(report_history, res.get("date", today)),
                    lang=report_lang,
                    goals=goals.goal_progress(report_history, my_goals, res.get("date", today)),
                    note=note_text,
                )

            st.download_button(
                T("📄 تحميل التقرير (PDF)", "📄 Download the report (PDF)"), data=make_report, on_click="ignore", width="stretch",
                file_name=f"sunan-{res.get('date', today).isoformat()}{'-en' if report_lang == 'en' else ''}.pdf", mime="application/pdf",
                help=T("نتائج هذا التحليل، تفسيرها، انتظامك وشاراتك، ومسارك خلال آخر 30 يوماً.",
                       "This analysis, its explanation, your regularity and badges, and your last 30 days."),
            )

            if st.button(T("💾 حفظ في الأرشيف الحضاري", "💾 Save to the archive"), type="primary", width="stretch"):
                if not clean_user_name or clean_user_name == DEFAULT_USER_NAME:
                    st.error(T("يرجى اختيار اسم مستخدم حقيقي قبل الحفظ.", "Please choose a real user name before saving."))
                elif history_error:
                    # Sans l'historique, on ne peut vérifier ni la propriété du nom ni l'accumulation : on refuse
                    st.error(T("⚠️ تعذّر تحميل السجل للتحقق من الاسم، لم يتم الحفظ. حاول لاحقاً.",
                               "⚠️ Could not load the history to check the name; nothing was saved. Try again later."))
                elif name_locked:
                    st.error(T("🔒 هذا الاسم محمي بحساب Google آخر: لم يتم الحفظ.",
                               "🔒 This name is protected by another Google account: nothing was saved."))
                elif res.get("date") != today:
                    st.error(T("⏳ هذا التحليل من يوم سابق: أعد التحليل قبل الحفظ (سُنّة اليوم والتراكمية تغيّرتا).",
                               "⏳ This analysis is from an earlier day: analyse again before saving "
                               "(today's sunna and your accumulation have changed)."))
                else:
                    sheet, err = get_google_sheet()
                    if err:
                        st.error(T("تعذّر الاتصال بالأرشيف السحابي، لم يتم الحفظ.",
                                   "Could not reach the cloud archive; nothing was saved.") + f" ({err})")
                    else:
                        try:
                            # Écrit puis ajoute la ligne au cache partagé, sans relire toute la feuille
                            _history_cache().write(lambda: storage.append_measure(
                                sheet, clean_user_name, res_inputs, scores, group=group_code, account=my_id,
                                goals=my_goals.encode(), note=note_text if my_id else ""))
                        except Exception as e:
                            st.error(T("فشل الحفظ في الأرشيف", "Saving failed") + f": {type(e).__name__}: {e}")
                        else:
                            saved_now = True
                            st.balloons(); st.success(T("تم التوثيق!", "Saved!"))
                            for b in badges_to_win:
                                unit = (T("يوماً متتالياً", "days in a row") if b.family == "streak" else T("يوماً", "days"))
                                st.success(T("🏅 شارة جديدة: ", "🏅 New badge: ") + f"{b.label} ({b.threshold} {unit})")
    else:
        show_welcome()

# Après une sauvegarde, les onglets suivants repartent de l'historique à jour (le cache contient la nouvelle
# ligne) : sinon le jour enregistré et les nouveaux objectifs n'y apparaîtraient qu'à l'interaction suivante.
if saved_now:
    df_all, history_error = load_history_data()
    if not history_error:
        user_history = df_all[df_all['Name'] == clean_user_name]
        saved_goals = goals.latest_goals(user_history)

# --- 7. COMPARAISON AU GROUPE & HISTORIQUE ---
with tab_path:
    if history_error:
        st.error(T("⚠️ تعذّر تحميل السجل التاريخي من Google Sheets.", "⚠️ Could not load the history from Google Sheets.")
                 + f" ({history_error})")
    elif not df_all.empty:
        if not name_locked:
            show_goals(goals.goal_progress(user_history, my_goals, today), pending=my_goals != saved_goals)
        if not name_locked and not user_history.empty:
            show_monthly(monthly.monthly_review(user_history, today))
        if notes_visible:
            show_notes(notes.recent_notes(user_history, my_id))
        st.subheader(T("📊 موقعك مقارنة بالجيل الرقمي", "📊 Where you stand in the digital generation"))

        u_df = user_history.copy()   # vide si le nom est protégé par un autre compte
        csv_lang = i18n.lang()      # export construit hors du fil de la session : langue figée ici
        csv_notes = my_id           # notes exportées : seulement celles de ce compte
        my_avg, avg_cohort = compare_to_cohort(df_all, clean_user_name)
        if name_locked:
            my_avg = None

        col_rank1, col_rank2 = st.columns(2)
        with col_rank1:
            st.info(T("متوسط فعالية الجيل: ", "Generation's average effectiveness: ") + f"{round(avg_cohort)}%")
            st.caption(T("متوسط آخر 5 قياسات لكل مشارك", "Average of each participant's last 5 measurements"))

        with col_rank2:
            if my_avg is not None:
                diff = round(my_avg - avg_cohort)
                if diff > 0:
                    st.success(T(f"متوسطك الأخير ({round(my_avg)}%) يتفوق على متوسط الجيل بـ +{diff}% 🚀",
                                 f"Your recent average ({round(my_avg)}%) beats the generation's by +{diff}% 🚀"))
                elif diff == 0:
                    st.info(T(f"متوسطك الأخير ({round(my_avg)}%) مساوٍ لمتوسط الجيل",
                              f"Your recent average ({round(my_avg)}%) equals the generation's"))
                else:
                    st.warning(T(f"متوسطك الأخير ({round(my_avg)}%) أقل من متوسط الجيل ({diff}%)",
                                 f"Your recent average ({round(my_avg)}%) is below the generation's ({diff}%)"))
            elif not name_locked:
                st.warning(T("سجل بياناتك الأولى لتظهر في التصنيف", "Save your first data to appear in the ranking"))

        # Les mesures sans date valide sont ignorées : si aucune ne reste, pas de graphique.
        trend = daily_trend(u_df)
        if not trend.empty:
            fig_h = go.Figure()
            for (col, label), color in zip(INDICATORS, SERIES_COLORS):
                label = tr(label)
                # Valeur de chaque jour : points discrets
                fig_h.add_trace(go.Scatter(
                    x=trend.index, y=trend[col], mode='markers', name=label, legendgroup=label,
                    showlegend=False, marker=dict(size=8, color=color, opacity=0.35),
                    hovertemplate=f"{label} ({T('اليوم', 'day')}): %{{y:.1f}}<extra></extra>",
                ))
                # Tendance sur 7 jours : ligne pleine
                fig_h.add_trace(go.Scatter(
                    x=trend.index, y=trend[f"{col}_trend"], mode='lines+markers', name=label, legendgroup=label,
                    line=dict(color=color, width=2), marker=dict(size=8, color=color),
                    hovertemplate=f"{label} ({T('متوسط 7 أيام', '7-day average')}): %{{y:.1f}}<extra></extra>",
                ))
            # Étiquettes directes en bout de ligne, écartées pour ne pas se chevaucher
            last = [(trend[f"{col}_trend"].iloc[-1], tr(label)) for col, label in INDICATORS]
            for y, label in spread_labels(last, min_gap=7):
                fig_h.add_annotation(
                    x=trend.index[-1], y=y, text=label, showarrow=False,
                    xanchor='left', xshift=10, font=dict(family="Cairo"),
                )

            fig_h.update_layout(
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                font=dict(family="Cairo"),
                yaxis=dict(range=[0, 100], title=T("النقاط", "Points"), gridcolor='rgba(128,128,128,0.2)'),
                xaxis=dict(showgrid=False),
                hovermode="x unified",
                legend=dict(orientation='h', y=-0.2),
                margin=dict(r=80, t=30),
            )
            # Titre hors du graphique : un titre Plotly ne passe pas à la ligne et serait coupé sur téléphone
            st.markdown(f"**{T('📈 مسار تطورك التاريخي', '📈 Your progress over time')}**")
            st.caption(T("النقاط: قيمة اليوم · الخطوط: متوسط 7 أيام", "Dots: daily value · lines: 7-day average"))
            st.plotly_chart(fig_h, width="stretch")
            with st.expander(T("📋 جدول القيم", "📋 Table of values")):
                table = trend[[c for c, _ in INDICATORS]].round(1)
                table.columns = [tr(label) for _, label in INDICATORS]
                table.index = table.index.strftime("%Y-%m-%d")
                st.dataframe(table, width="stretch")
            # Export de toutes les mesures de ce nom (les mêmes données que le graphique, sans l'empreinte du compte)
            st.download_button(
                T("⬇️ تحميل سجلي (CSV)", "⬇️ Download my history (CSV)"), data=lambda: storage.history_csv(u_df, csv_lang, notes_account=csv_notes),
                on_click="ignore",
                file_name=f"sunan-history-{today.isoformat()}.csv", mime="text/csv",
                help=T("كل قياساتك المحفوظة بهذا الاسم مع إجاباتك، في ملف يفتحه Excel أو Google Sheets.",
                       "Every measurement saved under this name, with your answers, in a file for Excel or Google Sheets."),
            )
        elif name_locked:
            st.info(T("🔒 سجل هذا الاسم محمي بحساب Google.", "🔒 This name's history is protected by a Google account."))
        else:
            st.info(T("👋 لا توجد بيانات تاريخية لهذا الاسم بعد. اضغط على 'حفظ' لبدء الرسم البياني.",
                      "👋 No history for this name yet. Press “Save” to start the chart."))
    else:
        st.warning(T("⚠️ قاعدة البيانات فارغة حالياً.", "⚠️ The database is empty for now."))

# --- 8. GROUPE ---
with tab_group:
    if history_error:
        st.caption(T("⚠️ المجموعة غير متاحة: تعذّر تحميل السجل.", "⚠️ The group is unavailable: could not load the history."))
    else:
        st.subheader(T("👥 مجموعتك", "👥 Your group"))
        summary = group_summary(df_all, group_code, today)
        if not group_code:
            st.caption(T("اكتب رمز مجموعة في الشريط الجانبي (الرمز نفسه لكل الأعضاء) لتتابعوا انتظامكم وتحديات السُّنّة معاً.",
                         "Enter a group code in the sidebar (the same code for every member) to follow your regularity "
                         "and sunna challenges together."))
        elif summary is None:
            st.info(T(f"المجموعة « {group_code} » جديدة: ستُنشأ عند حفظ قياسك، ثم شارك رمزها مع زملائك.",
                      f"The group “{group_code}” is new: it will be created when you save, then share its code with your friends."))
        else:
            if my_group != group_code:
                st.info(T(f"ستنضمّ إلى « {group_code} » عند حفظ قياسك القادم.",
                          f"You will join “{group_code}” when you next save."))
            n = len(summary.members)
            g1, g2, g3, g4 = st.columns(4)
            g1.metric(T("الأعضاء", "Members"), n)
            g2.metric(T("حاضرون اليوم", "Present today"), f"\u2066{summary.active_today}/{n}\u2069")
            g3.metric(T("🧱 تراكمية المجموعة", "🧱 Group accumulation"), f"\u2066{summary.accumulation:g} / 10\u2069")
            g4.metric(T("🏅 تحديات الأسبوع", "🏅 Weekly challenges"), summary.challenges_7)

            ch = summary.challenge
            st.markdown(T(f"**🎯 هدف المجموعة هذا الأسبوع:** أن يحفظ كل عضو قياسه {ch.goal_per_member} أيام من آخر 7 أيام",
                          f"**🎯 This week's group goal:** every member saves on {ch.goal_per_member} of the last 7 days"))
            st.progress(min(ch.progress, 1.0),
                        text=T(f"\u2066{ch.done}/{ch.target}\u2069 يوماً · بلغه \u2066{ch.members_done}/{ch.members}\u2069 من الأعضاء",
                               f"{ch.done}/{ch.target} days · reached by {ch.members_done}/{ch.members} members"))
            if ch.complete:
                st.success(T("🎉 بلغت المجموعة هدف الأسبوع: بارك الله في ثباتكم!",
                             "🎉 The group reached this week's goal: may God bless your steadfastness!"))
            else:
                st.caption(T(f"يُحتسب لكل عضو {ch.goal_per_member} أيام على الأكثر: يتحقق الهدف حين يثبت الجميع، لا بجهد عضو واحد.",
                             f"Each member counts for {ch.goal_per_member} days at most: the goal is reached when "
                             "everyone keeps going, not through one member's effort."))

            if summary.averages:
                st.markdown(T("**متوسط المجموعة** (آخر 5 قياسات لكل عضو، مقارنة بالجيل الرقمي)",
                              "**Group average** (each member's last 5 measurements, compared with the digital generation)"))
                cols = st.columns(len(INDICATORS))
                for col_box, (col, label) in zip(cols, INDICATORS):
                    _, cohort = compare_to_cohort(df_all, None, column=col)
                    avg = summary.averages[col]
                    diff = round(avg - cohort)
                    # Écart à la moyenne du jeu, en nombre : Streamlit choisit la flèche d'après son signe ; rien si nul
                    col_box.metric(tr(label), f"{round(avg)}%", delta=diff or None)
            else:
                st.caption(T(f"تظهر متوسطات الدرجات عند انضمام {MIN_MEMBERS_FOR_AVERAGES} أعضاء على الأقل، "
                             "حتى لا تُكشف درجة أحد.",
                             f"Score averages appear once at least {MIN_MEMBERS_FOR_AVERAGES} members have joined, "
                             "so that nobody's score is revealed."))

            st.dataframe(summary.members.rename(columns=tr), hide_index=True, width="stretch")
            st.caption(T("يُعرض انتظام كل عضو فقط، لا درجاته: المجموعة للتشجيع لا للمنافسة.",
                         "Only each member's regularity is shown, not their scores: the group is for encouragement, not competition."))

            # Responsable : premier compte Google connecté ayant enregistré avec ce code (voir auth.group_leader)
            if auth_on and my_group == group_code:
                leader = auth.group_leader(df_all, group_code)
                if account and leader == account.id:
                    with st.expander(T("👑 لوحة مشرف المجموعة", "👑 Group leader's panel"), expanded=False):
                        show_leader_dashboard(group_code)
                elif leader:
                    st.caption(T(f"👑 مشرف المجموعة: {auth.account_name(df_all, leader)} "
                                 "(يرى مشاركة الأعضاء يوماً بيوم، لا درجاتهم).",
                                 f"👑 Group leader: {auth.account_name(df_all, leader)} "
                                 "(sees members' day-by-day participation, not their scores)."))
                else:
                    st.caption(T("👑 أول عضو يحفظ قياسه بهذا الرمز وهو متصل بحساب Google يصبح مشرف المجموعة.",
                                 "👑 The first member to save with this code while signed in with Google becomes the group leader."))

# --- 9. RAPPEL DU JOUR (au-dessus des onglets) ---
if can_save:
    with reminder_slot.container():
        show_reminder(reminder.day_status(saved_dates + ([today] if saved_now else []), today),
                      () if saved_now else badges_to_win)
