import random
import time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from sunan import storage
from sunan.scoring import (
    DEFAULT_USER_NAME, FOCUS_OPTIONS, Inputs, calculate_time_audit, compare_to_cohort,
    compute_scores, get_civilization_stage, get_resources, normalize_user_name, validate_inputs,
)

# --- 1. CONFIGURATION INITIALE ---
st.set_page_config(page_title="منصة السُّنَن الرقمية - Ultimate", page_icon="🕌", layout="wide")

if 'dark_mode' not in st.session_state:
    st.session_state.dark_mode = False

# --- 2. THEME & CSS ---
bg_color = "#121212" if st.session_state.dark_mode else "#f8f9fa"
text_color = "#ffffff" if st.session_state.dark_mode else "#000000"
card_bg = "#1e1e1e" if st.session_state.dark_mode else "#ffffff"
slider_track = "linear-gradient(90deg, #ffd700 0%, #4caf50 100%)" if st.session_state.dark_mode else "linear-gradient(90deg, #c9a44c 0%, #1e5631 100%)"

st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;700;900&display=swap');
    
    html, body, [class*="css"] {{ font-family: 'Cairo', sans-serif; text-align: right; background-color: {bg_color}; color: {text_color}; }}
    .stApp {{ direction: ltr; background-color: {bg_color}; }}
    .stMarkdown, p, h1, h2, h3, h4, label, .stAlert {{ text-align: right !important; direction: rtl !important; color: {text_color} !important; }}
    
    /* Elements UI */
    div[data-baseweb="slider"] > div:first-child > div:first-child {{ background: {slider_track} !important; border-radius: 10px; }}
    div[role="slider"] {{ background-color: #1e5631 !important; border: 2px solid #c9a44c !important; }}
    .ai-analysis-card {{ background: {card_bg}; border-right: 8px solid #c9a44c; border-radius: 15px; padding: 20px; box-shadow: 0 4px 20px rgba(0,0,0,0.05); margin-top: 10px; }}
    .challenge-box {{ background-color: {"#262626" if st.session_state.dark_mode else "#fcf3cf"}; border-radius: 15px; padding: 20px; border: 1px solid #c9a44c; margin-top: 20px; margin-bottom: 20px; }}
    .metric-card {{ background-color: {card_bg}; border: 1px solid #333; padding: 15px; border-radius: 10px; text-align: center; box-shadow: 0 2px 5px rgba(0,0,0,0.05); }}
    
    /* Cycle de vie */
    .cycle-bar {{ width: 100%; height: 20px; background-color: #ddd; border-radius: 10px; margin-top: 10px; overflow: hidden; }}
    .cycle-fill {{ height: 100%; text-align: center; color: white; font-size: 12px; line-height: 20px; transition: width 1s ease-in-out; }}
</style>
""", unsafe_allow_html=True)

# --- 3. ACCÈS AUX DONNÉES (Google Sheets, avec cache) ---
@st.cache_resource(show_spinner=False)
def _open_sheet():
    """Ouvre la feuille une seule fois par processus serveur (lève une exception en cas d'échec)."""
    return storage.open_sheet(st.secrets["service_account"])

def get_google_sheet():
    """Retourne (sheet, message_erreur). sheet vaut None si la connexion échoue."""
    try:
        return _open_sheet(), None
    except Exception as e:
        _open_sheet.clear()  # ne pas garder un échec en cache
        return None, f"{type(e).__name__}: {e}"

@st.cache_data(ttl=300, show_spinner=False)
def _fetch_history_rows():
    sheet, err = get_google_sheet()
    if err:
        raise RuntimeError(err)
    return sheet.get_all_values()

def load_history_data():
    """Retourne (DataFrame, message_erreur)."""
    try:
        return storage.parse_history(_fetch_history_rows()), None
    except Exception as e:
        return pd.DataFrame(columns=storage.ALL_COLUMNS), str(e)

# --- 4. GRAPHIQUES ---
def create_gauge(value, title):
    fig = go.Figure(go.Indicator(
        mode = "gauge+number", value = value,
        domain = {'x': [0, 1], 'y': [0, 1]},
        title = {'text': title, 'font': {'size': 20, 'color': "#c9a44c", 'family': "Cairo"}},
        number = {'font': {'color': text_color}},
        gauge = {
            'axis': {'range': [None, 100], 'tickwidth': 1, 'tickcolor': text_color},
            'bar': {'color': "#1e5631"},
            'bgcolor': "rgba(0,0,0,0)", 'borderwidth': 2, 'bordercolor': "#c9a44c",
            'steps': [{'range': [0, 45], 'color': 'rgba(255, 69, 0, 0.2)'}, {'range': [45, 75], 'color': 'rgba(255, 215, 0, 0.2)'}, {'range': [75, 100], 'color': 'rgba(30, 86, 49, 0.2)'}],
        }))
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', font={'color': text_color, 'family': "Cairo"}, height=220, margin=dict(l=20, r=20, t=40, b=20))
    return fig

# --- 5. SIDEBAR ---
daily_tasks = ["📅 سُنّة اليوم: اعتزل الجدال الرقمي.", "✍️ سُنّة اليوم: حوّل فكرة لمنشور.", "🧱 سُنّة اليوم: أكمل عملاً بدأت فيه بالأمس."]

if 'res' not in st.session_state: st.session_state['res'] = None

with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/2331/2331718.png", width=70)
    user_name = st.text_input("اسم المستخدم", DEFAULT_USER_NAME)
    clean_user_name = normalize_user_name(user_name)

    if st.button("🌓 تغيير المظهر"):
        st.session_state.dark_mode = not st.session_state.dark_mode
        st.rerun()

    st.markdown("---")
    st.info(random.choice(daily_tasks))
    st.markdown("---")

    st.markdown("### 🧠 المعايير السننية")
    idea_focus = st.select_slider("💡 محور التركيز (بن نبي)", options=FOCUS_OPTIONS, value="عالم الأشخاص")
    accumulation = st.slider("🧱 التراكمية (برغوث)", 0, 10, 5, help="هل يبني يومك على أمسك؟")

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

    calc_btn = st.button("🚀 تحليل الوعي الحضاري")

inputs = Inputs(
    idea_focus=idea_focus, accumulation=int(accumulation), d_hours=float(d_hours), p_ratio=float(p_ratio),
    projects=int(projects), quality=int(quality), orig=int(orig), replies=int(replies),
    emotion=int(emotion), align=int(align), team=bool(team),
)

# --- 6. DASHBOARD PRINCIPAL ---
st.title("🕌 منصة السُّنَن الرقمية | Ultimate Ed.")

df_all, history_error = load_history_data()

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
        st.session_state['res'] = {"inputs": inputs, "scores": compute_scores(inputs)}

res = st.session_state['res']
if isinstance(res, dict):
    res_inputs, scores = res["inputs"], res["scores"]
    eff, def_s, coh, diag = scores.eff, scores.def_s, scores.coh, scores.diag

    # 1. TIME AUDIT - Équation du temps de Bennabi
    lost_h, lost_books, lost_khatm = calculate_time_audit(res_inputs.d_hours, res_inputs.p_ratio)

    st.markdown("### ⏳ تدقيق الزمن (معادلة بن نبي)")
    c1, c2, c3 = st.columns(3)
    c1.metric("الساعات المهدرة شهرياً", f"{int(lost_h)}h", delta="- وقت ضائع", delta_color="inverse")
    c2.metric("كتب ضائعة", f"{lost_books} كتاب", delta="فرصة معرفية", delta_color="off")
    c3.metric("ختمات قرآن ضائعة", f"{lost_khatm} ختمة", delta="فرصة روحية", delta_color="off")

    st.markdown("---")

    # 2. CIVILIZATION CYCLE - Cycle d'Ibn Khaldoun
    stage_name, stage_val, stage_color = get_civilization_stage(eff, def_s, coh)
    st.markdown(f"### 🔄 موقعك في الدورة الحضارية: {stage_name}")
    st.markdown(f"""
        <div class="cycle-bar">
            <div class="cycle-fill" style="width: {stage_val}%; background-color: {stage_color};">{stage_val}%</div>
        </div>
        <p style="font-size:0.9em; opacity:0.7;">الميلاد -> الصعود -> الاستواء -> الرشد</p>
    """, unsafe_allow_html=True)

    # 3. KPIs
    st.markdown("---")
    k1, k2, k3 = st.columns(3)
    with k1: st.plotly_chart(create_gauge(eff, "الفعالية"), width="stretch")
    with k2: st.plotly_chart(create_gauge(def_s, "المناعة"), width="stretch")
    with k3: st.plotly_chart(create_gauge(coh, "التماسك"), width="stretch")

    # 4. Rapport & Comparatif
    col_c, col_r = st.columns([1.2, 1])
    with col_c:
        my_res = get_resources(diag)
        st.markdown(f'<div class="challenge-box"><h3 style="color:#d35400;">🚀 خطة الإنقاذ ({diag})</h3>{"".join([f"<div class=task-item>💊 {r}</div>" for r in my_res])}</div>', unsafe_allow_html=True)

    with col_r:
        fig = go.Figure(go.Scatterpolar(r=[eff, def_s, coh, eff], theta=['الفعالية', 'المناعة', 'التماسك', 'الفعالية'], fill='toself', fillcolor='rgba(30, 86, 49, 0.2)', line=dict(color='#c9a44c', width=4)))
        fig.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 100])), paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font=dict(color=text_color))
        st.plotly_chart(fig, width="stretch")

        if st.button("💾 حفظ في الأرشيف الحضاري"):
            if not clean_user_name or clean_user_name == DEFAULT_USER_NAME:
                st.error("يرجى اختيار اسم مستخدم حقيقي قبل الحفظ.")
            else:
                sheet, err = get_google_sheet()
                if err:
                    st.error(f"تعذّر الاتصال بالأرشيف السحابي، لم يتم الحفظ. ({err})")
                else:
                    try:
                        storage.append_measure(sheet, clean_user_name, res_inputs, scores)
                    except Exception as e:
                        st.error(f"فشل الحفظ في الأرشيف: {type(e).__name__}: {e}")
                    else:
                        _fetch_history_rows.clear()  # rafraîchir l'historique
                        st.balloons(); st.success("تم التوثيق!")

# --- 7. COMPARAISON AU GROUPE & HISTORIQUE ---
st.markdown("---")
if history_error:
    st.error(f"⚠️ تعذّر تحميل السجل التاريخي من Google Sheets. ({history_error})")
elif not df_all.empty:
    st.subheader("📊 موقعك مقارنة بالجيل الرقمي")

    u_df = df_all[df_all['Name'] == clean_user_name].copy()
    my_avg, avg_cohort = compare_to_cohort(df_all, clean_user_name)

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
        else:
            st.warning("سجل بياناتك الأولى لتظهر في التصنيف")

    if not u_df.empty:
        u_df = u_df.sort_values('Date', kind='stable')
        fig_h = go.Figure()
        # 'lines+markers' pour voir un point même s'il n'y a qu'une mesure
        fig_h.add_trace(go.Scatter(
            x=u_df['Date'],
            y=u_df['Score_Eff'],
            mode='lines+markers',
            name='الفعالية',
            line=dict(color='#c9a44c', width=3),
            marker=dict(size=8, color='#1e5631'),
            fill='tozeroy',
            fillcolor='rgba(201, 164, 76, 0.1)'
        ))
        fig_h.update_layout(
            title="📈 مسار تطورك التاريخي",
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color=text_color, family="Cairo"),
            yaxis=dict(range=[0, 100], title="نقطة الفعالية"),
            xaxis=dict(title="التاريخ"),
            hovermode="x unified"
        )
        st.plotly_chart(fig_h, width="stretch")
    else:
        st.info("👋 لا توجد بيانات تاريخية لهذا الاسم بعد. اضغط على 'حفظ' لبدء الرسم البياني.")
else:
    st.warning("⚠️ قاعدة البيانات فارغة حالياً.")
