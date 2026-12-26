"""Build the report PDF from docs/report_draft.md with the installed packages only.

    python scripts/build_report.py            writes docs/report_draft.pdf
    python scripts/build_report.py --final    writes final/report.pdf, refused while [TO CONFIRM] remains

A4, 2 cm margins, body text 11 pt. Each numbered section starts on a new page and has a page limit.
If a section is too long, nothing is written. Cut words in the draft instead of changing sizes here.
The list "Claims we could not verify" in the draft is never printed.
"""

from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

import matplotlib
from fontTools.ttLib import TTFont
from fpdf import FPDF
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT/"docs/report_draft.md"
DRAFT_PDF, FINAL_PDF = ROOT/"docs/report_draft.pdf", ROOT/"final/report.pdf"
LIMITS = {1: 1, 2: 3, 3: 4, 4: 2}  # Pages per section, from the lecturer's instructions.
OPEN = re.compile(r"\[(TO CONFIRM|AFTER RUN|DIAGRAM PLACEHOLDER)")
PRIVATE_LIST = "## Claims we could not verify"

FONTS = Path(matplotlib.get_data_path())/"fonts/ttf"
FACES = {"": "STIXGeneral.ttf", "B": "STIXGeneralBol.ttf", "I": "STIXGeneralItalic.ttf", "BI": "STIXGeneralBolIta.ttf"}
MARGIN, BOTTOM = 20., 20.  # Millimetres.
BODY, TABLE = 11., 10.  # Points.
HEADING = {1: 17., 2: 14.5, 3: 12.}
POINT = 25.4/72
LEADING = 1.2

INLINE = re.compile(r"\*\*(?P<bold>.+?)\*\*|\*(?P<italic>[^*]+?)\*|`(?P<code>[^`]+)`|\^\((?P<sup>[^)]+)\)"
                    r"|(?<=[A-Za-z])_(?P<sub>[a-z])(?![A-Za-z])")


def glue(text):
    """Keep short formulas such as α = 0.5 on one line."""
    text = re.sub(r"(?<=[αβ*]) = (?=\d)", "\u00a0=\u00a0", text)
    return text.replace("(1 − e", "(1\u00a0−\u00a0e").replace("[TO CONFIRM", "[TO\u00a0CONFIRM")


def fragments(text, style=""):
    """Split Markdown text into (text, style, position). Position is '', 'sup' or 'sub'."""
    done, at = [], 0
    for m in INLINE.finditer(text):
        done.append((text[at:m.start()], style, ""))
        kind = m.lastgroup
        if kind in ("bold", "italic"):
            done += fragments(m[kind], "".join(sorted({*style, kind[0].upper()})))
        else:
            done.append((m[kind], style, kind if kind != "code" else ""))
        at = m.end()
    done.append((text[at:], style, ""))
    return [f for f in done if f[0]]


def read_blocks(text):
    """The printed part of the draft as (kind, content) blocks."""
    text = glue(text.split(PRIVATE_LIST)[0])
    blocks = []
    for part in re.split(r"\n\s*\n", text.strip()):
        lines = part.strip("\n").split("\n")
        first = lines[0]
        if set(first) == {"-"}:
            continue
        if m := re.match(r"(#+) (.*)", first):
            blocks.append((f"h{len(m[1])}", m[2]))
            lines = lines[1:]
            if not lines:
                continue
            first = lines[0]
        if m := re.fullmatch(r"!\[.*?\]\((.*?)\)", first.strip()):
            blocks.append(("image", m[1]))
        elif first.startswith("|"):
            rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in lines]
            blocks.append(("table", [r for r in rows if not all(set(c) <= {"-", ":"} for c in r)]))
        elif re.match(r"(-|\d+\.) ", first):
            for line in lines:
                if m := re.match(r"(-|\d+\.) (.*)", line):
                    blocks.append(("item", [m[1].replace("-", "•"), m[2]]))
                else:
                    blocks[-1][1][1] += " " + line.strip()
        elif first.startswith("   "):
            blocks.append(("indented", " ".join(line.strip() for line in lines)))
        else:
            blocks.append(("text", " ".join(line.strip() for line in lines)))
    return blocks


def missing_characters(blocks):
    """Characters without a glyph in the face that prints them. They would be lost silently."""
    known = {style: set(TTFont(FONTS/name).getBestCmap()) for style, name in FACES.items()}
    def texts(kind, content):
        if kind == "table":
            for number, row in enumerate(content):
                yield from ((cell, "" if number else "B") for cell in row)
        elif kind == "item":
            yield from ((t, "") for t in content)
        elif kind != "image":
            yield content, "B" if kind.startswith("h") else ""
    return sorted({(c, style) for kind, content in blocks for t, base in texts(kind, content)
                   for piece, style, _ in fragments(t, base) for c in piece if ord(c) not in known[style]})


class Report(FPDF):
    def __init__(self, folder, final):
        super().__init__(format="A4")
        self.folder, self.final, self.pages_of = folder, final, {}
        for style, name in FACES.items():
            self.add_font("Text", style, str(FONTS/name))
        self.set_margins(MARGIN, MARGIN)
        self.set_auto_page_break(False)
        self.set_title("LEG-Israel: Placing Emergency Medical Stations with Optimization and Expert Advice")
        self.set_author("Leon Pasternak and Adham Hamoudy")
        self.set_lang("en")
        self.gap = 0.  # Space owed after the previous block. It is dropped at the top of a page.
        self.fresh = True

    def footer(self):
        self.set_font("Text", "", 9.5)
        self.set_text_color(80)
        self.set_xy(MARGIN, -14)
        if not self.final:
            self.cell(self.epw, 5, "Draft")
            self.set_x(MARGIN)
        self.cell(self.epw, 5, f"Page {self.page_no()}", align="C")
        self.set_text_color(0)

    @property
    def floor(self):
        return self.h - BOTTOM

    def new_page(self):
        self.add_page()
        self.set_y(MARGIN)
        self.fresh = True

    def width(self, piece, size):
        text, style, position = piece
        self.set_font("Text", style, size*(.7 if position else 1))
        return self.get_string_width(text)

    def wrap(self, pieces, size, width):
        """Greedy line breaking. Returns lines of pieces."""
        words, word = [], []
        for text, style, position in pieces:
            for k, chunk in enumerate(text.split(" ")):
                if k:
                    words.append(word)
                    word = []
                if chunk:
                    word.append((chunk, style, position))
        words = [w for w in [*words, word] if w]
        lines, line, used = [], [], 0.
        for word in words:
            length = sum(self.width(p, size) for p in word)
            space = self.width((" ", word[0][1], ""), size) if line else 0.
            if line and used + space + length > width:
                lines.append(line)
                line, used, space = [], 0., 0.
            for k, (text, style, position) in enumerate(word):
                text = (" " if line and not k else "") + text
                if line and line[-1][1:] == (style, position):
                    line[-1] = (line[-1][0] + text, style, position)
                else:
                    line.append((text, style, position))
            used += space + length
        return [*lines, line] if line else lines

    def draw_line(self, line, x, top, size):
        baseline = top + size*POINT*.93
        for text, style, position in line:
            length = self.width((text, style, position), size)
            self.text(x, baseline - {"sup": .35, "sub": -.15}.get(position, 0.)*size*POINT, text)
            x += length

    def start(self, need, before=0.):
        """Move to the next page unless this height fits."""
        space = 0. if self.fresh else max(self.gap, before)
        if self.get_y() + space + need > self.floor and not self.fresh:
            self.new_page()
        else:
            self.set_y(self.get_y() + space)
        self.fresh = False

    def paragraph(self, text, size=BODY, style="", indent=0., marker="", after=1.9, before=0., keep=0.):
        height = size*POINT*LEADING
        lines = self.wrap(fragments(text, style), size, self.epw - indent)
        # Keep two lines together at both ends of a page break.
        self.start(height*min(len(lines), 2 if len(lines) != 3 else 3) + keep, before)
        if marker:
            self.draw_line([(marker, "", "")], MARGIN + indent - (4.2 if marker == "•" else 5.5), self.get_y(), size)
        for k, line in enumerate(lines):
            rest = len(lines) - k
            if self.get_y() + height*(2 if rest == 2 and len(lines) > 2 else 1) > self.floor + .01:
                self.new_page()
                self.fresh = False
            self.draw_line(line, MARGIN + indent, self.get_y(), size)
            self.set_y(self.get_y() + height)
        self.gap = after

    def image_size(self, name):
        path = self.folder/name
        if not path.is_file():
            raise SystemExit(f"ERROR: image not found: {path}")
        with Image.open(path) as image:
            return path, self.epw*image.height/image.width

    def picture(self, name, caption):
        path, height = self.image_size(name)
        lines = self.wrap(fragments(caption), BODY, self.epw) if caption else []
        self.start(height + 1.2 + len(lines)*BODY*POINT*LEADING)
        self.image(path, MARGIN, self.get_y(), self.epw, height, alt_text=caption or "Component diagram")
        self.set_y(self.get_y() + height)
        self.gap = 1.2 if caption else 2.
        if caption:
            self.paragraph(caption, after=3.)

    def table_layout(self, rows):
        pad, line = 1.3, TABLE*POINT*LEADING
        cells = [[fragments(c, "" if k else "B") for c in row] for k, row in enumerate(rows)]
        wide = [max(sum(self.width(p, TABLE) for p in row[c]) for row in cells) + 2*pad + .2 for c in range(len(rows[0]))]
        words = [max(sum(self.width(p, TABLE) for p in word) for row in cells
                     for word in ([(w, s, q)] for t, s, q in row[c] for w in t.split())) + 2*pad + .2
                 for c in range(len(rows[0]))]
        if sum(wide) <= self.epw:
            widths = [w*self.epw/sum(wide) for w in wide]
        else:  # Short columns keep one line. Long columns share the rest.
            order, widths, left = sorted(range(len(wide)), key=lambda c: wide[c]), [0.]*len(wide), self.epw
            for k, c in enumerate(order):
                widths[c] = max(min(wide[c], left/(len(order)-k)), words[c])
                left -= widths[c]
        wrapped = [[self.wrap(cell, TABLE, w-2*pad) for cell, w in zip(row, widths)] for row in cells]
        heights = [max(map(len, row))*line + 1.1 for row in wrapped]
        return widths, wrapped, heights, pad, line

    def table(self, rows):
        widths, wrapped, heights, pad, line = self.table_layout(rows)
        self.start(sum(heights))  # A table is never split.
        self.set_draw_color(150)
        self.set_line_width(.15)
        for number, (row, height) in enumerate(zip(wrapped, heights)):
            x, y = MARGIN, self.get_y()
            if not number:
                self.set_fill_color(232, 237, 243)
                self.rect(MARGIN, y, self.epw, height, style="F")
            for lines, w in zip(row, widths):
                self.rect(x, y, w, height)
                for k, content in enumerate(lines):
                    self.draw_line(content, x+pad, y+.55+k*line, TABLE)
                x += w
            self.set_y(y + height)
        self.gap = 2.6

    def compose(self, blocks):
        section, first, k = 0, 1, 0
        self.new_page()
        while k < len(blocks):
            kind, content = blocks[k]
            follow = blocks[k+1] if k+1 < len(blocks) else ("", "")
            if kind == "h2":
                if section:
                    self.pages_of[section] = self.page_no() - first + 1
                    self.new_page()
                    first = self.page_no()
                section = int(re.match(r"(\d+)\.", content)[1])
            if kind.startswith("h"):
                keep = 2*BODY*POINT*LEADING + 1.
                if follow[0] == "table":
                    keep = sum(self.table_layout(follow[1])[2]) + 1.
                self.paragraph(content, HEADING[int(kind[1])], "B", after=1., before=3., keep=keep)
            elif kind == "image":
                caption = follow[1] if follow[0] == "text" and follow[1].startswith("**Figure") else ""
                self.picture(content, caption)
                k += bool(caption)
            elif kind == "table":
                self.table(content)
            elif kind == "item":
                self.paragraph(content[1], indent=5.5, marker=content[0], after=.5 if follow[0] == "item" else 1.9)
            elif kind == "indented":
                self.paragraph(content, indent=5.5)
            else:
                keep = sum(self.table_layout(follow[1])[2]) if follow[0] == "table" else 0.
                self.paragraph(content, keep=keep + (1.9 if keep else 0.))
            k += 1
        self.pages_of[section] = self.page_no() - first + 1


def build(draft, output, final=False):
    """Write the PDF and return its pages per section. Refuse before anything is written."""
    if not draft.is_file():
        raise SystemExit(f"ERROR: {draft} not found.")
    text = draft.read_text(encoding="utf-8")
    final = final or output.resolve() == FINAL_PDF
    if final and (left := OPEN.findall(text)):
        raise SystemExit(f"ERROR: the draft still has {len(left)} open markers ({', '.join(sorted(set(left)))}). "
                         "No final report was written.")
    blocks = read_blocks(text)
    if lost := missing_characters(blocks):
        raise SystemExit(f"ERROR: the font has no glyph for {lost}. No PDF was written.")
    pdf = Report(draft.parent, final)
    # The ZIP builder reads this mark. It refuses a draft, and a final PDF made from an older text.
    pdf.set_keywords(f"{'Final report' if final else 'Draft'}, text {hashlib.sha256(text.encode()).hexdigest()}")
    pdf.compose(blocks)
    pages = pdf.pages_of
    if set(pages) != set(LIMITS):
        raise SystemExit(f"ERROR: expected sections {list(LIMITS)}, found {list(pages)}. No PDF was written.")
    if long := [f"section {s} has {pages[s]} pages, limit {LIMITS[s]}" for s in LIMITS if pages[s] > LIMITS[s]]:
        raise SystemExit(f"ERROR: {'; '.join(long)}. Cut words in the draft. No PDF was written.")
    data = bytes(pdf.output())
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    return pages


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--final", action="store_true", help="Write final/report.pdf instead of the draft PDF")
    args = parser.parse_args()
    output = FINAL_PDF if args.final else DRAFT_PDF
    pages = build(DRAFT, output, args.final)
    print(f"Saved {output.relative_to(ROOT)}: {sum(pages.values())} pages")
    print("Pages per section: " + ", ".join(f"{s}: {n} (limit {LIMITS[s]})" for s, n in pages.items()))


if __name__ == "__main__":
    main()
