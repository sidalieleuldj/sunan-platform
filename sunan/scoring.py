"""Calcul des indicateurs (fonctions pures, sans Streamlit) pour pouvoir les tester."""
from dataclasses import dataclass, asdict

# Incrémenter à chaque changement de formule : la version est enregistrée avec chaque mesure,
# ce qui permet de recalculer ou comparer l'historique plus tard.
FORMULA_VERSION = 1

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
    accumulation: int = 5      # 0-10
    d_hours: float = 4.0       # heures de navigation par jour, 0-16
    p_ratio: float = 0.2       # part productive de ces heures, 0-1
    projects: int = 0          # 0-50
    quality: int = 3           # 1-5
    orig: int = 1              # publications originales, 0-50
    replies: int = 5           # réponses / polémiques, 0-100
    emotion: int = 5           # équilibre, 0-10
    align: int = 5             # clarté du but, 0-10
    team: bool = False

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

    if i.idea_focus == "عالم الأشياء":
        diag = DIAG_THINGS
    elif i.accumulation < 3:
        diag = DIAG_WASTE
    elif eff < 45:
        diag = DIAG_STAGNATION
    elif def_s < 45:
        diag = DIAG_EXPOSED
    else:
        diag = DIAG_EFFECTIVE
    return Scores(eff, def_s, coh, diag)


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
