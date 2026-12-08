"""Page « الخصوصية والشروط » (confidentialité et conditions d'utilisation).

Affichée à l'adresse `?page=privacy`, sans connexion ni accès à la feuille, pour que Google
(écran de consentement OAuth) et les visiteurs puissent la lire. Le texte décrit ce que
l'application enregistre réellement : à mettre à jour si les colonnes de la feuille changent.

Adresse de contact facultative dans les secrets :

    [privacy]
    contact = "adresse@exemple.com"
"""

PAGE_PARAM = "page"
PAGE_VALUE = "privacy"
UPDATED = "2026-12-08"


def contact_from(secrets):
    """Adresse de contact des secrets ([privacy] contact), ou "" si absente."""
    try:
        return str(secrets["privacy"].get("contact", "")).strip()
    except Exception:  # pas de fichier de secrets, ou pas de section [privacy]
        return ""


def is_privacy_request(query_params):
    return str(query_params.get(PAGE_PARAM, "")).strip().lower() == PAGE_VALUE


def arabic_text(contact=""):
    reach = (f"راسلنا على: {contact}" if contact
             else "تواصل مع مسؤول التطبيق (العنوان مذكور في شاشة الدخول بحساب Google).")
    return f"""
## 🔒 الخصوصية وشروط الاستخدام

*آخر تحديث: ⁦{UPDATED}⁩*

### ما الذي نحفظه؟
عند الضغط على «حفظ» فقط، يُحفظ في جدول Google Sheets خاص بالتطبيق:
- **الاسم** الذي تكتبه (يمكنك استعمال اسم مستعار).
- **إجاباتك** على المعايير، و**نتائجك** وتشخيصها، والتاريخ والوقت.
- **رمز المجموعة** إن كتبته، و**أهدافك** إن حددتها.
- **ملاحظة اليوم** إن كتبتها (متاحة بعد الدخول بحساب Google): لا تظهر في المجموعة ولا للمشرف، ولا يعيد قراءتها في التطبيق إلا الحساب الذي كتبها.
- إن دخلت بحساب Google: **بصمة مشفّرة** لبريدك الإلكتروني (لا نحفظ البريد نفسه ولا اسمك في Google ولا صورتك).

التحليل دون حفظ، وتقرير PDF، لا يُحفظ منهما شيء.

### الدخول بحساب Google
الدخول اختياري. نطلب من Google بريدك واسمك فقط، لنتحقق من هويتك ونحمي الاسم الذي حجزته.
يحفظ المتصفح ملف تعريف ارتباط (cookie) لإبقائك متصلاً مدة أقصاها 30 يوماً أو حتى تضغط «خروج». لا نطلب أي صلاحية أخرى على حسابك.

### من يرى بياناتك؟
- **الأسماء غير المحجوزة ليست سرية**: من يكتب الاسم نفسه يرى سجله. سجّل الدخول ليُحجز اسمك لحسابك.
- **المجموعة**: من يعرف الرمز يرى اسمك وانتظامك، لا درجاتك. المتوسطات لا تظهر قبل 3 أعضاء.
- **مشرف المجموعة** (أول عضو حفظ بالرمز وهو متصل بحساب Google، ويظهر اسمه للأعضاء): يرى أيضاً عدد الحاضرين كل يوم، وتقدّم هدف الأسابيع الأخيرة، ومن لم يحفظ منذ 3 أيام أو أكثر، دون أي درجة.
- **المقارنة بالآخرين**: متوسطات مجمّعة دون أسماء.
- **مسؤول التطبيق** يستطيع الاطلاع على الجدول لصيانته.

لا نبيع بياناتك، ولا نعرض إعلانات، ولا نشاركها مع أي جهة.

### من يستضيف التطبيق؟
يعمل التطبيق على Streamlit Community Cloud، والبيانات في Google Sheets، والدخول عبر Google.
تُحمَّل الخطوط من Google Fonts والأيقونة من Flaticon، فتصل إليها عنوان IP الخاص بك كأي موقع.

### حقوقك
- **الحذف بنفسك**: بعد الدخول بحساب Google، افتح «🗑️ حذف بياناتي» في الشريط الجانبي لحذف كل ما حفظته بهذا الحساب نهائياً، ويصبح اسمك متاحاً من جديد.
- **نسخة من بياناتك**: زر «⬇️ تحميل سجلي (CSV)» تحت مسارك التاريخي يحمّل كل قياساتك المحفوظة بهذا الاسم.
- **القياسات المحفوظة دون حساب** لا يمكن إثبات صاحبها: لحذفها أو لتصحيح بياناتك، {reach}
- الضغط على «خروج» يُنهي اتصالك من هذا المتصفح فقط، ولا يحذف بياناتك المحفوظة.

### شروط الاستخدام
- التطبيق أداة للتأمل الذاتي وتنظيم الوقت، مجاني ويُقدَّم «كما هو» دون ضمان.
- النتائج تقديرية، وليست حكماً على الأشخاص ولا استشارة طبية أو نفسية.
- لا تكتب في الاسم أو رمز المجموعة بيانات حساسة أو أسماء أشخاص آخرين.
- يُمنع انتحال اسم غيرك أو إساءة استخدام التطبيق؛ ويمكن للمسؤول حذف ما يخالف ذلك.
- قد تتغير هذه الصفحة؛ ويظهر تاريخ آخر تحديث أعلاها.
"""


def english_text(contact=""):
    reach = f"email {contact}" if contact else "contact the app administrator (see the Google sign-in screen)"
    return f"""
## Privacy policy and terms (English summary)

*Last updated: {UPDATED}*

**What we store.** Only when you press "save": the name you type (a nickname is fine), your answers,
scores and diagnosis, the date and time, the optional group code, goals and daily note (available once signed in with
Google, never shown to the group or its leader, and readable in the app only by the account that wrote it), and, if you signed in with Google,
a one-way hash of your email address. We do not store your email address, Google name or picture.
Analyses that are not saved and PDF reports are not stored.

**Google sign-in** is optional. We request only your email address and basic profile (OpenID Connect
scopes `openid email profile`) to verify who you are and protect the name you reserved. A cookie keeps
you signed in for up to 30 days or until you log out. We request no other access to your Google account.

**Who can see your data.** Names not reserved by a Google account are not private: anyone typing the same
name sees its history. People who know your group code see your name and regularity, not your scores.
The group leader (the first member who saved with the code while signed in with Google, named to the group)
also sees daily attendance, recent weekly goals and who has not saved for 3 days or more, never scores.
Comparisons with other users use anonymous averages. The app administrator can read the spreadsheet to
maintain it. We do not sell or share your data and show no ads.

**Hosting.** Streamlit Community Cloud (app), Google Sheets (data), Google (sign-in), Google Fonts and
Flaticon (font and icon, which receive your IP address like any website).

**Your rights.** Signed in with Google, open "🗑️ حذف بياناتي" (delete my data) in the sidebar to permanently
delete everything saved with your account; your name becomes free again. Measures saved without an account
cannot be tied to you: to delete them, or to correct your data, {reach}. "⬇️ تحميل سجلي (CSV)" below your history
downloads a copy of all measures saved under your name.

**Terms.** Free self-reflection tool provided "as is", without warranty. Results are estimates, not a
judgement of anyone and not medical or psychological advice. Do not enter sensitive data or other
people's names. Impersonation and abuse are forbidden; offending entries may be removed.
This page may change; the date above shows the last update.
"""


def app_base_url(secrets):
    """Adresse publique de l'application, déduite de [auth] redirect_uri ; "" si inconnue."""
    try:
        uri = str(secrets["auth"].get("redirect_uri", "")).strip()
    except Exception:
        return ""
    suffix = "/oauth2callback"
    return uri[: -len(suffix)] if uri.endswith(suffix) else ""


def page_url(secrets):
    """Lien vers cette page : absolu si l'adresse publique est connue (lien sûr hors de l'iframe)."""
    base = app_base_url(secrets)
    return f"{base}/?{PAGE_PARAM}={PAGE_VALUE}" if base else f"?{PAGE_PARAM}={PAGE_VALUE}"
