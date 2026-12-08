"""Rapport PDF d'une mesure (fonction pure : données en entrée, octets PDF en sortie).

Le texte arabe est mis en forme par HarfBuzz (fpdf2 + uharfbuzz) avec la police Amiri,
incluse dans sunan/fonts (licence SIL OFL). Les nombres sont écrits dans des cellules à part
pour ne pas dépendre de l'algorithme bidi.
"""
from datetime import date
from pathlib import Path

import pandas as pd

from .scoring import (
    DAILY_SUNAN_BY_ID, DAILY_SUNNA_BONUS, FORMULA_VERSION, INDICATOR_NAMES, INDICATORS,
    calculate_time_audit, explain_scores, get_civilization_stage, get_resources,
)

FONT_DIR = Path(__file__).resolve().parent / "fonts"
SERIES_COLORS = [(0x25, 0x7d, 0xe0), (0xf4, 0x72, 0x30), (0x00, 0xb8, 0x94)]  # mêmes couleurs que l'app
GREEN = (0x1e, 0x56, 0x31)
GOLD = (0xc9, 0xa4, 0x4c)
GREY = (0x6b, 0x6b, 0x6b)
TEXT = (0x1a, 0x1a, 0x1a)


def _strip_emoji(text):
    """La police n'a pas d'emoji : on les retire des libellés repris de l'app."""
    return "".join(ch for ch in text if ord(ch) < 0x2190 or 0x0600 <= ord(ch) <= 0x06FF
                   or 0xFB50 <= ord(ch) <= 0xFEFF).strip()


class _Report:
    def __init__(self):
        from fpdf import FPDF

        pdf = FPDF(format="A4")
        pdf.set_margins(18, 16, 18)
        pdf.set_auto_page_break(True, margin=18)
        pdf.add_font("Amiri", "", str(FONT_DIR / "Amiri-Regular.ttf"))
        pdf.add_font("Amiri", "B", str(FONT_DIR / "Amiri-Bold.ttf"))
        pdf.set_title("تقرير منصة السنن الرقمية")
        pdf.add_page()
        self.pdf = pdf
        self._rtl()
        self.width = pdf.w - pdf.l_margin - pdf.r_margin

    def _rtl(self):
        self.pdf.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="ara")

    def ltr_cell(self, w, h, text, align="L", **kwargs):
        """Nombres, dates, fractions : écrits de gauche à droite (« 44 / 100 », « +15.0 »)."""
        self.pdf.set_text_shaping(use_shaping_engine=True, direction="ltr")
        self.pdf.cell(w, h, text, align=align, **kwargs)
        self._rtl()

    def font(self, size=12, bold=False, color=TEXT):
        self.pdf.set_font("Amiri", "B" if bold else "", size)
        self.pdf.set_text_color(*color)

    def heading(self, text):
        pdf = self.pdf
        if pdf.get_y() > pdf.h - 60:
            pdf.add_page()
        pdf.ln(3)
        self.font(15, bold=True, color=GREEN)
        pdf.cell(self.width, 9, text, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*GOLD)
        pdf.set_line_width(0.5)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(2)

    def row(self, label, value, bold_value=False, value_width=40, arabic_value=False):
        """Libellé à droite, valeur à gauche (sens de lecture arabe).

        La valeur est écrite de gauche à droite, sauf si c'est du texte arabe (`arabic_value`).
        """
        pdf = self.pdf
        # Saut de page avant de placer quoi que ce soit : le libellé et la valeur restent ensemble
        if pdf.will_page_break(7):
            pdf.add_page()
        y = pdf.get_y()
        self.font(12)
        pdf.set_xy(pdf.l_margin + value_width, y)
        pdf.cell(self.width - value_width, 7, label, align="R")
        self.font(12, bold=bold_value)
        pdf.set_xy(pdf.l_margin, y)
        if arabic_value:
            pdf.cell(value_width, 7, value, align="L", new_x="LMARGIN", new_y="NEXT")
        else:
            self.ltr_cell(value_width, 7, value, new_x="LMARGIN", new_y="NEXT")

    def paragraph(self, text, size=12, color=TEXT):
        self.font(size, color=color)
        self.pdf.multi_cell(self.width, 7, text, align="R", new_x="LMARGIN", new_y="NEXT")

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
        lx = pdf.w - pdf.r_margin
        for (_, label), color in zip(INDICATORS, SERIES_COLORS):
            self.font(10)
            tw = pdf.get_string_width(label) + 2
            pdf.set_fill_color(*color)
            pdf.rect(lx - 4, pdf.get_y() + 2, 4, 3, style="F")
            pdf.set_xy(lx - 5 - tw, pdf.get_y())
            pdf.cell(tw, 7, label, align="R")
            lx -= tw + 12
        pdf.ln(9)


def build_report(name, day, inputs, scores, accumulation, challenges, trend=None, generated=None, badges=None):
    """Construit le rapport PDF et retourne ses octets.

    - `inputs`, `scores` : la mesure analysée ;
    - `accumulation` : scoring.Accumulation ; `challenges` : défis accomplis sur 7 jours ;
    - `trend` : scoring.daily_trend(...) de l'utilisateur, ou None / vide si pas d'historique ;
    - `badges` : badges.BadgeStatus (jours enregistrés), ou None pour omettre la section.
    """
    day = day or date.today()
    r = _Report()
    pdf = r.pdf

    # En-tête
    r.font(20, bold=True, color=GREEN)
    pdf.cell(r.width, 11, "منصة السُّنَن الرقمية — تقرير القياس", align="R", new_x="LMARGIN", new_y="NEXT")
    r.row("الاسم", name, bold_value=True, value_width=120, arabic_value=True)
    r.row("التاريخ", day.isoformat(), value_width=120)

    # Résultats
    r.heading("نتائج القياس")
    for (_, label), value in zip(INDICATORS, (scores.eff, scores.def_s, scores.coh)):
        r.row(label, f"{value:.0f} / 100", bold_value=True)
    r.row("التشخيص", _strip_emoji(scores.diag), value_width=90, arabic_value=True)
    stage_name, _, _ = get_civilization_stage(scores.eff, scores.def_s, scores.coh)
    r.row("الموقع في الدورة الحضارية", _strip_emoji(stage_name), value_width=90, arabic_value=True)

    lost_h, lost_books, lost_khatm = calculate_time_audit(inputs.d_hours, inputs.p_ratio)
    r.heading("تدقيق الزمن (معادلة بن نبي)")
    r.row("الساعات المهدرة شهرياً", f"{int(lost_h)}")
    r.row("كتب ضائعة", f"{lost_books}")
    r.row("ختمات قرآن ضائعة", f"{lost_khatm}")

    # Détail des scores
    r.heading("لماذا هذه النتيجة؟")
    explanation = explain_scores(inputs)
    for key, label in INDICATOR_NAMES.items():
        r.font(13, bold=True)
        pdf.cell(r.width, 8, label, align="R", new_x="LMARGIN", new_y="NEXT")
        for part, value in explanation[key]:
            if abs(value) >= 0.05:
                r.row(_strip_emoji(part), f"{value:+.1f}", value_width=30)

    # Régularité et sunna du jour
    r.heading("الانتظام")
    r.row("التراكمية", f"{accumulation.score:g} / 10", bold_value=True)
    r.row("أيام متتالية", f"{accumulation.streak}")
    r.row("أيام الحفظ في آخر 7 أيام", f"{accumulation.days_7} / 7")
    r.row("تحديات السُّنّة في آخر 7 أيام", f"{challenges} / 7")
    sunna = DAILY_SUNAN_BY_ID.get(inputs.daily_sunna)
    if sunna:
        done = "أُنجزت" if inputs.daily_done else "لم تُنجز بعد"
        r.paragraph(f"سُنّة اليوم: {_strip_emoji(sunna.text)} — {done} (تقوّي {INDICATOR_NAMES[sunna.indicator]})")
        if inputs.daily_done:
            r.row(f"مكافأة {INDICATOR_NAMES[sunna.indicator]}", f"+{DAILY_SUNNA_BONUS}")

    # Badges d'assiduité (jours enregistrés seulement)
    if badges is not None:
        r.heading("الشارات")
        if badges.earned:
            r.paragraph("المكتسبة: " + "، ".join(b.name for b in badges.earned))
        else:
            r.paragraph("لا شارات بعد: احفظ قياسك ثلاثة أيام متتالية لتنال أولاها.")
        r.row("أطول سلسلة (أيام محفوظة)", f"{badges.best_streak}")
        r.row("مجموع الأيام المحفوظة", f"{badges.total_days}")
        if badges.next_streak:
            r.row(f"التالية: {badges.next_streak.name}", f"{badges.current_streak} / {badges.next_streak.threshold}")
        if badges.next_total:
            r.row(f"التالية: {badges.next_total.name}", f"{badges.total_days} / {badges.next_total.threshold}")

    # Parcours : les 30 jours du calendrier qui finissent le jour du rapport (pas les 30 dernières mesures)
    if trend is not None and not trend.empty:
        end = pd.Timestamp(day)
        recent = trend[(trend.index > end - pd.Timedelta(days=30)) & (trend.index <= end)]
        if not recent.empty:
            r.heading("المسار (متوسط 7 أيام، آخر 30 يوماً)")
            r.chart(recent)

    # Plan
    r.heading(f"خطة الإنقاذ ({_strip_emoji(scores.diag)})")
    for item in get_resources(scores.diag):
        r.paragraph("• " + _strip_emoji(item))

    # Pied de page
    pdf.ln(4)
    generated = generated or day
    r.font(9, color=GREY)
    r.row("تاريخ الإنشاء · نسخة المعادلة", f"{generated.isoformat()} · v{FORMULA_VERSION}")
    return bytes(pdf.output())
