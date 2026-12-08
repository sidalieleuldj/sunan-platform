import html
import time
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from sunan import auth, badges, history, monthly, privacy, reminder, report, storage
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
st.set_page_config(page_title="منصة السُّنَن الرقمية - Ultimate", page_icon="🕌", layout="wide")

# --- 2. THÈME & CSS ---
# Le thème (clair / sombre) est géré par Streamlit : voir .streamlit/config.toml.
# Changer de thème dans le menu ⋮ ne relance pas ce script : aucune couleur ne doit donc
# dépendre du thème ici. Les textes des graphiques prennent la couleur du thème actif
# (thème Plotly de Streamlit), et les couleurs ci-dessous sont lisibles sur les deux fonds.
SERIES_COLORS = ["#257de0", "#f47230", "#00b894"]  # palette validée daltonisme, clair et sombre
GAUGE_BAR = "#2e8b57"

st.markdown(f"""
<style>
    html, body, [class*="css"] {{ text-align: right; }}
    .stMarkdown, p, h1, h2, h3, h4, label, .stAlert, ul, ol, li {{ text-align: right !important; direction: rtl !important; }}
    .block-container {{ padding-top: 3.6rem; max-width: 1180px; }}

    /* Cartes : fonds et ombres translucides, lisibles sur les thèmes clair et sombre */
    [data-testid="stMetric"] {{ background: rgba(128,128,128,0.07); border: 1px solid rgba(128,128,128,0.16);
        border-radius: 18px; padding: 14px 18px; }}
    [class*="st-key-card"] {{ background: rgba(128,128,128,0.045); box-shadow: 0 6px 24px rgba(0,0,0,0.05); }}
    [class*="st-key-card"] h3, [class*="st-key-card"] h4 {{ margin-top: 0; padding-top: 0; }}
    h3 {{ font-weight: 800 !important; }}

    /* En-tête */
    .hero {{ position: relative; overflow: hidden; border-radius: 26px; padding: 30px 34px 26px; margin-bottom: 1.4rem;
        background: radial-gradient(circle at 12% 20%, rgba(212,173,85,0.45) 0, transparent 38%),
                    linear-gradient(135deg, #0f4c32 0%, #1f7a4d 55%, #2c9a6a 100%);
        box-shadow: 0 14px 36px rgba(15,76,50,0.28); }}
    .hero::after {{ content: ""; position: absolute; left: -60px; bottom: -80px; width: 260px; height: 260px;
        border-radius: 50%; border: 36px solid rgba(255,255,255,0.07); }}
    .hero h1 {{ color: #fff !important; margin: 0; padding: 0; font-weight: 800; font-size: 2.15rem; line-height: 1.35; }}
    .hero p.sub {{ color: rgba(255,255,255,0.86) !important; margin: 4px 0 16px; font-size: 1.05rem; }}
    .chips {{ display: flex; flex-wrap: wrap; gap: 8px; direction: rtl; position: relative; z-index: 1; }}
    .chip {{ background: rgba(255,255,255,0.15); border: 1px solid rgba(255,255,255,0.28); color: #fff;
        border-radius: 999px; padding: 4px 14px; font-size: 0.92rem; font-weight: 600; }}

    @media (max-width: 640px) {{
        .hero {{ padding: 22px 20px 18px; border-radius: 20px; }}
        .hero h1 {{ font-size: 1.5rem; }}
        .hero p.sub {{ font-size: 0.95rem; }}
        .chip {{ font-size: 0.82rem; padding: 3px 10px; }}
    }}

    /* Barre latérale */
    .brand {{ display: flex; align-items: center; gap: 12px; direction: rtl; margin: -8px 0 8px; }}
    .brand .logo {{ width: 48px; height: 48px; border-radius: 14px; display: grid; place-items: center; font-size: 26px;
        background: linear-gradient(135deg, #1f7a4d, #2c9a6a); box-shadow: 0 6px 16px rgba(31,122,77,0.3); }}
    .brand b {{ display: block; font-size: 1.15rem; font-weight: 800; }}
    .brand small {{ opacity: 0.65; }}
    [data-testid="stSidebar"] h3 {{ font-size: 1.05rem !important; padding-bottom: 0.2rem; }}
    .sunna-card {{ border-radius: 16px; padding: 14px 16px; margin-bottom: 10px; line-height: 1.8;
        background: linear-gradient(135deg, rgba(212,173,85,0.24), rgba(212,173,85,0.07));
        border: 1px solid rgba(212,173,85,0.55); }}

    /* Onglets en pilules */
    .stTabs {{ direction: rtl; }}
    .stTabs [data-testid="stPlotlyChart"], .stTabs [data-testid="stDataFrame"] {{ direction: ltr; }}
    .stTabs [data-baseweb="tab-list"] {{ gap: 8px; margin-bottom: 0.6rem; }}
    .stTabs [data-baseweb="tab"] p {{ font-weight: 700; font-size: 1rem; }}
    .stTabs [data-baseweb="tab"] {{ border-radius: 999px !important; padding: 6px 18px; background: rgba(128,128,128,0.09); height: auto; }}
    .stTabs [aria-selected="true"] {{ background: rgba(31,122,77,0.18); }}
    .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}

    /* Rappel du jour */
    .reminder {{ display: flex; gap: 14px; align-items: center; direction: rtl; border-radius: 18px; padding: 14px 18px;
        margin: -0.4rem 0 1rem; background: linear-gradient(135deg, rgba(244,114,48,0.20), rgba(244,114,48,0.06));
        border: 1px solid rgba(244,114,48,0.5); }}
    .reminder.calm {{ background: linear-gradient(135deg, rgba(37,125,224,0.16), rgba(37,125,224,0.05));
        border-color: rgba(37,125,224,0.45); }}
    .reminder .icon {{ font-size: 1.9rem; line-height: 1; }}
    .reminder b {{ display: block; font-size: 1.05rem; }}
    .reminder span {{ opacity: 0.8; font-size: 0.92rem; }}

    /* Accueil avant la première analyse */
    .step {{ font-size: 2rem; line-height: 1; margin-bottom: 6px; }}

    /* Plan d'action (couleur dorée translucide) */
    .challenge-box {{ background: linear-gradient(135deg, rgba(212,173,85,0.22), rgba(212,173,85,0.06));
        border-radius: 20px; padding: 20px 22px; border: 1px solid rgba(212,173,85,0.6); margin: 8px 0 16px; }}
    .challenge-box h3 {{ margin-top: 0; }}
    .task-item {{ background: rgba(128,128,128,0.08); border-radius: 12px; padding: 8px 12px; margin-top: 8px; }}

    /* Résumé anglais de la page de confidentialité : de gauche à droite */
    .st-key-privacy_en .stMarkdown, .st-key-privacy_en p, .st-key-privacy_en h2, .st-key-privacy_en ul, .st-key-privacy_en li {{ direction: ltr !important; text-align: left !important; }}

    /* Cycle de vie */
    .cycle-bar {{ width: 100%; height: 16px; background-color: rgba(128, 128, 128, 0.18); border-radius: 999px; margin-top: 10px; overflow: hidden; direction: rtl; }}
    .cycle-fill {{ height: 100%; border-radius: 999px; transition: width 1s ease-in-out; }}
    .cycle-steps {{ display: flex; justify-content: space-between; direction: rtl; font-size: 0.85rem; opacity: 0.75; margin-top: 6px; }}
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
        title = {'text': title, 'font': {'size': 20, 'color': "#c9a44c", 'family': "Cairo"}},
        gauge = {
            'axis': {'range': [None, 100], 'tickwidth': 1},
            'bar': {'color': GAUGE_BAR},
            'bgcolor': "rgba(0,0,0,0)", 'borderwidth': 2, 'bordercolor': "#c9a44c",
            'steps': [{'range': [0, 45], 'color': 'rgba(255, 69, 0, 0.2)'}, {'range': [45, 75], 'color': 'rgba(255, 215, 0, 0.2)'}, {'range': [75, 100], 'color': 'rgba(30, 86, 49, 0.2)'}],
        }))
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', font={'family': "Cairo"}, height=220, margin=dict(l=30, r=30, t=40, b=20))
    return fig

def show_explanation(parts):
    """Affiche ce qui compose un score : une ligne par facteur, avec son effet en points."""
    with st.expander("🔍 لماذا هذه النتيجة؟"):
        # \u2066 ... \u2069 : isole le nombre en gauche-à-droite pour que le signe reste devant (« +15.0 »)
        lines = [f"- {label}: **\u2066{value:+.1f}\u2069**" for label, value in parts if abs(value) >= 0.05]
        st.markdown("\n".join(lines) if lines else "- لا توجد عوامل مؤثرة")
        st.caption(f"المجموع = \u2066{sum(v for _, v in parts):.1f}\u2069")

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
    st.markdown(f"[↩️ العودة إلى التطبيق]({privacy.app_base_url(st.secrets) or './'})")
    st.stop()

def delete_account_panel(account):
    """Suppression, par un compte connecté, de toutes ses mesures (irréversible)."""
    try:
        count = len(storage.account_row_numbers(_history_cache().rows(_read_sheet_rows), account.id))
    except Exception:
        st.caption("⚠️ تعذّر تحميل السجل: الحذف غير متاح الآن، حاول لاحقاً.")
        return
    if not count:
        st.caption("لا توجد قياسات محفوظة لحسابك.")
        return
    st.caption(f"سيُحذف نهائياً كل ما حفظته بهذا الحساب: {count} قياس، مع رموز المجموعات، "
               "ويصبح اسمك متاحاً من جديد. لا يمكن التراجع.")
    sure = st.checkbox("أفهم أن الحذف نهائي", key="confirm_delete")
    if st.button("🗑️ حذف كل بياناتي نهائياً", disabled=not sure, type="primary"):
        sheet, err = get_google_sheet()
        if err:
            st.error(f"تعذّر الاتصال بالأرشيف السحابي، لم يُحذف شيء. ({err})")
            return
        try:
            n = storage.delete_account(sheet, account.id)
        except Exception as e:
            _history_cache().invalidate()  # suppression peut-être partielle : relire la feuille
            st.error(f"فشل الحذف: {type(e).__name__}: {e}")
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
        st.caption("لا شارات بعد: احفظ قياسك ثلاثة أيام متتالية لتنال أولاها.")
    st.caption(f"🔗 أطول سلسلة: {state.best_streak} يوم · 📆 مجموع الأيام: {state.total_days}")
    nxt = state.next_streak
    if nxt:
        st.progress(min(state.current_streak / nxt.threshold, 1.0),
                    text=f"{nxt.label}: {state.current_streak}/{nxt.threshold} يوماً متتالياً")
    nxt = state.next_total
    if nxt:
        st.progress(state.total_days / nxt.threshold, text=f"{nxt.label}: {state.total_days}/{nxt.threshold} يوماً")
    if not (state.next_streak or state.next_total):
        st.success("🌟 نلت كل الشارات: ثبّت الله خطاك!")

def show_leader_dashboard(code):
    """Participation du groupe pour son responsable : jours d'activité, objectif, absences. Jamais de scores."""
    days = member_days(df_all, code, today)
    part = daily_participation(days, today, days=28)
    fig = go.Figure(go.Bar(x=part.index, y=part.values, marker_color=SERIES_COLORS[0],
                           hovertemplate="%{x|%Y-%m-%d}: %{y}<extra></extra>"))
    fig.update_layout(title="الأعضاء الذين حفظوا قياسهم كل يوم (آخر 28 يوماً)", height=260,
                      margin=dict(l=20, r=20, t=40, b=20), yaxis=dict(dtick=1, rangemode="tozero"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Cairo"))
    st.plotly_chart(fig, width="stretch")

    st.markdown("**🎯 هدف المجموعة في الأسابيع الأربعة الأخيرة**")
    rows = [[f"\u2066{(end - timedelta(days=6)).isoformat()} – {end.isoformat()}\u2069",
             f"\u2066{round(100 * min(ch.progress, 1))}%\u2069", f"\u2066{ch.members_done}/{ch.members}\u2069",
             "✅" if ch.complete else "—"]
            for end, ch in weekly_goal_history(days, today, weeks=4)]
    st.dataframe(pd.DataFrame(rows, columns=["الأسبوع", "التقدّم", "بلغوا الهدف", "تحقق"]).iloc[::-1],
                 hide_index=True, width="stretch")

    absent = members_to_encourage(days, today, min_days=3)
    if absent:
        st.markdown("**🤝 أعضاء يحتاجون تشجيعاً** (لم يحفظوا منذ 3 أيام أو أكثر)")
        st.markdown("\n".join(f"- {name}: منذ {n} يوماً" for name, n in absent))
    else:
        st.caption("🌟 كل الأعضاء حفظوا قياسهم خلال الأيام الثلاثة الأخيرة.")
    st.caption("لا تظهر هنا درجات أحد: لوحة المشرف لمتابعة المشاركة والتشجيع فقط.")
    # Rapport PDF du groupe, généré seulement au clic
    summary_now = group_summary(df_all, code, today)
    st.download_button(
        "📄 تقرير المجموعة (PDF)", on_click="ignore", width="stretch", mime="application/pdf",
        data=lambda: report.build_group_report(code, today, summary_now, days,
                                               leader=auth.account_name(df_all, account.id) if account else None),
        file_name=f"sunan-group-{today.isoformat()}.pdf",
        help="ملخص المجموعة لمشاركته: الانتظام، المشاركة اليومية، هدف الأسابيع الأربعة، ومن يحتاج تشجيعاً. بلا درجات فردية.",
    )

def show_hero(name, streak, n_badges, day):
    """Bandeau d'accueil : titre, salutation et repères du jour (série, badges, date)."""
    chips = [f"📅 \u2066{day.isoformat()}\u2069"]
    if streak:
        chips.insert(0, f"🔥 {streak} يوم متتالٍ")
    chips.insert(0, f"🏅 \u2066{n_badges}/{len(badges.ALL_BADGES)}\u2069 شارات")
    hello = f"أهلاً {html.escape(name)}، " if name and name != DEFAULT_USER_NAME else ""
    st.markdown(
        f'<div class="hero"><h1>🕌 منصة السُّنَن الرقمية</h1>'
        f'<p class="sub">{hello}قِس فعاليتك ومناعتك وتماسكك، وابنِ على عمل الأمس.</p>'
        f'<div class="chips">{"".join(f"<span class=chip>{c}</span>" for c in chips)}</div></div>',
        unsafe_allow_html=True,
    )

def show_reminder(status, to_win):
    """Bandeau du jour si le quiz n'est pas encore enregistré aujourd'hui (rien sinon)."""
    if status.saved_today:
        return
    if status.streak_at_risk:
        icon, cls = "🔥", ""
        title = f"لم تحفظ قياس اليوم بعد: احفظه لتحافظ على سلسلة {status.streak} {'يوم' if status.streak == 1 else 'أيام'}"
    elif status.total_days:
        icon, cls, title = "⏰", "calm", "لم تحفظ قياس اليوم بعد: ابدأ سلسلة جديدة"
    else:
        return   # première visite : l'accueil en trois étapes suffit
    hint = "حلّل ثم احفظ قبل نهاية اليوم."
    if to_win:
        hint += " وستنال: " + "، ".join(b.label for b in to_win)
    st.markdown(f'<div class="reminder {cls}"><div class="icon">{icon}</div>'
                f'<div><b>{html.escape(title)}</b><span>{html.escape(hint)}</span></div></div>',
                unsafe_allow_html=True)

def show_monthly(review):
    """Bilan du mois en cours, comparé au mois précédent (jours enregistrés seulement)."""
    cur, prev = review.current, review.previous
    with st.container(border=True, key="card_month"):
        st.markdown(f"### 🗓️ حصيلة {cur.label}")
        if not cur.days_saved:
            st.caption(f"لم تحفظ أي قياس في {cur.label} بعد: احفظ قياس اليوم لتبدأ حصيلة الشهر.")
            return
        has_prev = prev.days_saved > 0
        st.caption(f"مقارنة بـ{prev.label}" if has_prev else f"لا قياسات في {prev.label} للمقارنة.")
        cols = st.columns(1 + len(INDICATORS))
        rate_diff = round(100 * (cur.rate - prev.rate))
        cols[0].metric("🧱 الانتظام", f"\u2066{round(100 * cur.rate)}%\u2069",
                       delta=f"{rate_diff:+d}%" if has_prev and rate_diff else None,
                       help=f"{cur.days_saved} يوماً محفوظاً من {cur.days_elapsed} يوماً مضت من الشهر.")
        for box, (col, label) in zip(cols[1:], INDICATORS):
            d = review.delta(col)
            box.metric(label, f"{round(cur.averages[col])}%", delta=round(d, 1) if d is not None and round(d, 1) else None)
        st.caption(f"📅 {cur.days_saved} يوماً محفوظاً من {cur.days_elapsed} · 🔗 أطول سلسلة: {cur.best_streak} · "
                   f"🤲 سنن أُنجزت: {cur.sunna_done}")
        best = review.most_improved
        if best:
            st.success(f"🌟 أكبر تقدّم هذا الشهر: {best[1]} (\u2066+{best[2]:.1f}\u2069 نقطة)")

def show_welcome():
    """Avant la première analyse : les trois étapes, en cartes."""
    st.markdown("### 👋 ابدأ في ثلاث خطوات")
    steps = [
        ("✍️", "عرّف بنفسك", "اكتب اسمك في الشريط الجانبي، ورمز مجموعتك إن أردت المتابعة مع زملائك."),
        ("🎚️", "اضبط معاييرك", "حدّد محور تركيزك وأجب عن المعايير الرقمية بصدق: لا يراها غيرك."),
        ("🚀", "حلّل ثم احفظ", "اضغط « تحليل الوعي الحضاري »، ثم احفظ قياسك كل يوم لترتفع تراكميتك وتنال الشارات."),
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
    st.markdown('<div class="brand"><div class="logo">🕌</div><div><b>منصة السُّنَن</b><small>قِس فعاليتك الحضارية يوماً بيوم</small></div></div>', unsafe_allow_html=True)
    # Connexion Google (optionnelle) : active seulement si la section [auth] des secrets est remplie
    auth_on = auth.auth_configured(st.secrets)
    account = auth.current_account() if auth_on else None
    my_id = account.id if account else ""
    if account:
        st.caption(f"👤 متصل: {account.email}")
        if st.button("🚪 خروج"):
            st.logout()
        deleted = st.session_state.pop("account_deleted", None)
        if deleted is not None:
            st.success(f"🗑️ حُذفت بياناتك ({deleted} قياس). يمكنك البدء من جديد أو الخروج.")
        with st.expander("🗑️ حذف بياناتي"):
            delete_account_panel(account)
    elif auth_on:
        if st.button("🔐 الدخول بحساب Google"):
            st.login()
        st.caption("اختياري: يحمي اسمك وسجلّك، ويحفظ رمز مجموعتك.")

    # Connecté : on reprend le nom de la dernière mesure du compte
    default_name = auth.account_name(df_all, my_id) or DEFAULT_USER_NAME
    user_name = st.text_input("اسم المستخدم", default_name, key=f"user_name_{my_id}")
    clean_user_name = normalize_user_name(user_name)
    # Un nom enregistré par un compte n'est accessible qu'à ce compte
    owner = auth.name_owner(df_all, clean_user_name)
    name_locked = owner not in ("", my_id)
    if name_locked:
        st.warning("🔒 هذا الاسم محمي بحساب Google: سجّل الدخول بصاحبه أو اختر اسماً آخر.")
        user_history = df_all.iloc[0:0]
    else:
        user_history = df_all[df_all['Name'] == clean_user_name] if not df_all.empty else df_all
        if account and not owner and clean_user_name and clean_user_name != DEFAULT_USER_NAME:
            st.caption("🔐 سيُحجز هذا الاسم لحسابك عند الحفظ.")
    my_group = "" if name_locked else current_groups(df_all).get(clean_user_name, "")
    # Anonyme : pas de préremplissage, car les noms ne sont pas vérifiés (il suffirait de taper le nom
    # d'un membre pour voir son groupe). Connecté : on reprend le groupe enregistré par ce compte.
    group_input = st.text_input(
        "👥 رمز المجموعة (اختياري)", auth.account_group(df_all, my_id), key=f"group_code_{my_id}",
        max_chars=MAX_GROUP_CODE_LENGTH,
        help="اكتب الرمز نفسه مع زملائك لتتابعوا انتظامكم معاً. تنضمّ عند حفظ قياسك، "
             "ويرى من يعرف الرمز اسمك وانتظامك (لا درجاتك). اتركه فارغاً لمغادرة المجموعة.",
    )
    group_code = normalize_group_code(group_input)

    st.caption("🌓 لتغيير المظهر: القائمة ⋮ أعلى الصفحة ← Light (فاتح) أو Dark (داكن)")

    st.markdown("---")
    # Sunna du jour : la même pour tous aujourd'hui ; la case se remet à zéro chaque jour (clé datée)
    st.markdown("### 📅 سُنّة اليوم")
    st.markdown(f'<div class="sunna-card">{html.escape(sunna.text)}</div>', unsafe_allow_html=True)
    daily_done = st.checkbox("✅ أنجزتُ سُنّة اليوم", key=f"daily_done_{today.isoformat()}",
                             help=f"عند إنجازها تُضاف {DAILY_SUNNA_BONUS} نقاط إلى مؤشر {INDICATOR_NAMES[sunna.indicator]}.")
    st.caption(f"🏅 {weekly_challenges(user_history, today, daily_done)}/7 تحديات أنجزتها هذا الأسبوع"
               f" · تقوّي: {INDICATOR_NAMES[sunna.indicator]} (+{DAILY_SUNNA_BONUS})")
    st.markdown("---")

    st.markdown("### 🧠 المعايير السننية")
    idea_focus = st.select_slider("💡 محور التركيز (بن نبي)", options=FOCUS_OPTIONS, value="عالم الأشخاص")
    # L'accumulation n'est plus déclarée : elle est mesurée à partir des jours enregistrés.
    acc = measure_accumulation(user_history['Date'] if not user_history.empty else [])
    st.metric("🧱 التراكمية (برغوث)", f"\u2066{acc.score:g} / 10\u2069",
              help="تُحسب من انتظام حفظ قياساتك: نصفها لعدد أيام الحفظ في آخر 7 أيام، ونصفها لعدد الأيام المتتالية (حتى 7). قياس اليوم محسوب.")
    st.caption(f"🔗 {acc.streak} يوم متتالٍ · 📅 {acc.days_7}/7 أيام هذا الأسبوع")
    if history_error:
        st.caption("⚠️ تعذّر تحميل السجل: التراكمية محسوبة على قياس اليوم فقط، والحفظ متوقف مؤقتاً.")
    elif acc.total_days < NEW_USER_DAYS:
        st.caption(f"🌱 بداية الطريق (اليوم {acc.total_days} من {NEW_USER_DAYS}): احفظ قياسك كل يوم لترتفع تراكميتك. "
                   "لا يُطبَّق تشخيص « الهدر الزمني » قبل ذلك.")

    # Badges d'assiduité : jours enregistrés seulement (l'analyse du jour compte une fois sauvegardée)
    saved_dates = list(user_history['Date']) if not user_history.empty else []
    badge_state = badges.badge_status(saved_dates, today)
    can_save = not history_error and not name_locked and clean_user_name not in ("", DEFAULT_USER_NAME)
    badges_to_win = badges.badges_if_saved_today(saved_dates, today) if can_save else ()
    if badges_to_win:
        st.caption("🎯 احفظ قياسك اليوم لتنال: " + "، ".join(b.label for b in badges_to_win))
    with st.expander(f"🏅 شاراتي (\u2066{len(badge_state.earned)}/{len(badges.ALL_BADGES)}\u2069)"):
        show_badges(badge_state)

    with st.expander("⏰ تذكير يومي"):
        st.caption("أضف إلى تقويم هاتفك موعداً يتكرر كل يوم ليذكّرك بحفظ قياسك. "
                   "افتح الملف بعد تحميله ثم اختر « إضافة » (Google Calendar أو تقويم iPhone أو Outlook).")
        remind_at = st.time_input("ساعة التذكير", reminder.DEFAULT_TIME, step=timedelta(minutes=15), key="remind_at")
        st.download_button(
            "📅 أضف التذكير إلى تقويمي", width="stretch", on_click="ignore", mime="text/calendar",
            data=lambda: reminder.ics_calendar(remind_at, privacy.app_base_url(st.secrets), start=today),
            file_name="sunan-reminder.ics",
        )

    with st.expander("⚙️ المعايير الرقمية", expanded=False):
        d_hours = st.slider("ساعات التصفح", 0.0, 16.0, 4.0)
        p_ratio = st.slider("نسبة الإنتاج", 0.0, 1.0, 0.2)
        projects = st.number_input("مشاريع منجزة", 0, 50, 0)
        quality = st.select_slider("جودة المخرج", [1, 2, 3, 4, 5], value=3)
        orig = st.number_input("بصمة أصلية", 0, 50, 1)
        replies = st.number_input("ردود", 0, 100, 5)
        emotion = st.slider("الاتزان", 0, 10, 5)
        align = st.slider("وضوح الغاية", 0, 10, 5)
        team = st.checkbox("عمل جماعي")

    calc_btn = st.button("🚀 تحليل الوعي الحضاري", type="primary", width="stretch")
    st.caption(f"[🔒 الخصوصية والشروط]({privacy.page_url(st.secrets)})")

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
tab_today, tab_path, tab_group = st.tabs(["🧭 تحليل اليوم", "📈 مساري", "👥 مجموعتي"])

with tab_today:
    if calc_btn:
        errors, warnings = validate_inputs(clean_user_name, inputs)
        for msg in warnings:
            st.warning(msg)

        if errors:
            for msg in errors:
                st.error(msg)
        else:
            st.toast('جاري حساب معادلة الزمن...', icon='⏳')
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
            st.markdown(f"### 🔄 موقعك في الدورة الحضارية: {stage_name}")
            steps = "".join(f'<span class="{"on" if stage_val >= at else ""}">{name}</span>'
                            for name, at in (("السبات", 15), ("الميلاد", 40), ("الصعود", 70), ("الاستواء", 90), ("الرشد", 100)))
            st.markdown(f"""
                <div class="cycle-bar"><div class="cycle-fill" style="width: {stage_val}%;
                    background: linear-gradient(270deg, {stage_color}aa, {stage_color});"></div></div>
                <div class="cycle-steps">{steps}</div>
            """, unsafe_allow_html=True)

        # 3. KPIs
        k1, k2, k3 = st.columns(3)
        explanation = explain_scores(res_inputs)
        for box, value, title, key in ((k1, eff, "الفعالية", "eff"), (k2, def_s, "المناعة", "def_s"), (k3, coh, "التماسك", "coh")):
            with box, st.container(border=True, key=f"card_{key}"):
                st.plotly_chart(create_gauge(value, title), width="stretch")
                show_explanation(explanation[key])

        # 1. TIME AUDIT - Équation du temps de Bennabi
        with st.container(border=True, key="card_time"):
            st.markdown("### ⏳ تدقيق الزمن (معادلة بن نبي)")
            c1, c2, c3 = st.columns(3)
            c1.metric("الساعات المهدرة شهرياً", f"{int(lost_h)}h", delta="- وقت ضائع", delta_color="inverse")
            c2.metric("كتب ضائعة", f"{lost_books} كتاب", delta="فرصة معرفية", delta_color="off")
            c3.metric("ختمات قرآن ضائعة", f"{lost_khatm} ختمة", delta="فرصة روحية", delta_color="off")

        # 4. Rapport & Comparatif
        col_c, col_r = st.columns([1.2, 1])
        with col_c:
            my_res = get_resources(diag)
            st.markdown(f'<div class="challenge-box"><h3>🚀 خطة الإنقاذ ({diag})</h3>{"".join([f"<div class=task-item>💊 {r}</div>" for r in my_res])}</div>', unsafe_allow_html=True)

        with col_r:
            fig = go.Figure(go.Scatterpolar(r=[eff, def_s, coh, eff], theta=['الفعالية', 'المناعة', 'التماسك', 'الفعالية'], fill='toself', fillcolor='rgba(30, 86, 49, 0.2)', line=dict(color='#c9a44c', width=4)))
            fig.update_layout(polar=dict(bgcolor='rgba(0,0,0,0)', radialaxis=dict(visible=True, range=[0, 100])), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font=dict(family="Cairo"),
                              height=300, margin=dict(l=50, r=50, t=30, b=30))
            st.plotly_chart(fig, width="stretch")

            # Rapport PDF généré seulement au clic (fonction passée à `data`) : rien n'est calculé sinon
            report_history = user_history

            def make_report():
                return report.build_report(
                    clean_user_name, res.get("date", today), res_inputs, scores, acc,
                    weekly_challenges(report_history, res.get("date", today), res_inputs.daily_done),
                    daily_trend(report_history),
                    badges=badges.badge_status(list(report_history['Date']) if not report_history.empty else [],
                                               res.get("date", today)),
                    monthly=monthly.monthly_review(report_history, res.get("date", today)),
                )

            st.download_button(
                "📄 تحميل التقرير (PDF)", data=make_report, on_click="ignore", width="stretch",
                file_name=f"sunan-{res.get('date', today).isoformat()}.pdf", mime="application/pdf",
                help="نتائج هذا التحليل، تفسيرها، انتظامك وشاراتك، ومسارك خلال آخر 30 يوماً.",
            )

            if st.button("💾 حفظ في الأرشيف الحضاري", type="primary", width="stretch"):
                if not clean_user_name or clean_user_name == DEFAULT_USER_NAME:
                    st.error("يرجى اختيار اسم مستخدم حقيقي قبل الحفظ.")
                elif history_error:
                    # Sans l'historique, on ne peut vérifier ni la propriété du nom ni l'accumulation : on refuse
                    st.error("⚠️ تعذّر تحميل السجل للتحقق من الاسم، لم يتم الحفظ. حاول لاحقاً.")
                elif name_locked:
                    st.error("🔒 هذا الاسم محمي بحساب Google آخر: لم يتم الحفظ.")
                elif res.get("date") != today:
                    st.error("⏳ هذا التحليل من يوم سابق: أعد التحليل قبل الحفظ (سُنّة اليوم والتراكمية تغيّرتا).")
                else:
                    sheet, err = get_google_sheet()
                    if err:
                        st.error(f"تعذّر الاتصال بالأرشيف السحابي، لم يتم الحفظ. ({err})")
                    else:
                        try:
                            # Écrit puis ajoute la ligne au cache partagé, sans relire toute la feuille
                            _history_cache().write(lambda: storage.append_measure(
                                sheet, clean_user_name, res_inputs, scores, group=group_code, account=my_id))
                        except Exception as e:
                            st.error(f"فشل الحفظ في الأرشيف: {type(e).__name__}: {e}")
                        else:
                            saved_now = True
                            st.balloons(); st.success("تم التوثيق!")
                            for b in badges_to_win:
                                st.success(f"🏅 شارة جديدة: {b.label} ({b.threshold} {'يوماً متتالياً' if b.family == 'streak' else 'يوماً'})")
    else:
        show_welcome()

# --- 7. COMPARAISON AU GROUPE & HISTORIQUE ---
with tab_path:
    if history_error:
        st.error(f"⚠️ تعذّر تحميل السجل التاريخي من Google Sheets. ({history_error})")
    elif not df_all.empty:
        if not name_locked and not user_history.empty:
            show_monthly(monthly.monthly_review(user_history, today))
        st.subheader("📊 موقعك مقارنة بالجيل الرقمي")

        u_df = user_history.copy()   # vide si le nom est protégé par un autre compte
        my_avg, avg_cohort = compare_to_cohort(df_all, clean_user_name)
        if name_locked:
            my_avg = None

        col_rank1, col_rank2 = st.columns(2)
        with col_rank1:
            st.info(f"متوسط فعالية الجيل: {round(avg_cohort)}%")
            st.caption("متوسط آخر 5 قياسات لكل مشارك")

        with col_rank2:
            if my_avg is not None:
                diff = round(my_avg - avg_cohort)
                if diff > 0:
                    st.success(f"متوسطك الأخير ({round(my_avg)}%) يتفوق على متوسط الجيل بـ +{diff}% 🚀")
                elif diff == 0:
                    st.info(f"متوسطك الأخير ({round(my_avg)}%) مساوٍ لمتوسط الجيل")
                else:
                    st.warning(f"متوسطك الأخير ({round(my_avg)}%) أقل من متوسط الجيل ({diff}%)")
            elif not name_locked:
                st.warning("سجل بياناتك الأولى لتظهر في التصنيف")

        # Les mesures sans date valide sont ignorées : si aucune ne reste, pas de graphique.
        trend = daily_trend(u_df)
        if not trend.empty:
            fig_h = go.Figure()
            for (col, label), color in zip(INDICATORS, SERIES_COLORS):
                # Valeur de chaque jour : points discrets
                fig_h.add_trace(go.Scatter(
                    x=trend.index, y=trend[col], mode='markers', name=label, legendgroup=label,
                    showlegend=False, marker=dict(size=8, color=color, opacity=0.35),
                    hovertemplate=f"{label} (اليوم): %{{y:.1f}}<extra></extra>",
                ))
                # Tendance sur 7 jours : ligne pleine
                fig_h.add_trace(go.Scatter(
                    x=trend.index, y=trend[f"{col}_trend"], mode='lines+markers', name=label, legendgroup=label,
                    line=dict(color=color, width=2), marker=dict(size=8, color=color),
                    hovertemplate=f"{label} (متوسط 7 أيام): %{{y:.1f}}<extra></extra>",
                ))
            # Étiquettes directes en bout de ligne, écartées pour ne pas se chevaucher
            last = [(trend[f"{col}_trend"].iloc[-1], label) for col, label in INDICATORS]
            for y, label in spread_labels(last, min_gap=7):
                fig_h.add_annotation(
                    x=trend.index[-1], y=y, text=label, showarrow=False,
                    xanchor='left', xshift=10, font=dict(family="Cairo"),
                )

            fig_h.update_layout(
                title="📈 مسار تطورك التاريخي (النقاط: قيمة اليوم · الخطوط: متوسط 7 أيام)",
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                font=dict(family="Cairo"),
                yaxis=dict(range=[0, 100], title="النقاط", gridcolor='rgba(128,128,128,0.2)'),
                xaxis=dict(title="التاريخ", showgrid=False),
                hovermode="x unified",
                legend=dict(orientation='h', y=-0.2),
                margin=dict(r=80),
            )
            st.plotly_chart(fig_h, width="stretch")
            with st.expander("📋 جدول القيم"):
                table = trend[[c for c, _ in INDICATORS]].round(1)
                table.columns = [label for _, label in INDICATORS]
                table.index = table.index.strftime("%Y-%m-%d")
                st.dataframe(table, width="stretch")
            # Export de toutes les mesures de ce nom (les mêmes données que le graphique, sans l'empreinte du compte)
            st.download_button(
                "⬇️ تحميل سجلي (CSV)", data=lambda: storage.history_csv(u_df), on_click="ignore",
                file_name=f"sunan-history-{today.isoformat()}.csv", mime="text/csv",
                help="كل قياساتك المحفوظة بهذا الاسم مع إجاباتك، في ملف يفتحه Excel أو Google Sheets.",
            )
        elif name_locked:
            st.info("🔒 سجل هذا الاسم محمي بحساب Google.")
        else:
            st.info("👋 لا توجد بيانات تاريخية لهذا الاسم بعد. اضغط على 'حفظ' لبدء الرسم البياني.")
    else:
        st.warning("⚠️ قاعدة البيانات فارغة حالياً.")

# --- 8. GROUPE ---
with tab_group:
    if history_error:
        st.caption("⚠️ المجموعة غير متاحة: تعذّر تحميل السجل.")
    else:
        st.subheader("👥 مجموعتك")
        summary = group_summary(df_all, group_code, today)
        if not group_code:
            st.caption("اكتب رمز مجموعة في الشريط الجانبي (الرمز نفسه لكل الأعضاء) لتتابعوا انتظامكم وتحديات السُّنّة معاً.")
        elif summary is None:
            st.info(f"المجموعة « {group_code} » جديدة: ستُنشأ عند حفظ قياسك، ثم شارك رمزها مع زملائك.")
        else:
            if my_group != group_code:
                st.info(f"ستنضمّ إلى « {group_code} » عند حفظ قياسك القادم.")
            n = len(summary.members)
            g1, g2, g3, g4 = st.columns(4)
            g1.metric("الأعضاء", n)
            g2.metric("حاضرون اليوم", f"\u2066{summary.active_today}/{n}\u2069")
            g3.metric("🧱 تراكمية المجموعة", f"\u2066{summary.accumulation:g} / 10\u2069")
            g4.metric("🏅 تحديات الأسبوع", summary.challenges_7)

            ch = summary.challenge
            st.markdown(f"**🎯 هدف المجموعة هذا الأسبوع:** أن يحفظ كل عضو قياسه {ch.goal_per_member} أيام من آخر 7 أيام")
            st.progress(min(ch.progress, 1.0),
                        text=f"\u2066{ch.done}/{ch.target}\u2069 يوماً · بلغه \u2066{ch.members_done}/{ch.members}\u2069 من الأعضاء")
            if ch.complete:
                st.success("🎉 بلغت المجموعة هدف الأسبوع: بارك الله في ثباتكم!")
            else:
                st.caption(f"يُحتسب لكل عضو {ch.goal_per_member} أيام على الأكثر: يتحقق الهدف حين يثبت الجميع، لا بجهد عضو واحد.")

            if summary.averages:
                st.markdown("**متوسط المجموعة** (آخر 5 قياسات لكل عضو، مقارنة بالجيل الرقمي)")
                cols = st.columns(len(INDICATORS))
                for col_box, (col, label) in zip(cols, INDICATORS):
                    _, cohort = compare_to_cohort(df_all, None, column=col)
                    avg = summary.averages[col]
                    diff = round(avg - cohort)
                    # Écart à la moyenne du jeu, en nombre : Streamlit choisit la flèche d'après son signe ; rien si nul
                    col_box.metric(label, f"{round(avg)}%", delta=diff or None)
            else:
                st.caption(f"تظهر متوسطات الدرجات عند انضمام {MIN_MEMBERS_FOR_AVERAGES} أعضاء على الأقل، "
                           "حتى لا تُكشف درجة أحد.")

            st.dataframe(summary.members, hide_index=True, width="stretch")
            st.caption("يُعرض انتظام كل عضو فقط، لا درجاته: المجموعة للتشجيع لا للمنافسة.")

            # Responsable : premier compte Google connecté ayant enregistré avec ce code (voir auth.group_leader)
            if auth_on and my_group == group_code:
                leader = auth.group_leader(df_all, group_code)
                if account and leader == account.id:
                    with st.expander("👑 لوحة مشرف المجموعة", expanded=False):
                        show_leader_dashboard(group_code)
                elif leader:
                    st.caption(f"👑 مشرف المجموعة: {auth.account_name(df_all, leader)} "
                               "(يرى مشاركة الأعضاء يوماً بيوم، لا درجاتهم).")
                else:
                    st.caption("👑 أول عضو يحفظ قياسه بهذا الرمز وهو متصل بحساب Google يصبح مشرف المجموعة.")

# --- 9. RAPPEL DU JOUR (au-dessus des onglets) ---
if can_save:
    with reminder_slot.container():
        show_reminder(reminder.day_status(saved_dates + ([today] if saved_now else []), today),
                      () if saved_now else badges_to_win)
