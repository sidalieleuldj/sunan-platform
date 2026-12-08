"""Langue de l'interface : arabe (par défaut) ou anglais.

- `T(ar, en)` : texte de l'interface écrit en deux versions, côte à côte, là où il est affiché ;
- `tr(text)` : textes du domaine définis en arabe ailleurs (sunnas, diagnostics, badges, mois...),
  traduits par le dictionnaire EN ci-dessous.

Les données enregistrées (feuille, rapport PDF, CSV) restent en arabe : seule l'affichage change.
La langue est propre à chaque session : Streamlit exécute chaque session dans son propre fil.
"""
import re
import threading

LANGUAGES = {"ar": "العربية", "en": "English"}
# Verset de l'en-tête (Fâtir 35:43), cité en arabe dans les deux langues ; l'anglais ajoute une traduction.
HERO_VERSE = "﴿ فَلَن تَجِدَ لِسُنَّتِ اللَّهِ تَبْدِيلًا ۖ وَلَن تَجِدَ لِسُنَّتِ اللَّهِ تَحْوِيلًا ﴾"
DEFAULT = "ar"

_state = threading.local()


def set_lang(lang):
    _state.lang = lang if lang in LANGUAGES else DEFAULT


def lang():
    return getattr(_state, "lang", DEFAULT)


def is_en():
    return lang() == "en"


def T(ar, en):
    """Version de l'interface dans la langue courante."""
    return en if is_en() else ar


def direction():
    return "ltr" if is_en() else "rtl"


EN = {
    # Indicateurs et axes de Bennabi
    "الفعالية": "Effectiveness", "المناعة": "Immunity", "التماسك": "Cohesion",
    "عالم الأشياء": "World of things", "عالم الأشخاص": "World of persons", "عالم الأفكار": "World of ideas",
    # Diagnostics
    "🛑 التشيؤ (Chosification)": "🛑 Reification (Chosification)",
    "🌪️ الهدر الزمني": "🌪️ Wasted time",
    "🛑 ركود حضاري": "🛑 Civilizational stagnation",
    "⚠️ جهد مكشوف": "⚠️ Exposed effort",
    "🌟 فعالية سننية": "🌟 Sunan-aligned effectiveness",
    # Cycle d'Ibn Khaldoun
    "🌑 مرحلة السبات (Mawat)": "🌑 Dormancy (Mawat)",
    "🌱 مرحلة الميلاد (Milad)": "🌱 Birth (Milad)",
    "🚀 مرحلة الصعود (Ourooj)": "🚀 Ascent (Ourooj)",
    "🏰 مرحلة الاستواء (Istiwâ)": "🏰 Plateau (Istiwâ)",
    "⚖️ مرحلة الرشد (Rochd)": "⚖️ Maturity (Rochd)",
    "السبات": "Dormancy", "الميلاد": "Birth", "الصعود": "Ascent", "الاستواء": "Plateau", "الرشد": "Maturity",
    # Sunnas du jour
    "📵 اعتزل الجدال الرقمي اليوم، ولا تردّ على أي استفزاز.":
        "📵 Stay out of online arguments today, and don't answer any provocation.",
    "🧱 أكمل عملاً بدأته بالأمس.": "🧱 Finish something you started yesterday.",
    "🤝 ساعد شخصاً في مشروعه أو في تعلّمه.": "🤝 Help someone with their project or their learning.",
    "✍️ حوّل فكرة نافعة إلى منشور أصيل.": "✍️ Turn a useful idea into an original post.",
    "⏱️ ساعة عمل عميق دون هاتف.": "⏱️ One hour of deep work without your phone.",
    "🎯 اكتب هدف أسبوعك وشاركه مع من يعينك عليه.": "🎯 Write down this week's goal and share it with someone who will help you.",
    "📖 اقرأ 20 صفحة من كتاب نافع.": "📖 Read 20 pages of a useful book.",
    # Ressources (plan d'action)
    "📖 كتاب: مشكلة الثقافة (مالك بن نبي)": "📖 Book: The Problem of Culture (Malek Bennabi)",
    "💡 نصيحة: ارفع نقاشاتك من الأشياء إلى الأفكار": "💡 Tip: lift your discussions from things to ideas",
    "📖 كتاب: قيمة الزمن عند العلماء": "📖 Book: The Value of Time to the Scholars",
    "💡 نصيحة: طبق قانون التراكم (ابنِ على عمل الأمس)": "💡 Tip: apply the law of accumulation (build on yesterday's work)",
    "📖 كتاب: العادات الذرية": "📖 Book: Atomic Habits",
    "📱 أداة: تطبيق Forest": "📱 Tool: the Forest app",
    "📖 كتاب: العمل العميق": "📖 Book: Deep Work",
    "📺 فيديو: Dopamine Detox": "📺 Video: Dopamine Detox",
    "📖 كتاب: شروط النهضة": "📖 Book: The Conditions of the Renaissance (Malek Bennabi)",
    "💡 نصيحة: ابدأ في توريث تجربتك": "💡 Tip: start passing on your experience",
    "📖 كتاب: رقائق القرآن": "📖 Book: Raqa'iq al-Qur'an",
    "💡 نصيحة: استمر في القياس": "💡 Tip: keep measuring",
    # Détail des scores
    "أساس ثابت": "Fixed base",
    "نسبة الإنتاج × الجودة": "Production ratio × quality",
    "المشاريع المنجزة × الجودة": "Completed projects × quality",
    "ساعات التصفح": "Browsing hours",
    "التراكمية": "Accumulation",
    "البصمة الأصلية مقابل الردود": "Original posts vs. replies",
    "الاتزان": "Composure",
    "محور التركيز": "Focus",
    "وضوح الغاية": "Clarity of purpose",
    "العمل الجماعي (+20%)": "Teamwork (+20%)",
    "عالم الأفكار مع تراكمية عالية": "World of ideas with high accumulation",
    "حدّ المقياس (بين 5 و100)": "Scale limit (between 5 and 100)",
    "سُنّة اليوم ✅": "Today's sunna ✅",
    # Validation
    "⚠️ الرجاء إدخال اسم مستخدم صالح قبل التحليل.": "⚠️ Please enter a valid user name before the analysis.",
    "⚠️ أدخل بيانات نشاطك الرقمي أولاً (كل القيم الحالية تساوي صفراً).":
        "⚠️ Enter your digital activity first (all current values are zero).",
    "ℹ️ ساعات التصفح مرتفعة جداً مقارنة بنسبة الإنتاج المعلنة. تأكد من دقة المعطيات.":
        "ℹ️ Browsing hours are very high compared with the stated production ratio. Please check your inputs.",
    "ℹ️ جودة عالية دون مشاريع منجزة: ربما يلزم تعديل أحد المؤشرين.":
        "ℹ️ High quality without completed projects: one of the two may need adjusting.",
    # Badges
    "بذرة الثبات": "Seed of steadfastness", "أسبوع كامل": "A full week", "أسبوعان متتاليان": "Two weeks in a row",
    "شهر من الثبات": "A steadfast month", "الأربعون": "The forty", "عشر لبنات": "Ten bricks",
    "خمسون يوماً": "Fifty days", "مئة يوم": "A hundred days",
    # Mois
    "يناير": "January", "فبراير": "February", "مارس": "March", "أبريل": "April", "مايو": "May", "يونيو": "June",
    "يوليو": "July", "أغسطس": "August", "سبتمبر": "September", "أكتوبر": "October", "نوفمبر": "November",
    "ديسمبر": "December",
    # Tableau des membres d'un groupe
    "الاسم": "Name", "اليوم": "Today", "أيام الأسبوع": "Days this week", "أيام متتالية": "Days in a row",
    "تحديات الأسبوع": "Weekly challenges",
}

# « التراكمية (×1.12) » : libellé suivi d'un facteur, traduit sans le facteur
_WITH_FACTOR = re.compile(r"^(.*) (\(×[0-9.]+\))$")


def tr(text, lang=None):
    """Traduction d'un texte du domaine (inchangé en arabe, ou s'il n'est pas dans le dictionnaire).

    `lang` force la langue (rapport PDF construit hors du fil de la session) ; par défaut, celle de la session.
    """
    if (lang or globals()["lang"]()) != "en" or not isinstance(text, str):
        return text
    if text in EN:
        return EN[text]
    m = _WITH_FACTOR.match(text)
    if m and m.group(1) in EN:
        return f"{EN[m.group(1)]} {m.group(2)}"
    return text
