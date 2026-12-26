"""Generate a polished 10-slide Hebrew (RTL) PowerPoint presentation with live Gemini results.

Output: docs/LEG_Israel_Presentation_HE.pptx
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
DOCS_DIR = ROOT / "docs"
OUT_PPTX = DOCS_DIR / "LEG_Israel_Presentation_HE.pptx"

# Color palette
NAVY = RGBColor(15, 23, 42)
BLUE = RGBColor(30, 58, 138)
ACCENT_BLUE = RGBColor(37, 99, 235)
TEAL = RGBColor(5, 150, 105)
CORAL = RGBColor(220, 38, 38)
AMBER = RGBColor(217, 119, 6)
SLATE_BG = RGBColor(248, 250, 252)
WHITE = RGBColor(255, 255, 255)
BORDER = RGBColor(203, 213, 225)
TEXT_DARK = RGBColor(15, 23, 42)
TEXT_MUTED = RGBColor(71, 85, 105)
LIGHT_BLUE_BG = RGBColor(239, 246, 255)
LIGHT_GREEN_BG = RGBColor(236, 253, 245)
LIGHT_AMBER_BG = RGBColor(254, 243, 199)
LIGHT_RED_BG = RGBColor(254, 242, 242)

FONT_HE = "Arial"


def set_rtl(paragraph, align=PP_ALIGN.RIGHT) -> None:
    """Force native RTL direction on a PowerPoint paragraph for clean Hebrew rendering."""
    paragraph.alignment = align
    pPr = paragraph._p.get_or_add_pPr()
    pPr.set("rtl", "1")


def set_table_rtl(table) -> None:
    """Set right-to-left column order on a PowerPoint table."""
    tblPr = table._tbl.tblPr
    tblPr.set("rtl", "1")


def add_bg(slide, color: RGBColor = SLATE_BG) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, title_text: str, subtitle_tag: str, page_num: int) -> None:
    """Top navy header bar with RTL title and slide number."""
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.95))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()

    # Accent stripe
    stripe = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.95), Inches(13.333), Inches(0.06))
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = ACCENT_BLUE
    stripe.line.fill.background()

    # Title (right aligned)
    tb = slide.shapes.add_textbox(Inches(1.6), Inches(0.14), Inches(11.35), Inches(0.70))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    set_rtl(p, PP_ALIGN.RIGHT)
    run = p.add_run()
    run.text = title_text
    run.font.name = FONT_HE
    run.font.size = Pt(24)
    run.font.bold = True
    run.font.color.rgb = WHITE

    # Subtitle tag on top-left
    tb_tag = slide.shapes.add_textbox(Inches(0.35), Inches(0.22), Inches(2.2), Inches(0.5))
    tf_tag = tb_tag.text_frame
    p_tag = tf_tag.paragraphs[0]
    p_tag.alignment = PP_ALIGN.LEFT
    r_tag = p_tag.add_run()
    r_tag.text = subtitle_tag
    r_tag.font.name = FONT_HE
    r_tag.font.size = Pt(11)
    r_tag.font.color.rgb = RGBColor(191, 219, 254)

    # Footer
    ft = slide.shapes.add_textbox(Inches(0.4), Inches(7.12), Inches(12.53), Inches(0.3))
    p_ft = ft.text_frame.paragraphs[0]
    set_rtl(p_ft, PP_ALIGN.RIGHT)
    r_ft = p_ft.add_run()
    r_ft.text = f"LEG-Israel | הנדסת תוכנה 7030910 | ליאון פסטרנק ואדהם חמודה   •   שקף {page_num} / 10"
    r_ft.font.name = FONT_HE
    r_ft.font.size = Pt(9.5)
    r_ft.font.color.rgb = TEXT_MUTED


def add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str | None = None,
    bullets: list[tuple[str, str]] | None = None,
    fill_color: RGBColor = WHITE,
    border_color: RGBColor = BORDER,
    title_color: RGBColor = BLUE,
    font_size: float = 13.0,
) -> None:
    """Rounded card with optional bold title and RTL bullet items (lead, body)."""
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shape.adjustments[0] = 0.04
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.color.rgb = border_color
    shape.line.width = Pt(1.2)

    tb = slide.shapes.add_textbox(
        Inches(left + 0.18), Inches(top + 0.12), Inches(width - 0.36), Inches(height - 0.24)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    first = True

    if title:
        p = tf.paragraphs[0]
        first = False
        set_rtl(p, PP_ALIGN.RIGHT)
        p.space_after = Pt(6)
        r = p.add_run()
        r.text = title
        r.font.name = FONT_HE
        r.font.size = Pt(font_size + 2.5)
        r.font.bold = True
        r.font.color.rgb = title_color

    if bullets:
        for lead, body in bullets:
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            set_rtl(p, PP_ALIGN.RIGHT)
            p.space_after = Pt(5)
            p.line_spacing = 1.18
            if lead:
                r1 = p.add_run()
                r1.text = f"• {lead}: " if body else f"• {lead}"
                r1.font.name = FONT_HE
                r1.font.size = Pt(font_size)
                r1.font.bold = True
                r1.font.color.rgb = TEXT_DARK
            if body:
                r2 = p.add_run()
                r2.text = body if lead else f"• {body}"
                r2.font.name = FONT_HE
                r2.font.size = Pt(font_size)
                r2.font.color.rgb = TEXT_DARK


def add_kpi_card(
    slide, left: float, top: float, width: float, height: float, value: str, label: str, accent: RGBColor
) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shape.adjustments[0] = 0.08
    shape.fill.solid()
    shape.fill.fore_color.rgb = WHITE
    shape.line.color.rgb = accent
    shape.line.width = Pt(2.0)

    tb = slide.shapes.add_textbox(Inches(left + 0.1), Inches(top + 0.12), Inches(width - 0.2), Inches(height - 0.2))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE

    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = value
    r1.font.name = FONT_HE
    r1.font.size = Pt(26)
    r1.font.bold = True
    r1.font.color.rgb = accent

    p2 = tf.add_paragraph()
    set_rtl(p2, PP_ALIGN.CENTER)
    p2.space_before = Pt(3)
    r2 = p2.add_run()
    r2.text = label
    r2.font.name = FONT_HE
    r2.font.size = Pt(12)
    r2.font.bold = True
    r2.font.color.rgb = TEXT_MUTED


def add_image_fit(slide, img_path: Path, left: float, top: float, max_w: float, max_h: float) -> None:
    """Insert image preserving exact aspect ratio, centered inside (left, top, max_w, max_h)."""
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    ratio = w_px / h_px
    box_ratio = max_w / max_h
    if ratio >= box_ratio:
        w = max_w
        h = max_w / ratio
    else:
        h = max_h
        w = max_h * ratio
    x = left + (max_w - w) / 2.0
    y = top + (max_h - h) / 2.0
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def add_styled_table(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: list[str],
    rows: list[list[str]],
    font_size: float = 10.5,
) -> None:
    tbl_shape = slide.shapes.add_table(
        len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height)
    )
    table = tbl_shape.table
    set_table_rtl(table)

    row_h = Inches(height / (len(rows) + 1))
    for r_i in range(len(rows) + 1):
        table.rows[r_i].height = row_h

    for c_idx, h_text in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.margin_top = Inches(0.03)
        cell.margin_bottom = Inches(0.03)
        cell.fill.solid()
        cell.fill.fore_color.rgb = BLUE
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        set_rtl(p, PP_ALIGN.CENTER)
        r = p.add_run()
        r.text = h_text
        r.font.name = FONT_HE
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for r_idx, row_vals in enumerate(rows):
        bg = RGBColor(241, 245, 249) if r_idx % 2 == 1 else WHITE
        for c_idx, val in enumerate(row_vals):
            cell = table.cell(r_idx + 1, c_idx)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            set_rtl(p, PP_ALIGN.CENTER)
            r = p.add_run()
            r.text = str(val)
            r.font.name = FONT_HE
            r.font.size = Pt(font_size - 0.5)
            if c_idx == 0:
                r.font.bold = True
            r.font.color.rgb = TEXT_DARK


def add_notes(slide, text: str) -> None:
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text


def main() -> None:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.publication import require_live_template
    require_live_template(RESULTS_DIR)
    df_sum = pd.read_csv(RESULTS_DIR / "experiment_summary.csv")
    meta = json.loads((RESULTS_DIR / "experiment_config.json").read_text(encoding="utf-8"))

    def get_row(exp_group: str, method: str, budget: int = 15, radius: float = 15.0, alpha: float | None = None):
        q = df_sum[
            (df_sum["exp_group"] == exp_group)
            & (df_sum["method"] == method)
            & (df_sum["budget"] == budget)
            & (df_sum["radius_km"] == radius)
        ]
        if alpha is not None:
            q = q[q["alpha"] == alpha]
        return q.iloc[0]

    r_ilp = get_row("exp1_feedback", "Exact-ILP")
    r_gr = get_row("exp1_feedback", "Greedy")
    r_eq = get_row("exp1_feedback", "Equity-ILP")
    r_lq = get_row("exp1_feedback", "LEG-Quantitative", alpha=0.0)
    r_lv0 = get_row("exp1_feedback", "LEG-Verbal", alpha=0.0)
    r_lv05 = get_row("exp2_alpha", "LEG-Verbal", alpha=0.5)
    r_lv075 = get_row("exp2_alpha", "LEG-Verbal", alpha=0.75)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Title Slide (Leon)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    add_bg(s1, NAVY)

    # Decorative accent strip on the right
    side = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(12.95), Inches(0), Inches(0.383), Inches(7.5))
    side.fill.solid()
    side.fill.fore_color.rgb = ACCENT_BLUE
    side.line.fill.background()

    # Course badge
    badge = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.75), Inches(0.75), Inches(4.70), Inches(0.48))
    badge.fill.solid()
    badge.fill.fore_color.rgb = BLUE
    badge.line.color.rgb = ACCENT_BLUE
    p_b = badge.text_frame.paragraphs[0]
    set_rtl(p_b, PP_ALIGN.CENTER)
    rb = p_b.add_run()
    rb.text = "קורס הנדסת תוכנה (7030910) • סמסטר א׳ תשפ״ז"
    rb.font.name = FONT_HE
    rb.font.size = Pt(12)
    rb.font.bold = True
    rb.font.color.rgb = RGBColor(191, 219, 254)

    # Main Title
    tb_t = s1.shapes.add_textbox(Inches(0.9), Inches(1.65), Inches(11.55), Inches(2.0))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    pt1 = tf_t.paragraphs[0]
    set_rtl(pt1, PP_ALIGN.RIGHT)
    rt1 = pt1.add_run()
    rt1.text = "LEG-Israel: שילוב ידע מומחים באמצעות LLM באופטימיזציית מיקום תחנות חירום רפואיות"
    rt1.font.name = FONT_HE
    rt1.font.size = Pt(34)
    rt1.font.bold = True
    rt1.font.color.rgb = WHITE

    pt2 = tf_t.add_paragraph()
    set_rtl(pt2, PP_ALIGN.RIGHT)
    pt2.space_before = Pt(14)
    rt2 = pt2.add_run()
    rt2.text = "מימוש, התאמה והערכה ניסויית על 1,082 יישובים אמיתיים בישראל (10.41 מיליון תושבים)"
    rt2.font.name = FONT_HE
    rt2.font.size = Pt(18)
    rt2.font.color.rgb = RGBColor(148, 163, 184)

    # Reference paper box
    ref_box = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(4.2), Inches(11.55), Inches(1.1))
    ref_box.fill.solid()
    ref_box.fill.fore_color.rgb = RGBColor(30, 41, 59)
    ref_box.line.color.rgb = RGBColor(51, 65, 85)
    p_ref = ref_box.text_frame.paragraphs[0]
    set_rtl(p_ref, PP_ALIGN.RIGHT)
    r_ref1 = p_ref.add_run()
    r_ref1.text = "מבוסס על המאמר (AIFQ1928, AAMAS 2026):\n"
    r_ref1.font.name = FONT_HE
    r_ref1.font.size = Pt(12)
    r_ref1.font.bold = True
    r_ref1.font.color.rgb = RGBColor(96, 165, 250)
    r_ref2 = p_ref.add_run()
    r_ref2.text = "Trabelsi, Xiong, Getnet, Verguet & Tambe — Health Facility Location in Ethiopia: Leveraging LLMs to Integrate Expert Knowledge into Algorithmic Planning"
    r_ref2.font.name = FONT_HE
    r_ref2.font.size = Pt(12.5)
    r_ref2.font.color.rgb = RGBColor(226, 232, 240)

    # Team names
    tb_team = s1.shapes.add_textbox(Inches(0.9), Inches(5.75), Inches(11.55), Inches(1.1))
    tf_tm = tb_team.text_frame
    p_tm1 = tf_tm.paragraphs[0]
    set_rtl(p_tm1, PP_ALIGN.RIGHT)
    rtm1 = p_tm1.add_run()
    rtm1.text = "מגישים:  Leon Pasternak (314789348)   |   Adham Hamoudy (214225187)"
    rtm1.font.name = FONT_HE
    rtm1.font.size = Pt(18)
    rtm1.font.bold = True
    rtm1.font.color.rgb = WHITE

    p_tm2 = tf_tm.add_paragraph()
    set_rtl(p_tm2, PP_ALIGN.RIGHT)
    p_tm2.space_before = Pt(6)
    rtm2 = p_tm2.add_run()
    rtm2.text = f"מנוע LLM חי בניסויים: Google Gemini ({meta.get('gemini_model', 'gemini-3.5-flash-lite')})  •  90 ריצות חיות  •  100% אימות אילוצים"
    rtm2.font.name = FONT_HE
    rtm2.font.size = Pt(12.5)
    rtm2.font.color.rgb = RGBColor(52, 211, 153)

    add_notes(s1, "דובר: ליאון (~45 שניות). פתיחה: מציגים את הבעיה — בחירת מיקומים לתחנות חירום/מד\"א בישראל תוך שילוב בין אופטימיזציה מתמטית לבין עצות מומחים בשפה טבעית, על בסיס מאמר AAMAS 2026 (AIFQ1928).")

    # =========================================================================
    # SLIDE 2: Problem & Paper Core Idea (LEG + Theorem 4.1) (Leon)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_bg(s2)
    add_header(s2, "הבעיה המעשית והרעיון המרכזי במאמר (LEG)", "1. Problem & Paper", 2)

    add_card(
        s2, 6.85, 1.25, 6.05, 2.75,
        title="הפער בין אופטימיזציה קלאסית לידע מומחים",
        bullets=[
            ("מטרה כמותית f(S)", "הקצאת תקציב b תחנות למקסום כיסוי אוכלוסייה — פתירה ע\"י Greedy או ILP."),
            ("מטרה איכותנית g(S)", "הנחיות מדיניות בשפה טבעית (שוויון פריפריה, קשישים, סתירות בין מומחים) שקשה לקודד למשקלים קבועים."),
            ("הבעיה ב־LLM לבד", "מודל שפה מבין עצות מילוליות אך חסר ערבויות מתמטיות לכיסוי ויציבות."),
        ],
        fill_color=WHITE, border_color=ACCENT_BLUE, font_size=13.0,
    )

    add_card(
        s2, 0.45, 1.25, 6.15, 2.75,
        title="הפתרון במאמר: ערבות מתמטית (משפט 4.1)",
        bullets=[
            ("פרמטרי שליטה α, β ∈ [0,1]", "קובעים את הטרייד־אוף בין כיסוי מובטח לבין גמישות ל־LLM."),
            ("חסם תיאורטי מובטח", "f(S) ≥ (1 − e^(−α·β)) · f(OPT_b) בכל איטרציה!"),
            ("משמעות מעשית", "עבור α=0.5, β=1.0 מובטחים לפחות 39.3% מ־OPT תיאורטית (ובפועל >95% בישראל!), תוך יישור מלא לעצות."),
        ],
        fill_color=LIGHT_BLUE_BG, border_color=ACCENT_BLUE, title_color=BLUE, font_size=13.0,
    )

    # 5-step pipeline visual strip
    steps_data = [
        ("שלב 1", "אתחול Greedy", "הקצאה ראשונית S0\nוחילוץ חלוקה h(S0)", BLUE),
        ("שלב 2", "הצעת LLM", "וקטור תקציב למחוזות d\n(עד 2 שינויים לאיטרציה)", ACCENT_BLUE),
        ("שלב 3", "GuidedGreedy", "אלגוריתם 2: בחירת יישובים\nתחת חסם α–β", TEAL),
        ("שלב 4", "משוב מילולי", "חישוב Δf, Δh והפקת\nשיקוף מילולי מה־LLM", AMBER),
        ("שלב 5", "עדכון פרומפט", "P_Edit ← P_Edit + Feedback\nוחזרה ללולאה", CORAL),
    ]
    # Right to left layout!
    start_x = 10.48
    step_w = 2.40
    gap = 0.14
    for idx, (num, st_title, st_desc, col) in enumerate(steps_data):
        x = start_x - idx * (step_w + gap)
        box = s2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(4.35), Inches(step_w), Inches(2.45))
        box.adjustments[0] = 0.06
        box.fill.solid()
        box.fill.fore_color.rgb = WHITE
        box.line.color.rgb = col
        box.line.width = Pt(2.0)

        hdr = s2.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(4.35), Inches(step_w), Inches(0.45))
        hdr.fill.solid()
        hdr.fill.fore_color.rgb = col
        hdr.line.fill.background()
        ph = hdr.text_frame.paragraphs[0]
        set_rtl(ph, PP_ALIGN.CENTER)
        rh = ph.add_run()
        rh.text = f"{num}: {st_title}"
        rh.font.name = FONT_HE
        rh.font.size = Pt(12.5)
        rh.font.bold = True
        rh.font.color.rgb = WHITE

        tb = s2.shapes.add_textbox(Inches(x + 0.1), Inches(4.92), Inches(step_w - 0.2), Inches(1.75))
        tf = tb.text_frame
        tf.word_wrap = True
        pb = tf.paragraphs[0]
        set_rtl(pb, PP_ALIGN.CENTER)
        rb = pb.add_run()
        rb.text = st_desc
        rb.font.name = FONT_HE
        rb.font.size = Pt(12)
        rb.font.color.rgb = TEXT_DARK

    add_notes(s2, "דובר: ליאון (~1 דקה). להסביר את הלולאה מימין לשמאל: מתחילים מ־Greedy, מעבירים ל־LLM עם עצות המומחים, GuidedGreedy שומר על משפט 4.1, מחזירים משוב Δf ו־Δh ומעדכנים את הפרומפט.")

    # =========================================================================
    # SLIDE 3: Real Israel Dataset & Explicit Model (Leon)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_bg(s3)
    add_header(s3, "דאטסט אמיתי ומקורי מישראל + הגדרת המודל", "2. Dataset & Model", 3)

    add_kpi_card(s3, 9.85, 1.22, 3.05, 1.25, "1,082", "יישובים אמיתיים מ־data.gov.il", ACCENT_BLUE)
    add_kpi_card(s3, 6.60, 1.22, 3.05, 1.25, "10.41M", "תושבים (כולל 1.58M גילאי 65+)", TEAL)
    add_kpi_card(s3, 3.35, 1.22, 3.05, 1.25, "7 מחוזות", "מרכז, ת\"א, צפון, דרום, י-ם, חיפה, יו\"ש", AMBER)
    add_kpi_card(s3, 0.45, 1.22, 2.70, 1.25, "10 עצות", "מ־4 בעלי עניין עם מתחים מכוונים", CORAL)

    add_card(
        s3, 6.75, 2.72, 6.15, 4.15,
        title="הגדרת המודל הפורמלית (קלט, פלט ואילוצים)",
        bullets=[
            ("מקורות הנתונים", "רשות האוכלוסין וההגירה (data.gov.il — אוכלוסייה לפי גילאים + רשימת יישובים ונפות) משולב עם קואורדינטות GeoNames."),
            ("קלט והחלטה", "בחירת תת־קבוצה S ⊆ V בגודל |S| = b תחנות חירום/מד\"א, וכיסוי כל יישוב בטווח Haversine של R ק\"מ."),
            ("אילוצים קשיחים (נבדקים בכל הרצה)", "אי־חריגה מתקציב b, אי־כפילות, כיבוד קיבולת מחוז, הגבלת ≤2 העברות לאיטרציה, ועמידה במשפט 4.1."),
            ("מדדי הצלחה", "(1) כיסוי אוכלוסייה f(S) בתושבים ו־%, (2) התאמה לעצות g_eval ∈ [0,1], (3) מדד אי־שוויון Gini, (4) זמן ריצה (שניות)."),
        ],
        font_size=12.5,
    )

    add_card(
        s3, 0.45, 2.72, 6.05, 4.15,
        title="דוגמאות מתוך 10 עצות המומחים (העדפות רכות)",
        bullets=[
            ("שוויון פריפריה (A1–A3)", "לפחות 45% מהתחנות לצפון+דרום; לכל היותר 30% לת\"א+מרכז; לפחות תחנה אחת בכל אחד מ־7 המחוזות."),
            ("גריאטריה ודמוגרפיה (A4–A5)", "פרופורציה להתפלגות בני 65+; לפחות 2 תחנות במחוז חיפה (17.6% קשישים וטופוגרפיה הררית)."),
            ("מוכנות חירום וגבולות (A6–A8)", "בדרום לפחות 2 תחנות יותר מת\"א; לפחות 3 בצפון (398 יישובים); לפחות 2 בירושלים."),
            ("איזון תפעולי — מתח מכוון (A9–A10)", "פער מקסימלי ≤4 בין מחוזות ולפחות 2 תחנות במרכז (2.59M תושבים) — יוצר קונפליקט אמיתי מול עצות הפריפריה!"),
        ],
        fill_color=LIGHT_GREEN_BG, border_color=TEAL, title_color=TEAL, font_size=12.5,
    )

    add_notes(s3, "דובר: ליאון (~1 דקה). להדגיש שבחרנו דאטסט אמיתי ומקורי לחלוטין מישראל (לא הדאטה של המאמר ולא סינתטי!), הכולל גילאי 65+ שמאפשרים עצות מומחים מבוססות דמוגרפיה אמיתית.")

    # =========================================================================
    # SLIDE 4: Software Architecture & Baselines (Leon)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_bg(s4)
    add_header(s4, "ארכיטקטורת התוכנה והחלופות להשוואה", "3. Architecture & Baselines", 4)

    add_image_fit(s4, DOCS_DIR / "component_diagram.png", 0.45, 1.15, 12.43, 3.65)

    add_card(
        s4, 0.45, 4.92, 12.43, 2.02,
        title="5 השיטות שנבדקו בהשוואה הוגנת (על אותם קלטים, אילוצים ומדדים בדיוק)",
        bullets=[
            ("Exact-ILP (HiGHS MILP)", "תוכנית לינארית בשלמים המחשבת את האופטימום האמיתי OPT_b (בסיס לאימות משפט 4.1)."),
            ("Greedy (Nemhauser et al.)  |  Equity-ILP (חלופה מקורית)", "חמדן קלאסי לכיסוי בלבד  |  תוכנית לינארית רב־מטרתית משוקללת (משקל 3× לקשישים, 2× לפריפריה, ואילוץ ≥1 למחוז)."),
            ("LEG-Verbal  |  LEG-Quantitative (אבלציה)", "המימוש המלא של אלגוריתמים 1–2 מול גרסה עם משוב מספרי בלבד (ללא קריאת שיקוף מילולי ל־LLM)."),
        ],
        fill_color=WHITE, border_color=ACCENT_BLUE, font_size=12.0,
    )

    add_notes(s4, "דובר: ליאון (~1 דקה). להסביר את ההפרדה המודולרית בין טעינת הנתונים, הפותרים, מאמת האילוצים והניסויים. להדגיש את Equity-ILP כחלופה לינארית חזקה ומקורית שמאפשרת השוואה אמיתית מול LEG.")

    # =========================================================================
    # SLIDE 5: Toy Example & Validation Tests (Leon)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_bg(s5)
    add_header(s5, "דוגמת קלט־פלט ידנית ובדיקות תקינות", "4. Verification & Tests", 5)

    add_card(
        s5, 0.45, 1.12, 12.43, 0.96,
        title="דוגמת קלט קטנה שאומתה ידנית (scripts/run_toy_example.py — מקבילה ל־Figure 4 במאמר)",
        bullets=[
            ("קלט", "2 מחוזות, 4 יישובים — צפון: (אוכלוסייה 40, 70), מרכז: (אוכלוסייה 50, 100); תקציב b=2; עצה: \"מקמו לפחות 2 תחנות במחוז הצפון\"."),
        ],
        fill_color=LIGHT_BLUE_BG, border_color=ACCENT_BLUE, font_size=11.5,
    )

    add_styled_table(
        s5, 0.45, 2.18, 12.43, 2.75,
        headers=["שיטה / פרמטרים", "תאים שנבחרו", "הקצאה למחוזות h(S)", "כיסוי f(S)", "חסם משפט 4.1", "התאמה g_eval", "תוצאה מול ידני"],
        rows=[
            ["Exact-ILP (OPT_2)", "[1, 3]", "{מרכז: 1, צפון: 1}", "170", "—", "0.50", "✓ זהה במדויק"],
            ["Greedy (α=1, β=1)", "[3, 1]", "{מרכז: 1, צפון: 1}", "170", "107.5", "0.50", "✓ זהה במדויק"],
            ["GuidedGreedy (α=0, β=1)", "[1, 0]", "{מרכז: 0, צפון: 2}", "110", "0.0", "1.00", "✓ זהה במדויק"],
            ["GuidedGreedy (α=0.5, β=1)", "[3, 1]", "{מרכז: 1, צפון: 1}", "170", "66.9", "0.50", "✓ זהה במדויק"],
            ["GuidedGreedy (α=0.5, β=0.6)", "[1, 0]", "{מרכז: 0, צפון: 2}", "110", "44.1", "1.00", "✓ זהה במדויק"],
            ["שחזור Table 1 מהמאמר", "[3, 0, 1]", "{T1: 2, T2: 1}", "18", "2.6", "—", "✓ זהה למאמר"],
        ],
        font_size=9.5,
    )

    add_card(
        s5, 6.75, 5.22, 6.13, 1.75,
        title="חבילת בדיקות אוטומטית (pytest — 10/10 PASSED)",
        bullets=[
            ("אימות אילוצים ומשפט 4.1", "בדיקה אוטומטית בכל ניסוי + בדיקה שזיוף פלט (כפילות / חריגת תקציב) נחשף ומדווח מפורשות."),
            ("דיוק תיאורטי", "0 כשלי אימות בכל 90 ריצות ה־Gemini החיות על כל 1,082 היישובים."),
        ],
        fill_color=LIGHT_GREEN_BG, border_color=TEAL, title_color=TEAL, font_size=11.5,
    )

    add_card(
        s5, 0.45, 5.22, 6.05, 1.75,
        title="מקרי קצה שנבדקו (tests/test_edge_cases.py)",
        bullets=[
            ("קלטים קיצוניים", "קלט ריק (V=∅), תקציב אפס (b=0), תקציב גדול ממספר היישובים (b>|V|)."),
            ("עצות סותרות ופלט LLM שגוי", "עצות סותרות ישירות (צפון≥2 וגם צפון≤0) + שכבת תיקון (repair) שמתקנת סכום שגוי ומגבילה ≤2 שינויים."),
        ],
        fill_color=LIGHT_AMBER_BG, border_color=AMBER, title_color=AMBER, font_size=11.5,
    )

    add_notes(s5, "דובר: ליאון (~1 דקה — מעביר את השרביט לאדהם). להראות איך בדקנו את האלגוריתם ידנית על 4 יישובים, שחזרנו בדיוק את Table 1 מהמאמר, ובנינו 10 בדיקות אוטומטיות כולל מקרי קצה.")

    # =========================================================================
    # SLIDE 6: Experiment 1 — Live Gemini Verbal vs Quantitative (Adham)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_bg(s6)
    add_header(s6, "ניסוי 1: השוואת שיטות ומשוב מילולי מול כמותי (Gemini חי)", "5. Exp 1: Verbal vs Quant", 6)

    # Left side: Figure 1
    add_image_fit(s6, RESULTS_DIR / "fig1_verbal_vs_quantitative.png", 0.35, 1.15, 7.15, 5.75)

    # Right side: Compact summary table + key finding
    add_styled_table(
        s6, 7.65, 1.22, 5.30, 3.05,
        headers=["שיטה (b=15, R=15)", "כיסוי %", "התאמה g", "Gini", "זמן"],
        rows=[
            ["Exact-ILP", f"{r_ilp['coverage_pct_mean']:.1f}%", f"{r_ilp['alignment_mean']:.3f}", f"{r_ilp['gini_mean']:.3f}", f"{r_ilp['runtime_mean_sec']:.2f}s"],
            ["Greedy", f"{r_gr['coverage_pct_mean']:.1f}%", f"{r_gr['alignment_mean']:.3f}", f"{r_gr['gini_mean']:.3f}", f"{r_gr['runtime_mean_sec']:.3f}s"],
            ["Equity-ILP", f"{r_eq['coverage_pct_mean']:.1f}%", f"{r_eq['alignment_mean']:.3f}", f"{r_eq['gini_mean']:.3f}", f"{r_eq['runtime_mean_sec']:.2f}s"],
            ["LEG-Quant (α=0)", f"{r_lq['coverage_pct_mean']:.1f}%", f"{r_lq['alignment_mean']:.3f}", f"{r_lq['gini_mean']:.3f}", f"{r_lq['runtime_mean_sec']:.1f}s"],
            ["LEG-Verbal (α=0)", f"{r_lv0['coverage_pct_mean']:.1f}%", f"{r_lv0['alignment_mean']:.3f}", f"{r_lv0['gini_mean']:.3f}", f"{r_lv0['runtime_mean_sec']:.1f}s"],
            ["LEG-Verbal (α=0.5)", f"{r_lv05['coverage_pct_mean']:.1f}%", f"{r_lv05['alignment_mean']:.3f}", f"{r_lv05['gini_mean']:.3f}", f"{r_lv05['runtime_mean_sec']:.1f}s"],
        ],
        font_size=9.8,
    )

    add_card(
        s6, 7.65, 4.45, 5.30, 2.48,
        title="ממצא מפתיע #1 (שונה מהמאמר!)",
        bullets=[
            ("קפיצה מיידית בהתאמה", "תוך 5 איטרציות Gemini מעלה את ההתאמה מ־0.879 ל־0.944–0.952 תוך שמירה על >98.4% מ־OPT."),
            ("משוב כמותי השתווה למילולי", "ב־gemini-3.5-flash-lite על 10 עצות מוגדרות, LEG-Quant השיג 0.947 מול 0.944 ב־LEG-Verbal — בחצי ממספר קריאות ה־API!"),
        ],
        fill_color=LIGHT_AMBER_BG, border_color=AMBER, title_color=AMBER, font_size=11.5,
    )

    add_notes(s6, "דובר: אדהם (~1 דקה). להדגיש שכל התוצאות כאן הן ריצות חיות אמיתיות על gemini-3.5-flash-lite עם 10 זרעים עצמאיים! להסביר את הממצא המפתיע: במודל חזק ועדכני עם 10 כללים ברורים, גם המשוב המספרי מספיק ל־LLM כדי לזהות איזה מחוז חסר, וכך חוסכים 50% מהעלות וזמן הריצה.")

    # =========================================================================
    # SLIDE 7: Experiment 2 — Alpha Trade-Off & Theorem 4.1 (Adham)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_bg(s7)
    add_header(s7, "ניסוי 2: שליטה בטרייד־אוף (α) ואימות משפט 4.1", "6. Exp 2: Alpha Sweep", 7)

    add_image_fit(s7, RESULTS_DIR / "fig2_alpha_tradeoff.png", 0.45, 1.12, 12.43, 4.05)

    add_card(
        s7, 0.45, 5.25, 12.43, 1.72,
        title="תובנות עיקריות מסריקת α ∈ {0.0, 0.25, 0.5, 0.75, 1.0} (10 זרעים לכל ערך, β=1.0)",
        bullets=[
            ("אימות מלא של משפט 4.1", "כל ריצה חיה נמצאת בפער גדול מעל הקו האדום (1 − e^(−α))·OPT — שמירה על 98.2%–99.4% מהכיסוי האופטימלי!"),
            ("ממצא מפתיע #2 — אפקט העוגן ב־α=0.5–0.75", f"ההתאמה עלתה מ־{r_lv0['alignment_mean']:.3f} (α=0) לשיא של {r_lv075['alignment_mean']:.3f} ± {r_lv075['alignment_std']:.3f} (α=0.75) עם השונות הנמוכה ביותר ו־Gini=0.047, לפני צניחה חדה ל־0.879 ב־α=1.0."),
        ],
        fill_color=LIGHT_BLUE_BG, border_color=ACCENT_BLUE, font_size=12.0,
    )

    add_notes(s7, "דובר: אדהם (~1 דקה). זה הגרף המרכזי! להסביר למה α=0.75 השיג התאמה גבוהה יותר מ־α=0: בגאוגרפיה של ישראל, 11–12 הבחירות החמדניות הראשונות כבר מכסות את המוקדים הגדולים ומשמשות עוגן יציב, בעוד 3–4 התחנות הנותרות מספיקות ל־Gemini לסגור את פערי הפריפריה.")

    # =========================================================================
    # SLIDE 8: Experiments 3 & 4 — Budget & Radius Sensitivity (Adham)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_bg(s8)
    add_header(s8, "ניסויים 3–4: רגישות לתקציב (b) ולרדיוס הכיסוי (R)", "7. Exp 3 & 4: Budget & Radius", 8)

    add_image_fit(s8, RESULTS_DIR / "fig3_budget_and_radius_comparison.png", 0.35, 1.15, 12.63, 3.85)

    add_card(
        s8, 6.75, 5.10, 6.15, 1.88,
        title="מתי LEG מנצח בגדול? (R=25 ק\"מ ו־b=15, 20)",
        bullets=[
            ("רדיוס גדול R=25 ק\"מ", "ההתאמה של Exact-ILP קורסת ל־0.727 (Equity-ILP: 0.795), בעוד LEG-Verbal שומרת על 0.951 התאמה ועדיין מכסה 99.2% מאוכלוסיית ישראל!"),
            ("תקציבים בינוניים וגדולים", "ב־b=15 ו־b=20, LEG-Verbal מנצחת כל חלופה בהתאמה (0.952 ו־0.934) עם >98.4% מ־OPT."),
        ],
        fill_color=LIGHT_GREEN_BG, border_color=TEAL, title_color=TEAL, font_size=11.5,
    )

    add_card(
        s8, 0.45, 5.10, 6.05, 1.88,
        title="מתי חלופה פשוטה עדיפה? (b=10 צפוף)",
        bullets=[
            ("צוואר בקבוק בתקציב צפוף b=10", "אי־אפשר לקיים בו־זמנית את כל 10 המכסות, וב־α=0.5 נשארים ל־LLM רק 5 מקומות גמישים — לכן Exact-ILP (0.892) עקף את LEG-Verbal (0.849)."),
            ("מסקנה הנדסית", "בתקציב צפוף מומלץ להקטין α או להשתמש ב־Greedy/ILP מהיר."),
        ],
        fill_color=LIGHT_RED_BG, border_color=CORAL, title_color=CORAL, font_size=11.5,
    )

    add_notes(s8, "דובר: אדהם (~1 דקה). להדגיש ניתוח מאוזן והוגן (כמו שהמרצה מבקש): מראים גם איפה LEG מנצח בפער אדיר (R=25 ק\"מ: +0.224 בהתאמה בפחות מ־0.8% מחיר בכיסוי) וגם איפה Exact-ILP עדיף (b=10 צפוף).")

    # =========================================================================
    # SLIDE 9: Spatial Map & Live Interactive Demo (Adham)
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_bg(s9)
    add_header(s9, "ניתוח מרחבי בישראל והדגמת המפה האינטראקטיבית", "8. Spatial Analysis & Demo", 9)

    add_image_fit(s9, RESULTS_DIR / "fig4_spatial_and_district_comparison.png", 0.45, 1.12, 12.43, 4.35)

    add_card(
        s9, 0.45, 5.55, 12.43, 1.42,
        title="הדגמה חיה בדפדפן: results/israel_allocation_map.html (Folium + OpenStreetMap)",
        bullets=[
            ("השוואה ויזואלית ברורה", "ניתן להדליק ולכבות שכבות של Exact-ILP, Greedy, Equity-ILP ו־LEG-Verbal (α=0.0, 0.5) ולראות כיצד LEG מרחיבה כיסוי לירושלים, יו\"ש, גליל ונגב מבלי לוותר על מוקדי האוכלוסייה המרכזיים."),
        ],
        fill_color=LIGHT_BLUE_BG, border_color=ACCENT_BLUE, font_size=12.0,
    )

    add_notes(s9, "דובר: אדהם (~45 שניות). בנקודה הזו עוברים ל־20 שניות לדפדפן ופותחים את results/israel_allocation_map.html כדי להראות למרצה ולכיתה את השכבות השונות ואת עיגולי רדיוס הכיסוי על מפת ישראל!")

    # =========================================================================
    # SLIDE 10: Limitations, Conclusions & Teamwork (Both)
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_bg(s10)
    add_header(s10, "מגבלות, מסקנות וחלוקת עבודה", "9. Conclusions & Q&A", 10)

    add_card(
        s10, 6.75, 1.25, 6.15, 3.25,
        title="מגבלות המערכת",
        bullets=[
            ("זמן ריצה ועלות API", "ריצת Gemini חיה אורכת ~57–114 שניות (כולל הגבלת קצב Free Tier של 500 בקשות/יום) לעומת 0.009 שניות ב־Greedy ו־1.56 שניות ב־Exact-ILP."),
            ("מרחק אווירי מול זמן נסיעה אמיתי", "רדיוס Haversine אינו משקלל פקקים, כבישים וטופוגרפיה הררית (בניגוד למפת חיכוך נסיעה)."),
            ("פונקציית פרוקסי g_eval", "הערכה כמותית של עצות מילוליות דורשת קידוד כללי ניקוד מפורשים; בפריסה אמיתית נדרש סבב משוב אנושי."),
        ],
        fill_color=LIGHT_RED_BG, border_color=CORAL, title_color=CORAL, font_size=12.2,
    )

    add_card(
        s10, 0.45, 1.25, 6.05, 3.25,
        title="מסקנות עיקריות",
        bullets=[
            ("גישור מוצלח בין תיאוריה לשפה", "LEG משלבת בהצלחה עצות מומחים סותרות על נתוני אמת בישראל תוך עמידה ב־100% בערבות משפט 4.1."),
            ("אין מנצח יחיד בכל מצב", "לכיסוי טהור מהיר — Greedy; למשקלים לינאריים ברורים — Equity-ILP; למדיניות מילולית מורכבת ורדיוסים רחבים — LEG."),
            ("שמירה על שקיפות ושחזור מלא", "כל 90 הריצות, זרעי האקראיות, הקוד והבדיקות מתועדים וניתנים לשחזור בפקודה אחת."),
        ],
        fill_color=LIGHT_GREEN_BG, border_color=TEAL, title_color=TEAL, font_size=12.2,
    )

    add_card(
        s10, 0.45, 4.72, 12.43, 2.20,
        title="חלוקת עבודה ושימוש בכלי AI",
        bullets=[
            ("Leon Pasternak (314789348)", "צינור הורדת נתוני האמת (data.gov.il + GeoNames), גרף כיסוי גאוגרפי, חלופות Exact-ILP ו־Equity-ILP, בדיקות pytest ומפה אינטראקטיבית."),
            ("Adham Hamoudy (214225187)", "מימוש ליבת LEG (Greedy, GuidedGreedy, לקוח Gemini + Checkpointing), מנוע הניסויים (3×3), גרפים, כתיבת הדוח והמצגת."),
            ("גילוי נאות על AI", "כלי AI (Antigravity / Gemini) שימשו לסיוע בתכנון, קידוד, בדיקות ועריכה, בנוסף להיות Gemini רכיב אלגוריתמי ב־LEG; כל הקוד והתוצאות אומתו ידנית ואוטומטית. תודה רבה — נשמח לשאלות!"),
        ],
        fill_color=WHITE, border_color=BLUE, title_color=BLUE, font_size=11.8,
    )

    add_notes(s10, "דוברים: אדהם + ליאון (~45 שניות). לסכם 3 מגבלות אמיתיות, 3 מסקנות ברורות, לציין את חלוקת העבודה ושני חברי הצוות מוכנים לשאלות על כל רכיב במערכת.")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"Saved Hebrew RTL presentation: {OUT_PPTX} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
