"""Build the Hebrew slides final/presentation.pptx from final/results/ with the installed packages only.

    python scripts/build_presentation.py

Every number of the final run comes from final/results/. Text, shapes and the graph can be edited in PowerPoint.
The speaker notes are part of the file: Leon presents slides 1-4 and Adham slides 5-9.
"""

from __future__ import annotations

import csv
import datetime
import io
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from lxml import etree
from pptx import Presentation
from pptx.chart.data import XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
RESULTS, OUTPUT = ROOT/"final/results", ROOT/"final/presentation.pptx"

FONT = "Arial"
NAVY, INK, MUTED, PALE, WHITE = "1F3A5F", "191919", "4B5563", "EEF3F9", "FFFFFF"
BLUE, ORANGE, GREEN, GREY, AMBER = "257DE0", "C2410C", "00805F", "5B6470", "B45309"
SMALL, BODY, BIG, TITLE = 20, 24, 32, 38  # Points. Nothing on a slide is smaller than SMALL.
RIGHT, CENTER, LEFT = PP_ALIGN.RIGHT, PP_ALIGN.CENTER, PP_ALIGN.LEFT

# One sentence of the model, from the feedback of iteration 1 in the run journal. It is shortened, not changed.
QUOTE = "move 1 facility back from Haifa to the North district"

# Planned speaking time in seconds.
SECONDS = [30, 60, 80, 70, 50, 50, 60, 50, 30]
SPEAKERS = ["ליאון"]*4 + ["אדהם"]*5


def load_numbers(folder=RESULTS):
    """Read the numbers and stop if the results no longer support the sentences on the slides."""
    with open(folder/"experiment_summary.csv", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    def pick(method, budget=15, alpha=None):
        found = {(r["coverage_mean"], r["coverage_pct_mean"], r["coverage_pct_std"], r["alignment_mean"], r["alignment_std"])
                 for r in rows if r["method"] == method and int(r["budget"]) == budget and float(r["radius_km"]) == 15
                 and (alpha is None or float(r["alpha"]) == alpha)}
        if len(found) != 1:
            raise SystemExit(f"ERROR: expected one result for {method}, {budget} stations, found {len(found)}.")
        people, share, share_sd, score, score_sd = (float(v) if v else 0. for v in found.pop())
        return dict(people=people, share=share, share_sd=share_sd, score=score, score_sd=score_sd)
    points = {"Exact-ILP": pick("Exact-ILP"), "Greedy": pick("Greedy"), "Equity-ILP": pick("Equity-ILP"),
              "LEG-Verbal": pick("LEG-Verbal", alpha=.5), "LEG-Verbal, alpha 0": pick("LEG-Verbal", alpha=0.),
              "LEG-Quantitative": pick("LEG-Quantitative", alpha=0.)}
    for budget in (15, 20):
        leg = pick("LEG-Verbal", budget, .5)["score"]
        if any(pick(m, budget)["score"] >= leg for m in ("Exact-ILP", "Greedy", "Equity-ILP")):
            raise SystemExit("ERROR: the conclusion about 15 and 20 stations does not match the results.")
    words, numbers = points["LEG-Verbal, alpha 0"], points["LEG-Quantitative"]
    if words["score"] >= numbers["score"] or words["share"] >= numbers["share"]:
        raise SystemExit("ERROR: the comparison of the two kinds of feedback does not match the results.")
    leg, exact = pick("LEG-Verbal", 10, .5), pick("Exact-ILP", 10)
    if leg["score"] >= exact["score"] or leg["share"] >= exact["share"]:
        raise SystemExit("ERROR: the conclusion about 10 stations does not match the results.")
    with open(folder/"experiment_iterations.csv", encoding="utf-8", newline="") as file:
        run = {int(r["iteration"]): r for r in csv.DictReader(file)
               if r["feedback_mode"] == "verbal" and r["replicate_id"] == "1"}
    maps = json.loads((folder/"figure_data.json").read_bytes())["map"]
    return dict(points=points, scores=[float(run[k]["advice_alignment"]) for k in range(3)],
                lost=float(run[0]["coverage"]) - float(run[1]["coverage"]), residents=maps["total_population"],
                places=[(p["lon"], p["lat"], p["population"]) for p in maps["localities"]])


def notes_text(n):
    """What each speaker says, in simple spoken Hebrew."""
    start, up, back = (f"{s:.3f}" for s in n["scores"])
    price = n["points"]["Greedy"]["people"] - n["points"]["LEG-Verbal"]["people"]
    words, numbers = n["points"]["LEG-Verbal, alpha 0"], n["points"]["LEG-Quantitative"]
    return [
        "שלום לכולם. אנחנו ליאון ואדהם, והפרויקט שלנו נקרא LEG-Israel. השאלה שלנו פשוטה: אם אפשר לפתוח רק מספר קטן "
        "של תחנות חירום רפואיות, איפה כדאי למקם אותן? בדקנו שיטה ממאמר חדש, שמשלבת אלגוריתם רגיל עם מודל שפה. "
        "אני אציג את הבעיה, את הרעיון ואת הנתונים. אחר כך, בחלק של אדהם, תראו את התוכנה, את התוצאות ואת המסקנות.",

        "נתחיל מהבעיה. דמיינו צוות תכנון במערכת הבריאות. יש לו תקציב למספר קטן של תחנות, והוא צריך לבחור איפה לפתוח "
        "אותן. מטרה אחת ברורה: כיסוי. כלומר, שכמה שיותר תושבים יגורו קרוב לתחנה. את זה מחשב יודע לחשב היטב.\n"
        "אבל הצוות שומע גם עצות ממומחים, במילים רגילות. למשל: אל תזניחו את הפריפריה. או: בחיפה יש הרבה תושבים "
        "מבוגרים, אז צריך שם לפחות שתי תחנות. קשה להפוך משפטים כאלה לנוסחה, ולפעמים הם גם מתנגשים זה בזה.\n"
        "אם נסתכל רק על הכיסוי, נתעלם מהעצות. אם נסתכל רק על העצות, אולי נפסיד תושבים שיכולנו לכסות. אז השאלה "
        "שלנו היא איך משלבים את שני הדברים, וכמה כיסוי זה עולה.",

        "המאמר עוסק בשדרוג תחנות בריאות באתיופיה. השיטה שלו נקראת LEG, והיא עובדת בלולאה.\n"
        "בהתחלה יש אלגוריתם פשוט בשם Greedy. בכל צעד הוא מוסיף את התחנה שמכסה הכי הרבה תושבים חדשים. כך מקבלים "
        "תוכנית ראשונה, שמסתכלת רק על כיסוי.\n"
        "עכשיו נכנס מודל השפה. הוא קורא את העצות ומציע כמה תחנות צריך בכל מחוז. שימו לב: הוא לא בוחר את המקומות "
        "עצמם. את המקומות בוחר אלגוריתם שני, GuidedGreedy, שמנסה ללכת לפי ההצעה. אחר כך המודל מקבל משוב על מה "
        "שהשתנה, ומציע שוב. אצלנו יש חמישה סבבים כאלה.\n"
        "ומה שומר על הכיסוי? שני מספרים, אלפא ובטא. אלפא קובע כמה מהבחירות הראשונות מוגנות. בטא קובע כמה בחירה "
        "מוגנת צריכה להיות קרובה לבחירה הטובה ביותר. המאמר מוכיח שהם נותנים רצפה לכיסוי. אבל כשאלפא הוא אפס, אין "
        "הבטחה. וההבטחה היא רק על הכיסוי, לא על העצות.",

        "התאמנו את השיטה לישראל. שאלנו שאלה תיאורטית: אם לא הייתה אף תחנה, איפה היינו ממקמים אותן?\n"
        f"השתמשנו בנתונים ציבוריים של רשות האוכלוסין ושל הלשכה המרכזית לסטטיסטיקה. יש בהם {len(n['places']):,} יישובים "
        "וכמעט 11 מיליון תושבים רשומים. כל נקודה במפה היא יישוב.\n"
        "הקלט הוא היישובים, מספר התחנות, רדיוס ועשר עצות. הפלט הוא רשימת היישובים שבהם תהיה תחנה.\n"
        "יש חובה אחת: בדיוק מספר התחנות שביקשנו, וכולן במקומות שונים. העצות הן העדפה, לא חובה. לכל עצה יש ציון בין "
        "אפס לאחת, וציון העצות הוא הממוצע שלהן.\n"
        "העצות הן תרחיש שנכתב לפרויקט בעזרת בינה מלאכותית. הן לא מדיניות רשמית של מד״א או של משרד הבריאות. במקרה "
        "הבסיסי יש 15 תחנות, וכל אחת מכסה 15 קילומטר סביבה. מכאן ממשיכים לחלק של אדהם.",

        "תודה. התוכנה בנויה מחלקים נפרדים. חלק אחד טוען את הנתונים, חלק שני בוחר תחנות, חלק שלישי מחשב מדדים, וחלק "
        "רביעי בודק כל תוכנית שוב, בקוד נפרד. רק תוכנית תקינה נכנסת לתוצאות.\n"
        "השווינו חמש שיטות על אותם נתונים. Exact-ILP מוצא את הכיסוי הטוב ביותר בעזרת פותר. Greedy מוסיף תחנה אחת "
        "בכל פעם. Equity-ILP נותן יותר משקל לתושבים מבוגרים, לצפון ולדרום. ויש שתי גרסאות של LEG: באחת המודל כותב "
        "לעצמו משוב במילים, ובשנייה הוא מקבל מספרים, כולל הציון שלו. רק שתי הגרסאות של LEG קוראות את העצות.",

        "הנה דוגמה קטנה שאפשר לבדוק ביד. במחוז T1 יש שלושה מקומות, ששווים 4, 3 ו־3. במחוז T2 יש שניים, ששווים 10 ו־8. "
        "צריך לבחור שלוש תחנות, וההצעה היא לשים את כולן ב־T1.\n"
        "הבחירה הראשונה מוגנת. המקום הטוב ביותר ב־T1 שווה 4. זה פחות מחצי של 10, ולכן האלגוריתם לוקח את ה־10. אחר כך "
        "הוא הולך לפי ההצעה, ולוקח 4 ואז 3. ביחד 17. הטוב ביותר האפשרי הוא 22.\n"
        "כלומר, ויתרנו על קצת כיסוי כדי ללכת לפי ההצעה, אבל ההגנה שמרה על הבחירה הגדולה. הצעדים האלה מופיעים גם "
        "בטבלה 1 במאמר.",

        "זה הגרף המרכזי. לרוחב רואים את הכיסוי, ולגובה את ציון העצות. למעלה וימינה זה טוב יותר. הצירים לא מתחילים "
        "מאפס.\n"
        "למטה מימין נמצאות השיטות שלא קוראות את העצות: כיסוי מעל 95 אחוז, וציון בערך 0.9. למעלה נמצאות שתי הגרסאות "
        "של LEG, עם ציון של בערך 0.96.\n"
        f"מה המחיר? LEG-Verbal עם אלפא חצי מכסה בערך {price/1000:.0f} אלף תושבים פחות מ־Greedy, קצת פחות מנקודת אחוז.\n"
        "שתי הנקודות של LEG בגרף הן עם אלפא שונה, ולכן לא משווים ביניהן את המשוב. את המשוב משווים רק באלפא אפס. שם "
        f"המשוב במילים קיבל כיסוי {words['share']:.2f} אחוז וציון {words['score']:.3f}, והמשוב במספרים {numbers['share']:.2f} "
        f"ו־{numbers['score']:.3f}. גם זו לא השוואה נקייה: רק הגרסה עם המספרים רואה את הציון שלה, והיא משתמשת בחמש "
        "בקשות למודל במקום עשר.",

        f"עכשיו משהו שהפתיע אותנו. זו הרצה אמיתית אחת של LEG-Verbal. בהתחלה הציון היה {start}. בסבב הראשון המודל "
        f"העביר תחנה אחת מהצפון לחיפה. הציון עלה ל־{up}, והכיסוי ירד ב־{n['lost']:,.0f} תושבים.\n"
        "ואז המודל כתב לעצמו משוב: להחזיר את התחנה מחיפה לצפון. בסבב השני הוא עשה בדיוק את זה, והציון חזר "
        f"ל־{back}. המשוב הבא ביקש לפחות שתי תחנות במחוז המרכז, אף על פי שכבר היו שם שלוש.\n"
        "כלומר, בהרצה הזאת המודל לא היה עקבי, ולכן חשוב לבדוק אותו. זו הרצה אחת, והיא לא מוכיחה למה זה קרה.",

        "לסיכום, אלה תוצאות של LEG-Verbal עם אלפא חצי. עם 15 ו־20 תחנות הוא הקשיב לעצות טוב יותר בממוצע, במחיר "
        "קטן בכיסוי. עם 10 תחנות, Exact-ILP היה טוב יותר בשתי המטרות.\n"
        "יש גם מגבלות. מדדנו מרחק בקו אווירי. העצות והציון הם שלנו. ובדקנו מודל שפה אחד. בהמשך אפשר להחזיר את "
        "התוכנית הטובה ביותר במקום האחרונה. את זה לא בדקנו. תודה, נשמח לשאלות.",
    ]


# ---------------------------------------------------------------- drawing helpers

def color(value):
    return RGBColor.from_string(value)


def write(frame, lines, size=BODY, ink=INK, bold=False, align=RIGHT, hebrew=True, anchor=MSO_ANCHOR.MIDDLE):
    """Fill a text frame. A line is a string or (string, options). Hebrew paragraphs run right to left."""
    frame.word_wrap, frame.vertical_anchor = True, anchor
    frame.margin_left = frame.margin_right = Inches(.12)
    frame.margin_top = frame.margin_bottom = Inches(.04)
    for k, line in enumerate(lines if isinstance(lines, list) else [lines]):
        text, own = line if isinstance(line, tuple) else (line, {})
        paragraph = frame.paragraphs[0] if not k else frame.add_paragraph()
        paragraph.alignment = own.get("align", align)
        rtl = own.get("hebrew", hebrew)
        paragraph._p.get_or_add_pPr().set("rtl", "1" if rtl else "0")
        add_text(paragraph, text, own.get("size", size), own.get("ink", ink), own.get("bold", bold))


def add_text(paragraph, text, size, ink=INK, bold=False):
    """English pieces get their own language. Without it PowerPoint shows T1 as 1T inside Hebrew."""
    for piece in re.split(r"([A-Za-z](?:[A-Za-z0-9 .,\-]*[A-Za-z0-9])?)", text):
        if piece:
            run = paragraph.add_run()
            run.text = piece
            dress(run.font, size, ink, bold)
            run._r.get_or_add_rPr().set("lang", "he-IL" if re.search("[א-ת]", text) and not re.match("[A-Za-z]", piece)
                                        else "en-US")


def dress(font, size, ink=INK, bold=False):
    font.size, font.bold, font.name = Pt(size), bold, FONT
    font.color.rgb = color(ink)
    props = font._element
    complex_script = props.find(qn("a:cs"))
    if complex_script is None:
        complex_script = etree.SubElement(props, qn("a:cs"))
    complex_script.set("typeface", FONT)  # Hebrew letters use this one.


def label(slide, x, y, w, h, lines, **options):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    write(shape.text_frame, lines, **options)
    return shape


def box(slide, x, y, w, h, lines="", fill=PALE, edge=None, kind=MSO_SHAPE.ROUNDED_RECTANGLE, **options):
    shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        shape.adjustments[0] = .08
    shape.fill.solid()
    shape.fill.fore_color.rgb = color(fill)
    shape.shadow.inherit = False
    if edge:
        shape.line.color.rgb, shape.line.width = color(edge), Pt(2.25)
    else:
        shape.line.fill.background()
    if lines:
        write(shape.text_frame, lines, **{"align": CENTER, **options})
    return shape


def arrow(slide, x1, y1, x2, y2, ink=NAVY):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *(Inches(v) for v in (x1, y1, x2, y2)))
    line.line.color.rgb, line.line.width = color(ink), Pt(3)
    end = etree.SubElement(line.line._get_or_add_ln(), qn("a:tailEnd"))
    end.set("type", "triangle")


def new_slide(deck, title):
    """A slide with a real title placeholder, so that the outline and screen readers work."""
    slide = deck.slides.add_slide(deck.slide_layouts[0])  # The only layout left.
    write(slide.shapes.title.text_frame, title, size=TITLE, ink=NAVY, bold=True)
    number = label(slide, .35, 6.88, .8, .45, str(len(deck.slides)), size=SMALL, ink=MUTED, align=LEFT, hebrew=False)
    number.name = "Slide number"
    return slide


# ---------------------------------------------------------------- slides

def title_slide(deck, n):
    slide = new_slide(deck, "LEG-Israel")
    title = slide.shapes.title
    title.left, title.top, title.width, title.height = (Inches(v) for v in (1.2, 1.45, 10.93, 1.1))
    title.text_frame.paragraphs[0].alignment = CENTER
    title.text_frame.paragraphs[0].runs[0].font.size = Pt(60)
    number = next(shape for shape in slide.shapes if shape.name == "Slide number")
    number._element.getparent().remove(number._element)
    label(slide, 1.2, 2.65, 10.93, 1.1, "איפה למקם תחנות חירום רפואיות?", size=36, align=CENTER)
    box(slide, 5.42, 3.95, 2.5, .06, fill=BLUE, kind=MSO_SHAPE.RECTANGLE)
    label(slide, 1.2, 4.2, 10.93, .7, "ליאון פסטרנק   |   אדהם חמודה", size=28, bold=True, align=CENTER)
    label(slide, 1.2, 5.0, 10.93, .6, "הנדסת תוכנה, סמסטר א׳ תשפ״ז", size=BODY, ink=MUTED, align=CENTER)
    label(slide, 1.2, 5.75, 10.93, .6, "לפי המאמר של Trabelsi et al., AAMAS 2026", size=SMALL, ink=MUTED, align=CENTER)


def problem_slide(deck, n):
    slide = new_slide(deck, "הבעיה: מעט תחנות, שתי מטרות")
    for x, head, text, ink in ((6.95, "כיסוי", "כמה שיותר תושבים קרוב לתחנה", BLUE),
                               (.75, "עצות", "״אל תזניחו את הפריפריה״", AMBER)):
        box(slide, x, 1.85, 5.6, 2.75, [(head, dict(size=40, bold=True, ink=ink)), (text, dict(size=28))], edge=ink)
    box(slide, .75, 5.2, 11.8, 1.1, "איך משלבים מילים עם חישוב?", fill=NAVY, size=BIG, ink=WHITE, bold=True)


def idea_slide(deck, n):
    slide = new_slide(deck, "הרעיון במאמר: LEG עובד בלולאה")
    def step(x, y, w, head, text, ink, english=True):
        box(slide, x, y, w, 1.5, [(head, dict(size=26, bold=True, ink=ink, hebrew=not english)), (text, dict(size=22))], edge=ink)
    step(9.75, 1.75, 2.85, "Greedy", "תוכנית לפי כיסוי", GREY)
    step(4.9, 1.75, 3.9, "מודל השפה", "כמה תחנות בכל מחוז?", BLUE, english=False)
    step(.75, 3.95, 3.9, "GuidedGreedy", "אילו מקומות בדיוק?", GREEN)
    step(7.6, 3.95, 3.3, "משוב", "מה השתנה?", AMBER, english=False)
    box(slide, .75, 1.75, 2.95, 1.05, ["אצלנו:", "10 עצות במילים"], fill=PALE, size=22)
    arrow(slide, 9.75, 2.5, 8.8, 2.5)
    arrow(slide, 3.7, 2.27, 4.9, 2.27)
    arrow(slide, 5.6, 3.25, 4.1, 3.95)
    arrow(slide, 4.65, 4.7, 7.6, 4.7)
    arrow(slide, 8.9, 3.95, 7.9, 3.25)
    label(slide, 4.85, 4.75, 2.6, .5, "אצלנו: 5 סבבים", size=22, bold=True, ink=NAVY, align=CENTER)
    box(slide, .75, 5.85, 11.85, .85, "α ו־β קובעים רצפה לכיסוי. אין הבטחה לגבי העצות", fill=NAVY, size=BODY, ink=WHITE, bold=True)


def dots(places):
    """The localities as grey dots. The picture has no text."""
    figure = Figure(figsize=(2.6, 5.3), dpi=220)
    ax = figure.add_axes([0, 0, 1, 1])
    largest = max(p[2] for p in places)
    ax.scatter([p[0] for p in places], [p[1] for p in places], s=[2+60*(p[2]/largest)**.5 for p in places],
               c="#" + BLUE, alpha=.55, linewidths=0)
    ax.set_aspect(1/.854)  # Cosine of 31.4 degrees north, the middle of the map.
    ax.axis("off")
    data = io.BytesIO()
    figure.savefig(data, transparent=True, metadata={"Software": None})
    data.seek(0)
    return data


def model_slide(deck, n):
    slide = new_slide(deck, "המודל והנתונים שלנו")
    picture = slide.shapes.add_picture(dots(n["places"]), Inches(.9), Inches(1.5), height=Inches(5.3))
    picture._element.nvPicPr.cNvPr.set("descr", "מפה של היישובים בנתונים. כל נקודה היא יישוב")
    for k, (number, text) in enumerate(((f"{len(n['places']):,}", "יישובים"), (f"{n['residents']:,}", "תושבים רשומים"),
                                        ("10", "עצות במילים"))):
        y = 1.6 + .8*k
        label(slide, 8.95, y, 3.65, .75, number, size=36, bold=True, ink=BLUE, hebrew=False, align=RIGHT)
        label(slide, 4.6, y, 4.35, .75, text, size=28)
    for k, (head, text, ink) in enumerate((("חובה", "מספר תחנות מדויק, במקומות שונים", NAVY),
                                           ("העדפה", "ללכת לפי העצות", AMBER),
                                           ("הנחה", "אין תחנות קיימות", GREY))):
        y = 4.3 + .8*k
        box(slide, 10.75, y, 1.85, .65, head, fill=ink, size=BODY, ink=WHITE, bold=True)
        label(slide, 4.1, y, 6.5, .65, text, size=BODY)


def program_slide(deck, n):
    slide = new_slide(deck, "התוכנה וחמש השיטות")
    steps = ["נתונים", "בחירת תחנות", "מדדים", "בדיקה", "תוצאות"]
    width, gap = 2.05, .4
    for k, text in enumerate(steps):
        x = 12.6 - width - k*(width+gap)
        box(slide, x, 1.6, width, .85, text, fill=NAVY, size=22, ink=WHITE, bold=True)
        if k:
            arrow(slide, x+width+gap, 2.025, x+width, 2.025)
    methods = (("Exact-ILP", "הכיסוי הטוב ביותר, בעזרת פותר", INK), ("Greedy", "מוסיף תחנה אחת בכל צעד", GREY),
               ("Equity-ILP", "יותר משקל למבוגרים, לצפון ולדרום", GREEN),
               ("LEG-Verbal", "מודל שפה, משוב במילים", BLUE), ("LEG-Quantitative", "מודל שפה, משוב במספרים", ORANGE))
    for k, (name, text, ink) in enumerate(methods):
        y = 2.95 + .77*k
        box(slide, 9.2, y, 3.4, .65, name, fill=WHITE, edge=ink, size=BODY, bold=True, ink=ink, hebrew=False)
        label(slide, 1.9, y, 7.1, .65, text, size=BODY)


def example_slide(deck, n):
    slide = new_slide(deck, "דוגמה קטנה: קלט ופלט")
    def circle(x, y, value, ink, chosen):
        box(slide, x, y, .95, .95, value, fill=ink if chosen else WHITE, edge=ink, kind=MSO_SHAPE.OVAL, size=26, bold=True,
            ink=WHITE if chosen else ink, hebrew=False)
    label(slide, 7.0, 1.45, 5.6, .6, "קלט: כמה תושבים מכסה כל מקום", size=BODY, bold=True, ink=NAVY)
    for y, name, values, ink in ((2.2, "T1", "433", BLUE), (3.6, "T2", ("10", "8"), AMBER)):
        box(slide, 7.0, y, 5.6, 1.2)
        label(slide, 11.4, y+.25, 1.1, .7, name, size=28, bold=True, ink=ink, hebrew=False, align=CENTER)
        for k, value in enumerate(values):
            circle(10.25-1.25*k, y+.125, value, ink, False)
    label(slide, 7.0, 5.0, 5.6, .55, "ההצעה: 3 תחנות ב־T1", size=BODY)
    label(slide, 7.0, 5.55, 5.6, .55, "α = 0.25,  β = 0.5", size=BODY, hebrew=False, align=RIGHT)
    arrow(slide, 6.75, 3.6, 5.95, 3.6)
    label(slide, .75, 1.45, 5.0, .6, "פלט: שלוש בחירות", size=BODY, bold=True, ink=NAVY)
    for k, (value, text, ink) in enumerate((("10", "מוגן, כי 4 קטן מחצי של 10", AMBER), ("4", "לפי ההצעה", BLUE),
                                            ("3", "לפי ההצעה", BLUE))):
        y = 2.2 + 1.13*k
        circle(4.75, y, value, ink, True)
        label(slide, .75, y+.12, 3.9, .7, text, size=22)
    box(slide, .75, 5.85, 5.0, .8, "ביחד 17. הטוב ביותר: 22", fill=NAVY, size=BODY, ink=WHITE, bold=True)


def error_bars(series, direction, value):
    """The sample standard deviation on both sides of a point."""
    bars = etree.SubElement(series._element, qn("c:errBars"))
    for tag, setting in (("errDir", direction), ("errBarType", "both"), ("errValType", "fixedVal"), ("noEndCap", "0"),
                         ("val", f"{value:.6f}")):
        etree.SubElement(bars, qn(f"c:{tag}")).set("val", setting)
    line = etree.SubElement(etree.SubElement(bars, qn("c:spPr")), qn("a:ln"))
    line.set("w", str(Pt(2)))
    etree.SubElement(etree.SubElement(line, qn("a:solidFill")), qn("a:srgbClr")).set("val", BLUE)
    series._element.find(qn("c:xVal")).addprevious(bars)


def graph_slide(deck, n):
    slide = new_slide(deck, "LEG: יותר עצות, קצת פחות כיסוי")
    looks = {"Exact-ILP": (INK, XL_MARKER_STYLE.TRIANGLE, XL_LABEL_POSITION.ABOVE, ""),
             "Greedy": (GREY, XL_MARKER_STYLE.SQUARE, XL_LABEL_POSITION.LEFT, ""),
             "Equity-ILP": (GREEN, XL_MARKER_STYLE.DIAMOND, XL_LABEL_POSITION.RIGHT, ""),
             "LEG-Verbal": (BLUE, XL_MARKER_STYLE.CIRCLE, XL_LABEL_POSITION.BELOW, "(α = 0.5)"),
             "LEG-Quantitative": (ORANGE, XL_MARKER_STYLE.DIAMOND, XL_LABEL_POSITION.RIGHT, "(α = 0)")}
    data = XyChartData(number_format="General")
    for name in looks:
        point = n["points"][name]
        data.add_series(name).add_data_point(round(point["share"], 4), round(point["score"], 5))
    frame = slide.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER, Inches(.6), Inches(1.4), Inches(12.1), Inches(4.85), data)
    frame.name = "כיסוי מול ציון העצות"
    chart = frame.chart
    chart.has_legend = chart.has_title = False
    dress(chart.font, SMALL)
    for axis, text, low, high, unit, form in ((chart.category_axis, "כיסוי (% מהתושבים בנתונים)", 93, 97, 1, "0"),
                                              (chart.value_axis, "ציון העצות (0 עד 1)", .88, .97, .03, "0.00")):
        axis.minimum_scale, axis.maximum_scale, axis.major_unit = low, high, unit
        axis.tick_labels.number_format, axis.tick_labels.number_format_is_linked = form, False
        axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        axis.has_major_gridlines = True
        axis.major_gridlines.format.line.color.rgb = color("D9DEE5")
        axis.format.line.color.rgb = color(MUTED)
        frame_text = axis.axis_title.text_frame
        frame_text.text = text
        frame_text.paragraphs[0]._p.get_or_add_pPr().set("rtl", "1")
        dress(frame_text.paragraphs[0].runs[0].font, SMALL, bold=True)
    for series, (name, (ink, marker, place, extra)) in zip(chart.plots[0].series, looks.items()):
        series.format.line.fill.background()
        series.marker.style, series.marker.size = marker, 17
        series.marker.format.fill.solid()
        series.marker.format.fill.fore_color.rgb = color(ink)
        series.marker.format.line.color.rgb = color(WHITE)
        text = series.points[0].data_label
        text.text_frame.text = f"{name}\n{extra}".strip()
        for paragraph in text.text_frame.paragraphs:
            dress(paragraph.runs[0].font, SMALL, ink, True)
        text.position = place
        if n["points"][name]["share_sd"] > .005:
            error_bars(series, "x", n["points"][name]["share_sd"])
            error_bars(series, "y", n["points"][name]["score_sd"])
    label(slide, 1.2, 6.25, 11.4, .85, ["15 תחנות, 15 ק״מ. LEG: ממוצע של 10 הרצות וסטיית תקן. הצירים לא מתחילים מאפס",
                                        "לשתי הנקודות של LEG יש α שונה, לכן הן לא משוות בין סוגי המשוב"], size=SMALL, ink=MUTED)


def surprise_slide(deck, n):
    slide = new_slide(deck, "מה הפתיע אותנו: המודל שיפר, ואז ביטל")
    start, up, back = (f"{s:.3f}" for s in n["scores"])
    for x, head, score, text, ink in ((9.1, "התחלה", start, "ציון העצות", GREY), (4.92, "סבב 1", up, "תחנה מהצפון לחיפה", GREEN),
                                      (.75, "סבב 2", back, "התחנה חזרה לצפון", ORANGE)):
        box(slide, x, 1.6, 3.5, 2.35, [(head, dict(size=BODY, ink=MUTED)), (score, dict(size=44, bold=True, ink=ink, hebrew=False)),
                                       (text, dict(size=22))], edge=ink)
    arrow(slide, 9.1, 2.78, 8.42, 2.78)
    arrow(slide, 4.92, 2.78, 4.25, 2.78)
    label(slide, .75, 4.2, 11.85, .55, "המשוב ש־Gemini כתב אחרי סבב 1:", size=BODY)
    box(slide, .75, 4.8, 11.85, .9, f"“… {QUOTE} …”", size=BODY, bold=True, ink=NAVY, hebrew=False)
    label(slide, .75, 5.95, 11.85, .6, "הרצה אחת של LEG-Verbal. לא הוכחה לסיבה", size=22, ink=MUTED)


def closing_slide(deck, n):
    slide = new_slide(deck, "מסקנות ומגבלות")
    columns = ((6.85, "מסקנות", [["15 ו־20 תחנות:", "LEG מקשיב טוב יותר, בממוצע"],
                                ["10 תחנות:", "Exact-ILP טוב יותר בשתי המטרות"],
                                ["רק הכיסוי חשוב?", "Exact-ILP"]], BLUE),
               (.75, "מגבלות", ["מרחק בקו אווירי, לא זמן נסיעה", "העצות והציון הם תרחיש שלנו", "מודל שפה אחד, מדינה אחת"], AMBER))
    for x, head, lines, ink in columns:
        box(slide, x, 1.6, 5.75, .8, head, fill=ink, size=28, bold=True, ink=WHITE)
        for k, text in enumerate(lines):
            box(slide, x, 2.6 + 1.25*k, 5.75, 1.1, text, size=BODY)
    label(slide, .75, 6.3, 11.85, .5, "הכול ברדיוס 15 ק״מ. LEG כאן הוא LEG-Verbal עם α = 0.5, ורק אותו בדקנו עם 10 ו־20 תחנות", size=SMALL, ink=MUTED)


SLIDES = [title_slide, problem_slide, idea_slide, model_slide, program_slide, example_slide, graph_slide, surprise_slide,
          closing_slide]


def add_notes(slide, speaker, seconds, text):
    # PowerPoint gives these areas no size of their own, and printed notes would be broken.
    page = {shape.placeholder_format.type: shape for shape in slide.notes_slide.placeholders}
    for kind, place in ((PP_PLACEHOLDER.SLIDE_IMAGE, (.75, .5, 6., 3.375)), (PP_PLACEHOLDER.BODY, (.5, 4.1, 6.5, 5.4))):
        shape = page[kind]
        shape.left, shape.top, shape.width, shape.height = (Inches(v) for v in place)
    frame = slide.notes_slide.notes_text_frame
    lines = [f"{speaker}, {seconds//60}:{seconds%60:02d} דקות", *text.split("\n")]
    for k, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if not k else frame.add_paragraph()
        paragraph.alignment = RIGHT
        paragraph._p.get_or_add_pPr().set("rtl", "1")
        add_text(paragraph, line, 14, bold=not k)


def build(n):
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    for shape in list(deck.slide_layouts[5].placeholders):  # Title only. Date and footer are not used.
        if shape.placeholder_format.type == 1:
            shape.left, shape.top, shape.width, shape.height = (Inches(v) for v in (.75, .4, 11.85, .95))
        else:
            shape._element.getparent().remove(shape._element)
    for layout in [x for k, x in enumerate(deck.slide_layouts) if k != 5]:
        deck.slide_layouts.remove(layout)
    texts = notes_text(n)
    for draw, speaker, seconds, text in zip(SLIDES, SPEAKERS, SECONDS, texts, strict=True):
        draw(deck, n)
        add_notes(deck.slides[-1], speaker, seconds, text)
    info, today = deck.core_properties, datetime.datetime.now(datetime.UTC).replace(microsecond=0, tzinfo=None)
    info.title, info.author, info.last_modified_by = "LEG-Israel", "Leon Pasternak and Adham Hamoudy", ""
    info.language, info.created, info.modified, info.revision = "he-IL", today, today, 1
    return deck


def main() -> None:
    deck = build(load_numbers())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    deck.save(OUTPUT)
    print(f"Saved {OUTPUT.relative_to(ROOT)}: {len(deck.slides)} slides, {sum(SECONDS)//60}:{sum(SECONDS)%60:02d} minutes")


if __name__ == "__main__":
    main()
