"""Calcul des indicateurs (fonctions pures, sans Streamlit) pour pouvoir les tester."""
from dataclasses import dataclass, asdict, replace
from datetime import date, timedelta

# Incrémenter à chaque changement de formule : la version est enregistrée avec chaque mesure,
# ce qui permet de recalculer ou comparer l'historique plus tard.
# v1 : accumulation déclarée avec un curseur.
# v2 : accumulation mesurée à partir de la régularité des enregistrements.
# v3 : pas de diagnostic « gaspillage du temps » pendant les premiers jours d'un utilisateur.
# v4 : la sunna du jour accomplie ajoute des points à l'indicateur qu'elle travaille.
FORMULA_VERSION = 4

# Nombre de jours enregistrés à partir duquel le diagnostic « gaspillage du temps » s'applique.
# Avant, une accumulation basse reflète seulement un début, pas un manque de continuité.
NEW_USER_DAYS = 3

FOCUS_OPTIONS = ["عالم الأشياء", "عالم الأشخاص", "عالم الأفكار"]
FOCUS_FACTORS = {"عالم الأشياء": 0.5, "عالم الأشخاص": 0.9, "عالم الأفكار": 1.4}

DEFAULT_USER_NAME = "مبادر"

DIAG_THINGS = "🛑 التشيؤ (Chosification)"
DIAG_WASTE = "🌪️ الهدر الزمني"
DIAG_STAGNATION = "🛑 ركود حضاري"
DIAG_EXPOSED = "⚠️ جهد مكشوف"
DIAG_EFFECTIVE = "🌟 فعالية سننية"


@dataclass(frozen=True)
class Inputs:
    """Toutes les réponses de l'utilisateur pour une mesure."""
    idea_focus: str = "عالم الأشخاص"
    accumulation: float = 5    # 0-10, mesurée par measure_accumulation()
    d_hours: float = 4.0       # heures de navigation par jour, 0-16
    p_ratio: float = 0.2       # part productive de ces heures, 0-1
    projects: int = 0          # 0-50
    quality: int = 3           # 1-5
    orig: int = 1              # publications originales, 0-50
    replies: int = 5           # réponses / polémiques, 0-100
    emotion: int = 5           # équilibre, 0-10
    align: int = 5             # clarté du but, 0-10
    team: bool = False
    days_recorded: int = 99    # jours distincts enregistrés (aujourd'hui inclus) ; 99 = utilisateur installé
    daily_sunna: str = ""      # identifiant de la sunna du jour (voir DAILY_SUNAN)
    daily_done: bool = False   # la sunna du jour a été accomplie

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class Scores:
    eff: float
    def_s: float
    coh: float
    diag: str


def _clamp(value, low, high):
    return max(min(value, high), low)


@dataclass(frozen=True)
class DailySunna:
    id: str
    text: str
    indicator: str    # "eff", "def_s" ou "coh" : l'indicateur renforcé quand elle est accomplie


# Une sunna par jour, la même pour tous, dans cet ordre (voir daily_sunna_for).
DAILY_SUNAN = [
    DailySunna("no_debate", "📵 اعتزل الجدال الرقمي اليوم، ولا تردّ على أي استفزاز.", "def_s"),
    DailySunna("build_on_yesterday", "🧱 أكمل عملاً بدأته بالأمس.", "eff"),
    DailySunna("help_someone", "🤝 ساعد شخصاً في مشروعه أو في تعلّمه.", "coh"),
    DailySunna("idea_to_post", "✍️ حوّل فكرة نافعة إلى منشور أصيل.", "def_s"),
    DailySunna("deep_work", "⏱️ ساعة عمل عميق دون هاتف.", "eff"),
    DailySunna("share_goal", "🎯 اكتب هدف أسبوعك وشاركه مع من يعينك عليه.", "coh"),
    DailySunna("read_pages", "📖 اقرأ 20 صفحة من كتاب نافع.", "eff"),
]
DAILY_SUNAN_BY_ID = {d.id: d for d in DAILY_SUNAN}
DAILY_SUNNA_BONUS = 5
INDICATOR_NAMES = {"eff": "الفعالية", "def_s": "المناعة", "coh": "التماسك"}


def daily_sunna_for(day=None):
    """Sunna du jour : la même pour tout le monde toute la journée, elle change chaque jour."""
    day = day or date.today()
    return DAILY_SUNAN[day.toordinal() % len(DAILY_SUNAN)]


def _daily_bonus(i: Inputs):
    """(indicateur, points) ajoutés par la sunna du jour accomplie, ou (None, 0)."""
    sunna = DAILY_SUNAN_BY_ID.get(i.daily_sunna)
    if sunna is None or not i.daily_done:
        return None, 0
    return sunna.indicator, DAILY_SUNNA_BONUS


def compute_scores(i: Inputs) -> Scores:
    """Calcule fonctionnement (eff), immunité (def_s), cohésion (coh) et le diagnostic."""
    bennabi_factor = FOCUS_FACTORS[i.idea_focus]
    berghouth_factor = 0.8 + (i.accumulation / 25)

    raw_points = (i.p_ratio * 80) + (i.projects * 20)
    eff = _clamp(round(((raw_points * (i.quality / 5)) - (i.d_hours * 3) + 15) * berghouth_factor, 2), 5, 100)

    total_int = i.orig + i.replies + 0.1
    def_s = _clamp(round((((i.orig / total_int) * 60) + ((i.emotion / 10) * 40)) * bennabi_factor, 2), 5, 100)

    bonus = 10 if i.idea_focus == "عالم الأفكار" and i.accumulation > 7 else 0
    coh = min(round(((i.align * 10) * (1.2 if i.team else 1.0)) + bonus, 2), 100)

    # Sunna du jour accomplie : bonus sur l'indicateur qu'elle travaille (plafonné à 100)
    target, points = _daily_bonus(i)
    if target == "eff": eff = min(round(eff + points, 2), 100)
    elif target == "def_s": def_s = min(round(def_s + points, 2), 100)
    elif target == "coh": coh = min(round(coh + points, 2), 100)

    if i.idea_focus == "عالم الأشياء":
        diag = DIAG_THINGS
    elif i.accumulation < 3 and i.days_recorded >= NEW_USER_DAYS:
        diag = DIAG_WASTE
    elif eff < 45:
        diag = DIAG_STAGNATION
    elif def_s < 45:
        diag = DIAG_EXPOSED
    else:
        diag = DIAG_EFFECTIVE
    return Scores(eff, def_s, coh, diag)


@dataclass(frozen=True)
class Accumulation:
    score: float      # 0-10
    streak: int       # jours consécutifs avec une mesure, jusqu'à aujourd'hui inclus
    days_7: int       # jours avec une mesure sur les 7 derniers jours (aujourd'hui inclus)
    total_days: int   # jours distincts avec une mesure depuis le début (aujourd'hui inclus)


def measure_accumulation(saved_dates, today=None):
    """Mesure l'accumulation (sunna de Berghout) à partir des jours enregistrés.

    La mesure en cours compte pour aujourd'hui. Le score sur 10 combine à parts égales :
    - la régularité : nombre de jours actifs sur les 7 derniers ;
    - la continuité : série de jours consécutifs, plafonnée à 7.
    Un premier jour vaut donc 1,4/10 et une semaine complète 10/10.
    """
    today = today or date.today()
    days = {d.date() if hasattr(d, "date") else d for d in saved_dates if d is not None and d == d}
    days = {d for d in days if d <= today}
    days.add(today)

    streak = 0
    day = today
    while day in days:
        streak += 1
        day -= timedelta(days=1)

    days_7 = sum(1 for d in days if today - d < timedelta(days=7))
    score = round(10 * (0.5 * days_7 / 7 + 0.5 * min(streak, 7) / 7), 1)
    return Accumulation(score, streak, days_7, len(days))


def explain_scores(i: Inputs):
    """Détaille ce qui compose chaque indicateur.

    Retourne {"eff": [(libellé, points), ...], "def_s": [...], "coh": [...]} ;
    pour chaque indicateur, la somme des points est égale au score affiché.
    """
    s = compute_scores(i)

    q = i.quality / 5
    eff_parts = [
        ("أساس ثابت", 15.0),
        ("نسبة الإنتاج × الجودة", i.p_ratio * 80 * q),
        ("المشاريع المنجزة × الجودة", i.projects * 20 * q),
        ("ساعات التصفح", -i.d_hours * 3),
    ]
    eff_base = sum(v for _, v in eff_parts)
    eff_factor = 0.8 + (i.accumulation / 25)
    eff_parts.append((f"التراكمية (×{eff_factor:.2f})", eff_base * eff_factor - eff_base))

    total_int = i.orig + i.replies + 0.1
    def_parts = [
        ("البصمة الأصلية مقابل الردود", (i.orig / total_int) * 60),
        ("الاتزان", (i.emotion / 10) * 40),
    ]
    def_base = sum(v for _, v in def_parts)
    focus_factor = FOCUS_FACTORS[i.idea_focus]
    def_parts.append((f"محور التركيز (×{focus_factor})", def_base * focus_factor - def_base))

    coh_parts = [("وضوح الغاية", i.align * 10.0)]
    if i.team:
        coh_parts.append(("العمل الجماعي (+20%)", i.align * 10 * 0.2))
    if i.idea_focus == "عالم الأفكار" and i.accumulation > 7:
        coh_parts.append(("عالم الأفكار مع تراكمية عالية", 10.0))

    result = {}
    target, points = _daily_bonus(i)
    for key, parts, final in (("eff", eff_parts, s.eff), ("def_s", def_parts, s.def_s), ("coh", coh_parts, s.coh)):
        # Bonus réellement ajouté (il peut être réduit par le plafond de 100)
        added = 0.0
        if key == target:
            before = compute_scores(replace(i, daily_done=False))
            added = final - getattr(before, key)
            final = getattr(before, key)
        gap = final - sum(v for _, v in parts)
        if abs(gap) >= 0.005:
            parts = parts + [("حدّ المقياس (بين 5 و100)", gap)]
        if key == target:
            parts = parts + [("سُنّة اليوم ✅", added)]
        result[key] = parts
    return result


def calculate_time_audit(daily_hours, productive_ratio=0.0):
    """Coût d'opportunité du temps perdu (équation du temps de Bennabi).
    Seule la part non productive des heures de navigation compte comme perdue."""
    monthly_hours = daily_hours * (1 - productive_ratio) * 30
    books_lost = int(monthly_hours / 7)     # ~7 h pour un livre moyen
    quran_khatm = int(monthly_hours / 15)   # ~15 h pour une khatma rapide
    return monthly_hours, books_lost, quran_khatm


def get_civilization_stage(eff, def_s, coh):
    """Stade civilisationnel (cycle d'Ibn Khaldoun) : (nom, pourcentage, couleur)."""
    avg = (eff + def_s + coh) / 3
    if avg < 30: return "🌑 مرحلة السبات (Mawat)", 15, "#7f8c8d"
    if avg < 50: return "🌱 مرحلة الميلاد (Milad)", 40, "#27ae60"
    if avg < 75: return "🚀 مرحلة الصعود (Ourooj)", 70, "#f39c12"
    if avg < 90: return "🏰 مرحلة الاستواء (Istiwâ)", 90, "#2980b9"
    return "⚖️ مرحلة الرشد (Rochd)", 100, "#8e44ad"


RESOURCES = {
    DIAG_THINGS: ["📖 كتاب: مشكلة الثقافة (مالك بن نبي)", "💡 نصيحة: ارفع نقاشاتك من الأشياء إلى الأفكار"],
    DIAG_WASTE: ["📖 كتاب: قيمة الزمن عند العلماء", "💡 نصيحة: طبق قانون التراكم (ابنِ على عمل الأمس)"],
    DIAG_STAGNATION: ["📖 كتاب: العادات الذرية", "📱 أداة: تطبيق Forest"],
    DIAG_EXPOSED: ["📖 كتاب: العمل العميق", "📺 فيديو: Dopamine Detox"],
    DIAG_EFFECTIVE: ["📖 كتاب: شروط النهضة", "💡 نصيحة: ابدأ في توريث تجربتك"],
}


def get_resources(diag):
    return RESOURCES.get(diag, ["📖 كتاب: رقائق القرآن", "💡 نصيحة: استمر في القياس"])


def normalize_user_name(name):
    """Supprime les espaces superflus du nom."""
    return " ".join(str(name).split())


def validate_inputs(user_name, i: Inputs):
    """Retourne (erreurs bloquantes, avertissements)."""
    errors, warnings = [], []
    if not user_name:
        errors.append("⚠️ الرجاء إدخال اسم مستخدم صالح قبل التحليل.")
    if i.d_hours == 0 and i.p_ratio == 0 and i.projects == 0 and i.orig == 0 and i.replies == 0:
        errors.append("⚠️ أدخل بيانات نشاطك الرقمي أولاً (كل القيم الحالية تساوي صفراً).")
    if i.d_hours >= 10 and i.p_ratio >= 0.7:
        warnings.append("ℹ️ ساعات التصفح مرتفعة جداً مقارنة بنسبة الإنتاج المعلنة. تأكد من دقة المعطيات.")
    if i.projects == 0 and i.quality >= 4:
        warnings.append("ℹ️ جودة عالية دون مشاريع منجزة: ربما يلزم تعديل أحد المؤشرين.")
    return errors, warnings


def compare_to_cohort(df, user_name, recent_n=5, column="Score_Eff"):
    """Compare la moyenne récente de l'utilisateur à celle du groupe.

    - utilisateur : moyenne de ses `recent_n` dernières mesures ;
    - groupe : moyenne des moyennes récentes de chaque personne, pour qu'un
      utilisateur très actif ne pèse pas plus lourd que les autres.
    Retourne (moyenne_utilisateur ou None, moyenne_groupe ou None).
    """
    if df is None or df.empty:
        return None, None
    # Tri stable : à date égale, on garde l'ordre d'enregistrement dans la feuille.
    ordered = df.sort_values("Date", na_position="first", kind="stable")
    per_user = ordered.groupby("Name")[column].apply(lambda s: s.tail(recent_n).mean())
    cohort = float(per_user.mean())
    user = float(per_user[user_name]) if user_name in per_user.index else None
    return user, cohort


INDICATORS = [("Score_Eff", "الفعالية"), ("Score_Def", "المناعة"), ("Score_Coh", "التماسك")]


def daily_trend(user_df, window_days=7):
    """Moyenne par jour des 3 indicateurs, et leur tendance (moyenne glissante sur `window_days` jours).

    Retourne un DataFrame indexé par jour, avec pour chaque indicateur la colonne du jour
    (ex. "Score_Eff") et sa tendance (ex. "Score_Eff_trend").
    """
    import pandas as pd

    cols = [c for c, _ in INDICATORS]
    df = user_df.dropna(subset=["Date"])
    if df.empty:
        return pd.DataFrame(columns=cols + [f"{c}_trend" for c in cols])
    daily = df.groupby(df["Date"].dt.normalize())[cols].mean().sort_index()
    trend = daily.rolling(f"{window_days}D").mean().add_suffix("_trend")
    return daily.join(trend)


def weekly_challenges(user_df, today=None, done_today=False):
    """Nombre de jours, sur les 7 derniers (aujourd'hui inclus), où la sunna du jour a été accomplie."""
    today = today or date.today()
    days = set()
    if user_df is not None and not user_df.empty and "daily_done" in user_df:
        done = user_df[user_df["daily_done"].astype(str) == "True"]
        days = {d.date() for d in done["Date"].dropna()}
    if done_today:
        days.add(today)
    return sum(1 for d in days if timedelta(0) <= today - d < timedelta(days=7))
