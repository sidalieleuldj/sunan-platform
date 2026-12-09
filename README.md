# 🕌 منصة السُّنَن الرقمية | Digital Sunan Platform

> **"نحو هندسة حضارية لعصر ما بعد الطوفان الرقمي"**

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://share.streamlit.io/)
[![Python](https://img.shields.io/badge/Python-3.8%2B-blue)](https://www.python.org/)
[![Status](https://img.shields.io/badge/Status-Active-green)]()

<p align="center">
  <img src="docs/screenshot-desktop.png" alt="الواجهة العربية على الحاسوب" width="640">
  &nbsp;
  <img src="docs/screenshot-mobile.png" alt="English interface on a phone, dark theme" width="200">
</p>

---

## 📖 نبذة عن المشروع
**منصة السنن الرقمية** هي أداة تقنية تفاعلية تهدف إلى تحويل مفاهيم "فقه التغيير" و"السنن الاجتماعية" من نظريات فكرية إلى **مؤشرات قياسية** يمكن للفرد والمجموعة متابعتها يومياً.
في ظل "الطوفان الرقمي"، تعمل المنصة كبوصلة لتحديد الموقع الحضاري للفرد: هل هو في مسار الصعود (الفعالية) أم الهبوط (الغثائية)؟

---

## 🧠 المرجعية الفكرية (الجذور)

يعتمد التطبيق في خوارزميات التقييم على دمج التكنولوجيا بـ "سنن النفس والاجتماع" المستخلصة من فكر:

### 1. مالك بن نبي (مفهوم الفعالية)
* **عالم الأشياء vs عالم الأفكار:** التطبيق لا يقيس "كم ساعة قضيت"، بل "ماذا أنتجت؟".
* **الزمن الحضاري:** محاولة لإنقاذ الزمن من السيولة عبر معادلة رياضية (الإنتاج ÷ الوقت).

### 2. الطيب برغوث (السنن والمناعة)
* **المناعة الحضارية:** قياس مدى استقلال الفرد نفسياً وفكرياً عن ضجيج "الترند" وردود الأفعال.
* **سنن التغيير:** تحويل القوانين الاجتماعية إلى دالة رياضية تحذر المستخدم عند الخلل.

---

## 📊 شرح المؤشرات (الخوارزميات)

يقوم التطبيق بتحليل المدخلات بناءً على "مثلث الحضارة":

| المؤشر | المعنى الحضاري | طريقة القياس |
| :--- | :--- | :--- |
| **⏱️ الفعالية (Efficiency)** | القدرة على تحويل الزمن إلى عمل وتغيير الواقع. | نسبة (مشاريع منجزة + تعلم) مقابل (ساعات استهلاك). |
| **🛡️ المناعة (Immunity)** | الاستقلال النفسي والفكري (الامتناع عن اللغو). | نسبة (المنشورات الأصلية) مقابل (الردود الجدلية). |
| **🤝 التماسك (Cohesion)** | الانتقال من "الفردية" إلى "الشبكة الاجتماعية". | مدى توافق المهام اليومية مع هدف أكبر + العمل الجماعي. |

---

### 🧱 التراكمية (Accumulation) — مقيسة لا مُصرَّح بها
منذ الإصدار 2 من المعادلات، لم تعد التراكمية تُدخَل يدوياً، بل تُحسب من انتظام حفظ القياسات:
نصفها لعدد أيام الحفظ في آخر 7 أيام، ونصفها لعدد الأيام المتتالية (حتى 7). اليوم الأول = 1.4/10، وأسبوع كامل = 10/10.

*L'accumulation est mesurée à partir de la régularité des sauvegardes (jours actifs sur 7 jours + série de jours consécutifs), et non plus déclarée avec un curseur.*

**فترة البداية:** لا يُطبَّق تشخيص « 🌪️ الهدر الزمني » قبل اليوم الثالث من التسجيل، لأن التراكمية المنخفضة في البداية لا تعني انقطاعاً. *Pas de diagnostic « gaspillage du temps » avant le 3ᵉ jour enregistré.*

Chaque score affiche aussi le détail de son calcul (« 🔍 لماذا هذه النتيجة؟ »).

---

### 📅 سُنّة اليوم (Défi du jour)
سُنّة واحدة للجميع طوال اليوم، تتغير كل يوم من بين 7 سُنن. عند إنجازها (✅) تُضاف 5 نقاط إلى المؤشر الذي تقوّيه
(الفعالية أو المناعة أو التماسك)، ويُعرض عدد التحديات المنجزة في آخر 7 أيام.

*Une même sunna pour tous chaque jour (7 en rotation). Cochée, elle ajoute 5 points à l'indicateur qu'elle travaille.*

---

### 🏅 الشارات (Badges d'assiduité)

Calculés à partir des jours où une mesure a été **enregistrée** (une fois obtenu, un badge reste acquis) :

| الشارة | الشرط |
| --- | --- |
| 🌱 بذرة الثبات · 🔥 أسبوع كامل · ⭐ أسبوعان متتاليان · 🏅 شهر من الثبات · 🕌 الأربعون | 3 · 7 · 14 · 30 · 40 jours consécutifs (meilleure série) |
| 🧱 عشر لبنات · 🏛️ خمسون يوماً · 🌳 مئة يوم | 10 · 50 · 100 jours enregistrés au total |

La barre latérale affiche les badges obtenus et la progression vers les suivants, annonce le badge que la
sauvegarde du jour ferait gagner, puis le célèbre après la sauvegarde. Rien de plus n'est enregistré dans la feuille.

### 🗓️ حصيلة الشهر (Bilan mensuel)

En tête de l'onglet « 📈 مساري » : le mois en cours comparé au mois précédent, à partir des jours enregistrés
(une valeur par jour, la moyenne du jour). Régularité en taux (jours enregistrés / jours écoulés, car le mois en
cours est partiel), moyenne de chaque indicateur avec son écart, plus longue série du mois, sunnas accomplies
et indicateur le plus amélioré. La même synthèse figure dans le rapport PDF (`sunan/monthly.py`).

### 🎯 الأهداف الشخصية (Objectifs personnels)

Dans la barre latérale, « 🎯 أهدافي » fixe une cible par indicateur (0 = aucune, par pas de 5) et un nombre de
jours enregistrés par semaine. L'onglet « 📈 مساري » montre la progression sur les 7 derniers jours : moyenne des
mesures enregistrées pour chaque indicateur, nombre de jours enregistrés, ✅ pour chaque objectif atteint. Les
objectifs sont enregistrés avec la prochaine mesure (colonne `Goals`, ex. `eff=60;def=0;coh=70;days=5`) et repris
de la dernière mesure du même nom ; le rapport PDF les reprend (`sunan/goals.py`).

### 📝 ملاحظة اليوم (Note du jour)

Après une analyse, un champ « 📝 ملاحظة اليوم » (280 caractères au plus) permet d'écrire une courte réflexion :
ce qui a aidé, ce qui a freiné. Elle est enregistrée avec la mesure (colonne `Note`) et reprise dans le rapport PDF.
Elle est **privée** : jamais affichée dans le groupe ni au responsable. On ne l'écrit que connecté à un compte
Google, et chaque note n'est relue (journal « 📝 ملاحظاتي » dans « 📈 مساري », export CSV) que par le compte qui
l'a enregistrée : réserver un nom libre ne donne pas accès aux notes que d'autres y auraient laissées (`sunan/notes.py`).

### ⏰ التذكير اليومي (Rappel quotidien)

- **Bandeau du jour** (au-dessus des onglets) : tant que la mesure du jour n'est pas enregistrée, il rappelle
  la série en cours qui se romprait (« 🔥 احفظه لتحافظ على سلسلة 8 أيام ») et les badges que la sauvegarde ferait
  gagner ; après une série rompue, il invite à en recommencer une. Il disparaît dès la sauvegarde.
- **Rappel dans l'agenda** (barre latérale, « ⏰ تذكير يومي ») : choisir une heure puis télécharger un fichier
  `.ics` contenant un événement répété chaque jour, avec alarme et lien vers l'application. L'heure est locale
  (sans fuseau) ; Google Calendar, l'agenda iPhone et Outlook l'importent. Aucun courriel n'est envoyé et rien
  n'est enregistré (`sunan/reminder.py`).

### 👥 المجموعات (Groupes)
اكتب رمز مجموعة في الشريط الجانبي (الرمز نفسه لكل الأعضاء) ثم احفظ قياسك لتنضمّ. تعرض المجموعة:
عدد الأعضاء، الحاضرين اليوم، متوسط التراكمية، تحديات الأسبوع، وجدول انتظام كل عضو.
لا تُعرض درجات أي عضو: فقط متوسط المجموعة، وابتداءً من 3 أعضاء.

*Un code libre, partagé entre membres (casse et espaces ignorés). On rejoint le groupe en enregistrant
une mesure avec ce code ; le groupe d'une personne est celui de sa dernière mesure (code vide = quitter).
Le code est la seule protection : quiconque le connaît voit les noms et la régularité des membres.
Comme les noms ne sont pas vérifiés, le code n'est jamais prérempli : chacun le saisit à chaque visite.
La colonne `Group` est ajoutée en fin de feuille ; les anciennes lignes restent valides.*

**👑 مشرف المجموعة** : le premier membre actuel ayant enregistré avec le code en étant connecté avec Google
(si il quitte le groupe ou supprime ses données, le suivant prend le relais). Son nom est affiché aux membres.
Il voit en plus, dans « 👑 لوحة مشرف المجموعة » : le nombre de membres ayant enregistré chaque jour (28 jours),
l'objectif de groupe des 4 dernières semaines, et les membres sans mesure depuis 3 jours ou plus, pour les
encourager. Jamais de scores ; la page de confidentialité le décrit.

**🎯 هدف المجموعة هذا الأسبوع** : que chaque membre enregistre sa mesure au moins 5 jours sur les 7 derniers.
La barre de progression compte au plus 5 jours par membre (un membre très assidu ne peut pas « porter » le groupe)
et indique combien de membres ont atteint l'objectif ; un message célèbre le groupe quand tous l'ont atteint.
Il repose sur la régularité déjà affichée dans le tableau des membres : rien de plus n'est montré ni enregistré.

---

## 🚀 دليل الاستخدام

تنقسم الواجهة إلى ثلاثة تبويبات تحت شريط الترحيب (اسمك، سلسلتك، شاراتك، تاريخ اليوم):

1.  **🧭 تحليل اليوم:** اضبط المؤشرات في الشريط الجانبي ثم اضغط `🚀 تحليل الوعي الحضاري`: موقعك في الدورة الحضارية، العدادات الثلاثة، تدقيق الزمن، خطة الإنقاذ ورادار التوازن. ثم `💾 حفظ في الأرشيف الحضاري` لترحيل قياسك إلى السجل السحابي (Google Sheets).
2.  **📈 مساري:** مقارنتك بالجيل الرقمي، ومنحنى تطورك عبر الزمن، وتحميل سجلك (CSV).
3.  **👥 مجموعتي:** انتظام المجموعة وهدفها الأسبوعي، ولوحة المشرف.

### 🎨 التصميم / Design

- **Palette** : prune `#6d0051` (bandeau, onglets), ambre `#ffb300` (accents, onglet actif, bouton principal),
  crème `#fee8ba` (cartouche du verset). Titres en **Amiri**, texte en **Cairo**.
- **En-tête** : bandeau prune avec le verset ﴿ فَلَن تَجِدَ لِسُنَّتِ اللَّهِ تَبْدِيلًا ۖ وَلَن تَجِدَ لِسُنَّتِ اللَّهِ تَحْوِيلًا ﴾
  (Fatir 35:43), cité en arabe dans les deux langues, avec sa traduction en anglais.
- **Sens de lecture** : en arabe, la page se lit de droite à gauche et la barre latérale est à droite ; en anglais,
  de gauche à droite avec la barre à gauche (bloc `RTL_LAYOUT` dans `app.py`, qui s'appuie sur la structure interne
  de Streamlit : à revérifier après une mise à jour de Streamlit).
- **Thèmes clair et sombre** : définis dans `.streamlit/config.toml` (`[theme.light]`, `[theme.dark]`) ; l'app suit
  le réglage de l'appareil, modifiable dans le menu ⋮. Changer de thème ne relance pas le script : le CSS de
  `app.py` n'utilise que des couleurs lisibles sur les deux fonds.
- **Téléphone** : en-tête compact, jauges et radar sans barre d'outils Plotly, titres de graphiques hors du graphique.
- **Icône** : étoile à huit branches (`assets/icon.png`), dans l'onglet du navigateur et en logo de la barre latérale.

### 🌐 اللغة / Language

- La barre latérale propose **العربية / English** (en haut). Le choix est gardé dans l'adresse : un lien
  `…/?lang=en` ouvre directement l'interface anglaise, de gauche à droite.
- Ce qui est traduit : toute l'interface (textes, graphiques, diagnostics, sunnas, badges, mois), le rappel `.ics`,
  les rapports PDF (personnel et du groupe, mis en page de gauche à droite) et l'export CSV (en-têtes, diagnostic, focus).
- Ce qui reste en arabe : les données enregistrées dans la feuille, pour que l'historique reste le même quelle que
  soit la langue choisie, et les noms des personnes.
- Code : `sunan/i18n.py`. `T("…", "…")` écrit un texte de l'interface dans les deux langues, là où il est
  affiché ; `tr(…)` traduit les textes du domaine définis en arabe ailleurs (dictionnaire `EN`). Le test
  `test_english_interface_has_no_arabic_left` vérifie qu'aucun texte arabe ne reste affiché en anglais
  (hors noms des personnes).

---

## 🛠️ التقنيات المستخدمة

* **لغة البرمجة:** Python
* **واجهة المستخدم:** [Streamlit](https://streamlit.io/)
* **معالجة البيانات:** Pandas
* **الرسوم البيانية:** Plotly (Interactive Radar & Line Charts)
* **قاعدة البيانات:** Google Sheets API (تخزين سحابي)

---

## 🧑‍💻 Développement / التطوير

```
app.py              ← l'interface Streamlit uniquement
sunan/scoring.py    ← le calcul des indicateurs (fonctions pures)
sunan/storage.py    ← la lecture et l'écriture dans Google Sheets
sunan/history.py    ← le cache de l'historique, partagé par toutes les sessions
sunan/groups.py     ← les groupes
sunan/badges.py     ← les badges d'assiduité
sunan/auth.py       ← la connexion Google (optionnelle)
sunan/report.py     ← le rapport PDF
sunan/privacy.py    ← la page « الخصوصية والشروط » (?page=privacy)
sunan/fonts/        ← police Amiri (SIL OFL, voir OFL.txt) pour l'arabe dans le PDF
assets/icon.png     ← icône de l'app (onglet du navigateur, logo de la barre latérale)
docs/               ← captures d'écran du README
tests/              ← les tests automatiques
```

Lancer l'application et les tests en local :

```bash
pip install -r requirements.txt -r requirements-dev.txt
streamlit run app.py
python -m pytest -q
```

Les tests s'exécutent aussi automatiquement sur GitHub à chaque pull request (onglet **Actions**).

**Lecture de la feuille :** l'historique est gardé en mémoire et partagé par tous les visiteurs. La feuille est relue
au plus toutes les 5 minutes (et après une suppression de compte) ; une sauvegarde ajoute sa ligne au cache sans tout
relire. Une modification faite directement dans la feuille apparaît donc dans l'application en 5 minutes au plus.

**Format de la feuille Google :** les 6 premières colonnes (`Name, Date, Score_Eff, Score_Def, Score_Coh, Diagnosis`) restent inchangées. Les colonnes suivantes enregistrent l'heure, la version des formules (`Formula_Version`) et toutes les réponses. L'en-tête est complété automatiquement lors de la première sauvegarde.

### ⬇️ Export CSV / تحميل السجل

Sous le parcours historique, « ⬇️ تحميل سجلي (CSV) » télécharge toutes les mesures du nom affiché
(dates, scores, diagnostic, réponses, code de groupe), avec des en-têtes dans la langue de l'interface, encodé en UTF-8 avec BOM
pour qu'Excel affiche l'arabe correctement. L'empreinte du compte n'est pas exportée ; un nom protégé par
un autre compte n'a ni historique ni export.

### 📄 Rapport PDF / تقرير PDF

Après une analyse, le bouton « 📄 تحميل التقرير (PDF) » télécharge un rapport aux couleurs de l'app (en-tête prune
avec le verset, titres de section suivis d'une barre ambre) : scores, diagnostic,
cycle civilisationnel, audit du temps, détail de chaque score, régularité (accumulation, série, défis), badges
(obtenus et prochains),
sunna du jour, courbe des 30 derniers jours et plan d'action. Le PDF n'est généré qu'au clic.
Le rapport suit la langue de l'interface : en arabe de droite à gauche, en anglais de gauche à droite
(`build_report(..., lang="en")`). L'arabe est mis en forme avec `fpdf2` + `uharfbuzz` et la police Amiri incluse
dans le dépôt ; chaque cellule est mise en forme selon son contenu (un nom arabe dans un rapport anglais reste lisible).

**Rapport du groupe** : dans « 👑 لوحة مشرف المجموعة », le responsable télécharge « 📄 تقرير المجموعة (PDF) » à
partager avec le groupe : résumé (membres, présents, accumulation, objectif de la semaine, moyennes du groupe
s'il compte au moins 3 membres), participation des 28 derniers jours, objectif des 4 dernières semaines, régularité
de chaque membre et membres à encourager. Aucune note individuelle n'y figure (`report.build_group_report`).

### 🔐 Connexion Google (optionnelle) / الدخول بحساب Google

Sans configuration, l'application reste anonyme comme avant. Une fois configurée :
- un bouton « الدخول بحساب Google » apparaît dans la barre latérale ;
- le **premier compte** qui enregistre une mesure sous un nom le **réserve** : l'historique, la sauvegarde
  et le groupe de ce nom ne sont plus accessibles qu'à ce compte (les anciennes mesures anonymes de ce nom
  lui reviennent) ; les noms jamais enregistrés avec un compte restent libres ;
- connecté, on retrouve son nom et son code de groupe à chaque visite ;
- la feuille ne garde **pas l'e-mail**, seulement une empreinte (colonne `Account`).
- « 🗑️ حذف بياناتي » (barre latérale, connecté) supprime **définitivement** toutes les mesures du compte
  (et les anciennes mesures anonymes de ses noms), après une case de confirmation ; le nom redevient libre.

Mise en place (une seule fois) :
1. Dans [Google Cloud Console](https://console.cloud.google.com/apis/credentials) : *Create credentials* →
   *OAuth client ID* → *Web application*. URI de redirection autorisée :
   `https://<votre-app>.streamlit.app/oauth2callback` (et `http://localhost:8501/oauth2callback` pour le local).
2. Dans les secrets de l'application (Streamlit Cloud → *Settings* → *Secrets*), ajouter :

```toml
[auth]
redirect_uri = "https://<votre-app>.streamlit.app/oauth2callback"
cookie_secret = "<une longue chaîne aléatoire>"
client_id = "<client id Google>"
client_secret = "<client secret Google>"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

`cookie_secret` peut être généré avec `python -c "import secrets; print(secrets.token_hex(32))"`.
Si l'écran de consentement OAuth est en mode *Testing*, seuls les comptes ajoutés comme testeurs peuvent se connecter.

### 🔒 Confidentialité et conditions / الخصوصية والشروط

La page `https://<votre-app>.streamlit.app/?page=privacy` décrit ce que l'application enregistre, qui le voit
et les conditions d'utilisation (en arabe, avec un résumé en anglais). Elle est publique : elle ne demande
pas de connexion et ne lit pas la feuille. Un lien « 🔒 الخصوصية والشروط » y mène depuis la barre latérale.

Adresse de contact pour les demandes d'accès ou de suppression (facultatif, dans les secrets) :

```toml
[privacy]
contact = "<adresse de contact>"
```

Pour ouvrir la connexion Google à tous : dans Google Auth Platform → *Branding*, mettre cette adresse
dans *Privacy policy link* et *Terms of service link*, puis *Audience* → *Publish app*.
Le texte de la page doit être mis à jour si de nouvelles données sont enregistrées.

---

## 💬 اقتباسات ملهمة

> "إن قضية الحضارة لا تحل بتكديس المنتجات، بل بحل مشكلة الإنسان." — *مالك بن نبي*

> "من لا يملك مناعة حضارية، تجرفه سيول العولمة." — *الطيب برغوث*

---

Designed with ❤️ for the Revival of the Ummah.
