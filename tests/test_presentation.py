"""The slide builder: sizes, Hebrew direction, notes and refusals. It uses invented numbers."""
import re

import pytest
from pptx.oxml.ns import qn

from scripts import build_presentation as slides

HEBREW = re.compile("[א-ת]")
POINT = dict(people=1e7, share=95., share_sd=.5, score=.9, score_sd=.01)


@pytest.fixture(scope="module")
def deck():
    names = ("Exact-ILP", "Greedy", "Equity-ILP", "LEG-Verbal", "LEG-Verbal, alpha 0", "LEG-Quantitative")
    return slides.build(dict(points={n: dict(POINT) for n in names}, scores=[.111, .222, .333], lost=4444., residents=5555555,
                             places=[(34.8, 29.6, 10), (35.5, 33.2, 900)]))


def paragraphs(slide):
    for shape in slide.shapes:
        if shape.has_text_frame:
            yield from ((shape, p) for p in shape.text_frame.paragraphs if p.text)


def test_nine_wide_slides_with_large_text(deck):
    assert len(deck.slides) == 9 and round(deck.slide_width/deck.slide_height, 2) == 1.78
    for slide in deck.slides:
        assert slide.shapes.title.text_frame.text
        for shape in slide.shapes:
            assert shape.left >= 0 and shape.top >= 0
            assert shape.left+shape.width <= deck.slide_width and shape.top+shape.height <= deck.slide_height
        for _, paragraph in paragraphs(slide):
            assert all(run.font.size.pt >= 20 for run in paragraph.runs), paragraph.text
    charts = [shape.chart for slide in deck.slides for shape in slide.shapes if shape.has_chart]
    assert len(charts) == 1 and len(charts[0].plots[0].series) == 5  # A real graph, not a picture.
    sizes = [int(e.get("sz")) for e in charts[0]._chartSpace.iter() if e.get("sz")]
    assert sizes and min(sizes) >= 2000


def test_hebrew_runs_right_to_left_and_english_is_marked(deck):
    for slide in deck.slides:
        notes = [(None, p) for p in slide.notes_slide.notes_text_frame.paragraphs]
        for _, paragraph in [*paragraphs(slide), *notes]:
            if not HEBREW.search(paragraph.text):
                continue
            assert paragraph._p.pPr.get("rtl") == "1", paragraph.text
            for run in paragraph.runs:  # Mixed runs would show T1 as 1T.
                english = re.search("[A-Za-z]", run.text)
                assert not (english and HEBREW.search(run.text))
                assert run._r.rPr.get("lang") == ("en-US" if english else "he-IL")
                assert run._r.rPr.find(qn("a:cs")).get("typeface") == slides.FONT


def test_notes_fit_eight_minutes_and_hold_no_id_numbers(deck):
    texts = [slide.notes_slide.notes_text_frame.text for slide in deck.slides]
    cover = " ".join(p.text for _, p in paragraphs(deck.slides[0]))
    assert "ליאון פסטרנק" in cover and "אדהם חמודה" in cover
    assert sum(slides.SECONDS[:4]) == sum(slides.SECONDS[4:]) == 240
    assert all(s.width > 0 and s.height > 0 for slide in deck.slides for s in list(slide.notes_slide.placeholders)[:2])
    assert [t.split(",")[0] for t in texts] == ["ליאון"]*4 + ["אדהם"]*5
    for part, seconds in ((texts[:4], 240), (texts[4:], 240)):
        words = sum(len(t.split("\n", 1)[1].split()) for t in part)
        assert 90 <= words*60/seconds <= 125  # Words in a minute, calm speech.
    everything = "\n".join(texts + [p.text for slide in deck.slides for _, p in paragraphs(slide)])
    assert not re.search(r"\d{8,}", everything)
    assert "0.222" in everything and "4,444" in everything and "5,555,555" in everything


def test_results_that_contradict_the_slides_are_refused(tmp_path):
    head = "method,budget,alpha,radius_km,coverage_mean,coverage_pct_mean,coverage_pct_std,alignment_mean,alignment_std\n"
    def save(leg15, words=.85):
        rows = [f"{m},{b},1.0,15.0,100,90,,{s}," for b in (10, 15, 20) for m, s in
                (("Exact-ILP", .8), ("Greedy", .8), ("Equity-ILP", .8))]
        rows += [f"LEG-Verbal,{b},0.5,15.0,90,80,1,{s},0.1" for b, s in ((10, .9), (15, leg15), (20, .9))]
        (tmp_path/"experiment_summary.csv").write_text(head + "\n".join([
            *rows, f"LEG-Verbal,15,0.0,15.0,90,79,1,{words},0.1", "LEG-Quantitative,15,0.0,15.0,90,80,0,0.9,0"]))
    save(.7)
    with pytest.raises(SystemExit, match="15 and 20 stations"):
        slides.load_numbers(tmp_path)
    save(.9, words=.95)
    with pytest.raises(SystemExit, match="feedback"):
        slides.load_numbers(tmp_path)
    save(.9)
    with pytest.raises(SystemExit, match="10 stations"):
        slides.load_numbers(tmp_path)
