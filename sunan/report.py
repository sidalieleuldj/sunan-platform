"""Rapport PDF d'une mesure (fonction pure : données en entrée, octets PDF en sortie).

Le texte arabe est mis en forme par HarfBuzz (fpdf2 + uharfbuzz) avec la police Amiri,
incluse dans sunan/fonts (licence SIL OFL). Les nombres sont écrits dans des cellules à part
pour ne pas dépendre de l'algorithme bidi.
"""
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from .i18n import HERO_VERSE, tr
from .scoring import (
    DAILY_SUNAN_BY_ID, DAILY_SUNNA_BONUS, FORMULA_VERSION, INDICATOR_NAMES, INDICATORS,
    calculate_time_audit, explain_scores, get_civilization_stage, get_resources,
)

FONT_DIR = Path(__file__).resolve().parent / "fonts"
SERIES_COLORS = [(0xa8, 0x32, 0x7f), (0xe6, 0x9b, 0x00), (0x2a, 0x9d, 0x8f)]  # mêmes couleurs que l'app
PLUM = (0x6d, 0x00, 0x51)     # couleurs du design de l'app (prune, ambre, crème)
AMBER = (0xff, 0xb3, 0x00)
CREAM = (0xfe, 0xe8, 0xba)
LINE = (0xe8, 0xdc, 0xc4)
GREY = (0x6b, 0x6b, 0x6b)
TEXT = (0x1a, 0x1a, 0x1a)


def _month(stats, lang):
    from .monthly import MONTH_NAMES
    return f"{tr(MONTH_NAMES[stats.month - 1], lang)} {stats.year}"


def _strip_emoji(text):
    """La police n'a pas d'emoji : on les retire des libellés repris de l'app."""
    return " ".join("".join(ch for ch in text if ord(ch) < 0x2190 or _has_arabic(ch)).split())


def _has_arabic(text):
    """Lettres arabes, formes de présentation comprises (sans les sélecteurs de variante d'emoji FE00-FE0F)."""
    return any("\u0600" <= ch <= "\u06ff" or "\ufb50" <= ch <= "\ufdff" or "\ufe70" <= ch <= "\ufeff"
               for ch in str(text))


class _Report:
    """Mise en page dans le sens de lecture : de droite à gauche en arabe, de gauche à droite en anglais."""

    def __init__(self, lang="ar"):
        from fpdf import FPDF

        self.lang = "en" if lang == "en" else "ar"
        self.en = self.lang == "en"
        self.start, self.end = ("L", "R") if self.en else ("R", "L")   # alignement du début / de la fin de ligne
        pdf = FPDF(format="A4")
        pdf.set_margins(18, 16, 18)
        pdf.set_auto_page_break(True, margin=18)
        pdf.add_font("Amiri", "", str(FONT_DIR / "Amiri-Regular.ttf"))
        pdf.add_font("Amiri", "B", str(FONT_DIR / "Amiri-Bold.ttf"))
        pdf.set_title(self.t("تقرير منصة السنن الرقمية", "Sunan Digital Platform report"))
        pdf.set_lang(self.lang)
        pdf.add_page()
        self.pdf = pdf
        self.width = pdf.w - pdf.l_margin - pdf.r_margin

    def t(self, ar, en):
        """Texte du rapport dans sa langue."""
        return en if self.en else ar

    def tr(self, text):
        """Texte du domaine (diagnostic, sunna, indicateur...) traduit dans la langue du rapport."""
        return tr(text, self.lang)

    def _shaping(self, text):
        """Texte contenant de l'arabe : de droite à gauche ; nombres, dates, anglais : de gauche à droite."""
        if _has_arabic(text):
            self.pdf.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="ara")
        else:
            self.pdf.set_text_shaping(use_shaping_engine=True, direction="ltr")

    def cell(self, w, h, text, align="L", **kwargs):
        text = str(text)
        self._shaping(text)
        self.pdf.cell(w, h, text, align=align, **kwargs)

    ltr_cell = cell   # nombres, dates, fractions (« 44 / 100 », « +15.0 »)

    def font(self, size=12, bold=False, color=TEXT):
        self.pdf.set_font("Amiri", "B" if bold else "", size)
        self.pdf.set_text_color(*color)

    def title(self, text):
        """Bandeau prune en haut de page : titre en blanc, verset de Fatir dans un encadré crème, filet ambre."""
        pdf = self.pdf
        band = 52 if self.en else 46
        pdf.set_fill_color(*PLUM)
        pdf.rect(0, 0, pdf.w, band, style="F")
        pdf.set_fill_color(*AMBER)
        pdf.rect(0, band, pdf.w, 2, style="F")
        pdf.set_xy(pdf.l_margin, 9)
        self.font(20, bold=True, color=(0xff, 0xff, 0xff))
        self.cell(self.width, 11, text, align=self.start, new_x="LMARGIN", new_y="NEXT")
        # Le verset reste en arabe dans les deux langues (comme dans l'app), avec sa traduction en anglais
        box_y = pdf.get_y() + 3
        box_h = 20 if self.en else 15
        pdf.set_fill_color(*CREAM)
        pdf.set_draw_color(*AMBER)
        pdf.set_line_width(0.6)
        pdf.rect(pdf.l_margin, box_y, self.width, box_h, style="DF", round_corners=True, corner_radius=3)
        pdf.set_xy(pdf.l_margin, box_y + 1)
        self.font(14, bold=True, color=PLUM)
        self.cell(self.width, 8, HERO_VERSE, align="C", new_x="LMARGIN", new_y="NEXT")
        self.font(9, color=GREY)
        self.cell(self.width, 5, "سورة فاطر: 43", align="C", new_x="LMARGIN", new_y="NEXT")
        if self.en:
            self.cell(self.width, 5, "\u201cYou will never find any change in the way of God, nor any alteration.\u201d"
                      " (Fatir 35:43)", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_xy(pdf.l_margin, band + 8)

    def subheading(self, text):
        self.font(13, bold=True)
        self.cell(self.width, 8, text, align=self.start, new_x="LMARGIN", new_y="NEXT")

    def heading(self, text):
        """Titre de section en prune, suivi d'une barre ambre jusqu'au bout de la ligne (comme les titres de l'app)."""
        pdf = self.pdf
        if pdf.get_y() > pdf.h - 60:
            pdf.add_page()
        pdf.ln(3)
        self.font(15, bold=True, color=PLUM)
        self._shaping(text)
        tw = min(pdf.get_string_width(text), self.width - 20)
        y = pdf.get_y()
        self.cell(self.width, 9, text, align=self.start, new_x="LMARGIN", new_y="NEXT")
        gap, bar_h = 3, 1.8
        bar_w = self.width - tw - gap
        bar_x = pdf.l_margin + tw + gap if self.en else pdf.l_margin
        pdf.set_fill_color(*AMBER)
        pdf.rect(bar_x, y + 4.5 - bar_h / 2, bar_w, bar_h, style="F", round_corners=True, corner_radius=bar_h / 2)
        pdf.ln(2)

    def row(self, label, value, bold_value=False, value_width=40):
        """Libellé au début de la ligne, valeur à la fin (à droite en arabe, à gauche en anglais : l'inverse)."""
        pdf = self.pdf
        # Saut de page avant de placer quoi que ce soit : le libellé et la valeur restent ensemble
        if pdf.will_page_break(7):
            pdf.add_page()
        y = pdf.get_y()
        label_x = pdf.l_margin if self.en else pdf.l_margin + value_width
        value_x = pdf.l_margin + self.width - value_width if self.en else pdf.l_margin
        self.font(12)
        pdf.set_xy(label_x, y)
        self.cell(self.width - value_width, 7, label, align=self.start)
        self.font(12, bold=bold_value)
        pdf.set_xy(value_x, y)
        self.cell(value_width, 7, value, align=self.end)
        pdf.set_xy(pdf.l_margin, y + 7)

    def paragraph(self, text, size=12, color=TEXT):
        self.font(size, color=color)
        self._shaping(text)
        self.pdf.multi_cell(self.width, 7, text, align=self.start, new_x="LMARGIN", new_y="NEXT")

    def chart(self, trend, height=60):
        """Tendance sur 7 jours des 3 indicateurs (axe des dates de gauche à droite, comme dans l'app)."""
        pdf = self.pdf
        if pdf.get_y() > pdf.h - height - 30:
            pdf.add_page()
        x0, y0 = pdf.l_margin + 10, pdf.get_y() + 2
        w, h = self.width - 10, height
        pdf.set_draw_color(200, 200, 200)
        pdf.set_line_width(0.2)
        self.font(8, color=GREY)
        for v in (0, 25, 50, 75, 100):
            y = y0 + h - h * v / 100
            pdf.line(x0, y, x0 + w, y)
            pdf.set_xy(pdf.l_margin, y - 2)
            self.ltr_cell(9, 4, str(v), align="R")

        days = list(trend.index)
        n = len(days)
        xs = [x0 + (w * k / (n - 1) if n > 1 else w / 2) for k in range(n)]
        for (col, _), color in zip(INDICATORS, SERIES_COLORS):
            pdf.set_draw_color(*color)
            pdf.set_fill_color(*color)
            pdf.set_line_width(0.7)
            ys = [y0 + h - h * float(v) / 100 for v in trend[f"{col}_trend"]]
            for k in range(1, n):
                pdf.line(xs[k - 1], ys[k - 1], xs[k], ys[k])
            for x, y in zip(xs, ys):
                pdf.circle(x, y, 0.9, style="F")

        # Dates : première, dernière, et quelques-unes entre les deux
        self.font(8, color=GREY)
        step = max(1, (n - 1) // 4) if n > 1 else 1
        # Pas d'étiquette intermédiaire trop proche de la dernière
        ticks = [k for k in range(0, n, step) if n - 1 - k >= step / 2] + [n - 1]
        for k in ticks:
            pdf.set_xy(xs[k] - 10, y0 + h + 1)
            self.ltr_cell(20, 4, days[k].strftime("%d/%m"), align="C")

        # Légende
        pdf.set_y(y0 + h + 7)
        # Légende, dans le sens de lecture : carré de couleur puis libellé
        lx = pdf.l_margin if self.en else pdf.w - pdf.r_margin
        for (_, label), color in zip(INDICATORS, SERIES_COLORS):
            label = self.tr(label)
            self.font(10)
            tw = pdf.get_string_width(label) + 2
            pdf.set_fill_color(*color)
            if self.en:
                pdf.rect(lx, pdf.get_y() + 2, 4, 3, style="F")
                pdf.set_xy(lx + 5, pdf.get_y())
                self.cell(tw, 7, label, align="L")
                lx += tw + 12
            else:
                pdf.rect(lx - 4, pdf.get_y() + 2, 4, 3, style="F")
                pdf.set_xy(lx - 5 - tw, pdf.get_y())
                self.cell(tw, 7, label, align="R")
                lx -= tw + 12
        pdf.ln(9)

    def table(self, headers, rows, widths):
        """Tableau dans le sens de lecture : la première colonne est la plus à droite en arabe, à gauche en anglais.

        Une cellule contenant de l'arabe est écrite de droite à gauche, les autres (nombres, dates) de gauche à droite.
        """
        pdf = self.pdf
        scale = self.width / sum(widths)
        widths = [w * scale for w in widths]

        def line(cells, bold=False, fill=False):
            if pdf.will_page_break(8):
                pdf.add_page()
            y = pdf.get_y()
            x = pdf.l_margin if self.en else pdf.w - pdf.r_margin
            self.font(11, bold=bold, color=PLUM if bold else TEXT)
            pdf.set_fill_color(*CREAM)
            for text, w in zip(cells, widths):
                if not self.en:
                    x -= w
                pdf.set_xy(x, y)
                self.cell(w, 8, text, align="C", border="B", fill=fill)
                if self.en:
                    x += w
            pdf.set_xy(pdf.l_margin, y + 8)

        pdf.set_draw_color(*LINE)
        pdf.set_line_width(0.2)
        line(headers, bold=True, fill=True)
        for row in rows:
            line(row)
        pdf.ln(2)

    def bars(self, series, height=42):
        """Histogramme d'une série date -> entier (dates de gauche à droite, comme dans l'app)."""
        pdf = self.pdf
        if pdf.get_y() > pdf.h - height - 30:
            pdf.add_page()
        x0, y0 = pdf.l_margin + 8, pdf.get_y() + 2
        w, h = self.width - 8, height
        top = max(1, int(series.max()) if len(series) else 1)
        pdf.set_draw_color(200, 200, 200)
        pdf.set_line_width(0.2)
        self.font(8, color=GREY)
        for v in sorted({0, top // 2, top}):
            y = y0 + h - h * v / top
            pdf.line(x0, y, x0 + w, y)
            pdf.set_xy(pdf.l_margin, y - 2)
            self.ltr_cell(7, 4, str(v), align="R")
        n = len(series)
        slot = w / max(n, 1)
        pdf.set_fill_color(*SERIES_COLORS[0])
        for k, v in enumerate(series.values):
            if v:
                bh = h * float(v) / top
                pdf.rect(x0 + k * slot + slot * 0.15, y0 + h - bh, slot * 0.7, bh, style="F")
        self.font(8, color=GREY)
        days = list(series.index)
        for k in sorted({0, n // 3, 2 * n // 3, n - 1} if n else set()):
            pdf.set_xy(x0 + k * slot + slot / 2 - 10, y0 + h + 1)
            self.ltr_cell(20, 4, days[k].strftime("%d/%m"), align="C")
        pdf.set_y(y0 + h + 8)


def build_report(name, day, inputs, scores, accumulation, challenges, trend=None, generated=None, badges=None,
                 monthly=None, lang="ar", goals=None, note=""):
    """Construit le rapport PDF et retourne ses octets.

    - `inputs`, `scores` : la mesure analysée ;
    - `accumulation` : scoring.Accumulation ; `challenges` : défis accomplis sur 7 jours ;
    - `trend` : scoring.daily_trend(...) de l'utilisateur, ou None / vide si pas d'historique ;
    - `badges` : badges.BadgeStatus (jours enregistrés), ou None pour omettre la section ;
    - `monthly` : monthly.MonthlyReview, ou None pour omettre le bilan du mois ;
    - `lang` : « ar » (de droite à gauche) ou « en » ;
    - `goals` : goals.goal_progress(...) (objectifs fixés), ou None / vide pour omettre la section ;
    - `note` : note du jour de la personne, ou "" pour omettre la section.
    """
    day = day or date.today()
    r = _Report(lang)
    t = r.t

    # En-tête
    r.title(t("منصة السُّنَن الرقمية — تقرير القياس", "Sunan Digital Platform — Measurement report"))
    r.row(t("الاسم", "Name"), name, bold_value=True, value_width=120)
    r.row(t("التاريخ", "Date"), day.isoformat(), value_width=120)

    # Résultats
    r.heading(t("نتائج القياس", "Results"))
    for (_, label), value in zip(INDICATORS, (scores.eff, scores.def_s, scores.coh)):
        r.row(r.tr(label), f"{value:.0f} / 100", bold_value=True)
    r.row(t("التشخيص", "Diagnosis"), _strip_emoji(r.tr(scores.diag)), value_width=90)
    stage_name, _, _ = get_civilization_stage(scores.eff, scores.def_s, scores.coh)
    r.row(t("الموقع في الدورة الحضارية", "Place in the civilizational cycle"), _strip_emoji(r.tr(stage_name)), value_width=90)

    lost_h, lost_books, lost_khatm = calculate_time_audit(inputs.d_hours, inputs.p_ratio)
    r.heading(t("تدقيق الزمن (معادلة بن نبي)", "Time audit (Bennabi's equation)"))
    r.row(t("الساعات المهدرة شهرياً", "Hours wasted per month"), f"{int(lost_h)}")
    r.row(t("كتب ضائعة", "Books not read"), f"{lost_books}")
    r.row(t("ختمات قرآن ضائعة", "Qur'an readings missed"), f"{lost_khatm}")

    # Détail des scores
    r.heading(t("لماذا هذه النتيجة؟", "Why these scores?"))
    explanation = explain_scores(inputs)
    for key, label in INDICATOR_NAMES.items():
        r.subheading(r.tr(label))
        for part, value in explanation[key]:
            if abs(value) >= 0.05:
                r.row(_strip_emoji(r.tr(part)), f"{value:+.1f}", value_width=30)

    # Régularité et sunna du jour
    r.heading(t("الانتظام", "Regularity"))
    r.row(t("التراكمية", "Accumulation"), f"{accumulation.score:g} / 10", bold_value=True)
    r.row(t("أيام متتالية", "Days in a row"), f"{accumulation.streak}")
    r.row(t("أيام الحفظ في آخر 7 أيام", "Days saved in the last 7 days"), f"{accumulation.days_7} / 7")
    r.row(t("تحديات السُّنّة في آخر 7 أيام", "Sunna challenges in the last 7 days"), f"{challenges} / 7")
    sunna = DAILY_SUNAN_BY_ID.get(inputs.daily_sunna)
    if sunna:
        indicator = r.tr(INDICATOR_NAMES[sunna.indicator])
        done = t("أُنجزت", "done") if inputs.daily_done else t("لم تُنجز بعد", "not done yet")
        r.paragraph(t(f"سُنّة اليوم: {_strip_emoji(sunna.text)} — {done} (تقوّي {indicator})",
                      f"Today's sunna: {_strip_emoji(r.tr(sunna.text))} — {done} (strengthens {indicator})"))
        if inputs.daily_done:
            r.row(t(f"مكافأة {indicator}", f"{indicator} bonus"), f"+{DAILY_SUNNA_BONUS}")

    # Note du jour (écrite par la personne elle-même ; émojis retirés, la police n'en a pas)
    note = _strip_emoji(note or "")
    if note:
        r.heading(t("ملاحظة اليوم", "Today's note"))
        r.paragraph(note)

    # Objectifs personnels (7 derniers jours)
    if goals:
        r.heading(t("أهدافي (آخر 7 أيام)", "My goals (last 7 days)"))
        for item in goals:
            label = t("أيام الحفظ", "Days saved") if item.key == "days" else r.tr(item.label)
            current = "—" if item.current is None else f"{round(item.current)}"
            done = t(" — تحقق", " — reached") if item.reached else ""
            r.row(label + done, f"{current} / {item.target}", bold_value=item.reached)
        reached = sum(i.reached for i in goals)
        r.paragraph(t(f"تحقق {reached} من {len(goals)}.", f"{reached} of {len(goals)} reached."), size=10, color=GREY)

    # Badges d'assiduité (jours enregistrés seulement)
    if badges is not None:
        r.heading(t("الشارات", "Badges"))
        if badges.earned:
            r.paragraph(t("المكتسبة: ", "Earned: ") + t("، ", ", ").join(r.tr(b.name) for b in badges.earned))
        else:
            r.paragraph(t("لا شارات بعد: احفظ قياسك ثلاثة أيام متتالية لتنال أولاها.",
                          "No badges yet: save your measurement three days in a row to earn the first one."))
        r.row(t("أطول سلسلة (أيام محفوظة)", "Longest streak (saved days)"), f"{badges.best_streak}")
        r.row(t("مجموع الأيام المحفوظة", "Total saved days"), f"{badges.total_days}")
        for nxt, current in ((badges.next_streak, badges.current_streak), (badges.next_total, badges.total_days)):
            if nxt:
                r.row(t("التالية: ", "Next: ") + r.tr(nxt.name), f"{current} / {nxt.threshold}")

    # Bilan du mois (jours enregistrés), comparé au mois précédent
    if monthly is not None and monthly.current.days_saved:
        cur, prev = monthly.current, monthly.previous
        compared = ""
        if prev.days_saved:
            compared = t(f" (مقارنة بـ{_month(prev, r.lang)})", f" (compared with {_month(prev, r.lang)})")
        r.heading(t(f"حصيلة {_month(cur, r.lang)}", f"{_month(cur, r.lang)} review") + compared)
        r.row(t("الأيام المحفوظة", "Days saved"), f"{cur.days_saved} / {cur.days_elapsed} · {round(100 * cur.rate)}%",
              bold_value=True, value_width=60)
        for col, label in INDICATORS:
            d = monthly.delta(col)
            r.row(t(f"متوسط {label}", f"Average {r.tr(label).lower()}"),
                  f"{cur.averages[col]:.0f}" + (f"  ({d:+.1f})" if d is not None and abs(d) >= 0.05 else ""),
                  value_width=60)
        r.row(t("أطول سلسلة في الشهر", "Longest streak this month"), f"{cur.best_streak}", value_width=60)
        r.row(t("سنن أُنجزت", "Sunnas done"), f"{cur.sunna_done}", value_width=60)
        if monthly.most_improved:
            r.paragraph(t("أكبر تقدّم هذا الشهر: ", "Biggest progress this month: ") + r.tr(monthly.most_improved[1]))

    # Parcours : les 30 jours du calendrier qui finissent le jour du rapport (pas les 30 dernières mesures)
    if trend is not None and not trend.empty:
        end = pd.Timestamp(day)
        recent = trend[(trend.index > end - pd.Timedelta(days=30)) & (trend.index <= end)]
        if not recent.empty:
            r.heading(t("المسار (متوسط 7 أيام، آخر 30 يوماً)", "Progress (7-day average, last 30 days)"))
            r.chart(recent)

    # Plan
    r.heading(t("خطة الإنقاذ", "Rescue plan") + f" ({_strip_emoji(r.tr(scores.diag))})")
    for item in get_resources(scores.diag):
        r.paragraph("• " + _strip_emoji(r.tr(item)))

    # Pied de page
    r.pdf.ln(4)
    r.font(9, color=GREY)
    r.row(t("تاريخ الإنشاء · نسخة المعادلة", "Generated · formula version"),
          f"{(generated or day).isoformat()} · v{FORMULA_VERSION}")
    return bytes(r.pdf.output())


def build_group_report(code, day, summary, days_by_member, leader=None, generated=None, lang="ar"):
    """Rapport PDF d'un groupe pour son responsable : participation et régularité, jamais de scores individuels.

    - `summary` : groups.GroupSummary du groupe ; `days_by_member` : groups.member_days(...) ;
    - `leader` : nom affiché du responsable (facultatif) ; `lang` : « ar » ou « en ».
    """
    from .groups import daily_participation, members_to_encourage, weekly_goal_history

    day = day or date.today()
    r = _Report(lang)
    t = r.t
    r.pdf.set_title(t("تقرير المجموعة — منصة السنن الرقمية", "Group report — Sunan Digital Platform"))

    r.title(t("منصة السُّنَن الرقمية — تقرير المجموعة", "Sunan Digital Platform — Group report"))
    r.row(t("رمز المجموعة", "Group code"), code, bold_value=True, value_width=120)
    if leader:
        r.row(t("المشرف", "Leader"), leader, value_width=120)
    r.row(t("التاريخ", "Date"), day.isoformat(), value_width=120)

    n = len(summary.members)
    r.heading(t("ملخص", "Summary"))
    r.row(t("الأعضاء", "Members"), f"{n}", bold_value=True)
    r.row(t("حاضرون اليوم", "Present today"), f"{summary.active_today} / {n}")
    r.row(t("تراكمية المجموعة", "Group accumulation"), f"{summary.accumulation:g} / 10", bold_value=True)
    r.row(t("تحديات السُّنّة في آخر 7 أيام", "Sunna challenges in the last 7 days"), f"{summary.challenges_7}")
    ch = summary.challenge
    if ch:
        r.row(t(f"هدف الأسبوع ({ch.goal_per_member} أيام لكل عضو)", f"Weekly goal ({ch.goal_per_member} days per member)"),
              f"{ch.done} / {ch.target} · {round(100 * min(ch.progress, 1))}%", bold_value=True)
    if summary.averages:
        for col, label in INDICATORS:
            r.row(t(f"متوسط {label}", f"Average {r.tr(label).lower()}"), f"{summary.averages[col]:.0f} / 100")

    r.heading(t("المشاركة اليومية (آخر 28 يوماً)", "Daily participation (last 28 days)"))
    r.paragraph(t("عدد الأعضاء الذين حفظوا قياسهم كل يوم.", "Number of members who saved their measurement each day."),
                size=10, color=GREY)
    r.bars(daily_participation(days_by_member, day, days=28))

    r.heading(t("هدف المجموعة في الأسابيع الأربعة الأخيرة", "Group goal over the last four weeks"))
    rows = [[f"{(end - timedelta(days=6)).strftime('%d/%m')} – {end.strftime('%d/%m')}",
             f"{round(100 * min(g.progress, 1))}%", f"{g.members_done}/{g.members}",
             t("تحقق", "reached") if g.complete else "—"]
            for end, g in weekly_goal_history(days_by_member, day, weeks=4)]
    r.table([t("الأسبوع", "Week"), t("التقدّم", "Progress"), t("بلغوا الهدف", "Reached the goal"), t("النتيجة", "Result")],
            rows[::-1], [34, 20, 22, 20])

    r.heading(t("انتظام الأعضاء", "Members' regularity"))
    member_rows = [[m["الاسم"], t("نعم", "yes") if m["اليوم"] == "✅" else "—", m["أيام الأسبوع"], m["أيام متتالية"],
                    m["تحديات الأسبوع"]] for _, m in summary.members.iterrows()]
    r.table([t("الاسم", "Name"), t("حفظ اليوم", "Saved today"), t("أيام الأسبوع", "Days this week"),
             t("أيام متتالية", "Days in a row"), t("تحديات الأسبوع", "Weekly challenges")],
            member_rows, [36, 18, 20, 20, 22])

    absent = members_to_encourage(days_by_member, day, min_days=3)
    r.heading(t("أعضاء يحتاجون تشجيعاً", "Members to encourage"))
    if absent:
        for name, since in absent:
            r.row(name, f"{since}", value_width=30)
        r.paragraph(t("(عدد الأيام منذ آخر قياس محفوظ)", "(days since their last saved measurement)"), size=10, color=GREY)
    else:
        r.paragraph(t("كل الأعضاء حفظوا قياسهم خلال الأيام الثلاثة الأخيرة.",
                      "Every member saved their measurement in the last three days."))

    r.pdf.ln(4)
    r.paragraph(t("لا يتضمن هذا التقرير درجات أي عضو: المجموعة للتشجيع لا للمنافسة.",
                  "This report contains no member's scores: the group is for encouragement, not competition."),
                size=10, color=GREY)
    r.font(9, color=GREY)
    r.row(t("تاريخ الإنشاء · نسخة المعادلة", "Generated · formula version"),
          f"{(generated or day).isoformat()} · v{FORMULA_VERSION}")
    return bytes(r.pdf.output())
