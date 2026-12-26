"""The report builder: open markers, page limits and the private list. It uses invented drafts."""
import pytest

from scripts import build_report

DRAFT = """# Title

## 1. Topic

Plain **bold** and *x_j* with e^(−αβ).

## 2. Design

- one
- two

## 3. Experiments

| A | B |
|---|---|
| 1 | 2 ± 1 |

## 4. Summary

1. first
2. second

---

## Claims we could not verify (remove before submission)

1. PRIVATE
"""


def write(folder, text):
    path = folder/"draft.md"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize("marker", ["[TO CONFIRM]", "[TO CONFIRM: tasks]", "[AFTER RUN]"])
def test_final_report_refuses_open_markers(tmp_path, monkeypatch, marker):
    final = tmp_path/"final/report.pdf"
    monkeypatch.setattr(build_report, "FINAL_PDF", final)
    draft = write(tmp_path, DRAFT.replace("Plain", marker + " Plain"))
    for flag in (True, False):  # The path alone is enough to refuse.
        with pytest.raises(SystemExit, match="open markers"):
            build_report.build(draft, final, flag)
    assert not final.parent.exists()
    assert build_report.build(draft, tmp_path/"draft.pdf") == {1: 1, 2: 1, 3: 1, 4: 1}
    assert build_report.build(write(tmp_path, DRAFT), final, True) and final.read_bytes().startswith(b"%PDF")


def test_section_over_its_limit_writes_nothing(tmp_path):
    draft = write(tmp_path, DRAFT.replace("Plain", "word "*1500))
    with pytest.raises(SystemExit, match="section 1 has 2 pages, limit 1"):
        build_report.build(draft, tmp_path/"draft.pdf")
    assert not (tmp_path/"draft.pdf").exists()


def test_printed_text(tmp_path):
    blocks = build_report.read_blocks(DRAFT)
    assert "PRIVATE" not in str(blocks) and "Claims" not in str(blocks)
    assert build_report.fragments("**b** *x_j* e^(−1) a_file.py") == [
        ("b", "B", ""), (" ", "", ""), ("x", "I", ""), ("j", "I", "sub"), (" e", "", ""), ("−1", "", "sup"),
        (" a_file.py", "", "")]
    # Short formulas and markers stay on one line.
    assert build_report.glue("α = 0.5 and *b* = 3, (1 − e) [TO CONFIRM]") == (
        "α\u00a0=\u00a00.5 and *b*\u00a0=\u00a03, (1\u00a0−\u00a0e) [TO\u00a0CONFIRM]")
    assert build_report.missing_characters(blocks) == []
    with pytest.raises(SystemExit, match="no glyph"):
        build_report.build(write(tmp_path, DRAFT.replace("Plain", "שלום")), tmp_path/"draft.pdf")


def test_sizes_match_the_instructions():
    assert build_report.LIMITS == {1: 1, 2: 3, 3: 4, 4: 2}
    assert build_report.BODY == 11 and build_report.MARGIN >= 20
