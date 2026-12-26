"""The ZIP builder must refuse a draft report and open confirmations. It uses invented files in a temporary folder."""
import shutil

import pytest
from pptx import Presentation

from scripts import build_report
from scripts import build_submission_zip as pack

SECTIONS = "\n\n".join(["# Title", *(f"## {k}. Section\n\nInvented text." for k in range(1, 5))])
CONFIRM = "[TO CONFIRM]"


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A finished report and finished slides. The other parts of the ZIP are not looked at here."""
    monkeypatch.setattr(pack, "ROOT", tmp_path)
    monkeypatch.setattr(pack, "run_files", lambda chosen: ({}, []))
    monkeypatch.setattr(build_report, "FINAL_PDF", tmp_path/"final/report.pdf")
    (tmp_path/"docs").mkdir()
    write(tmp_path, SECTIONS)
    build_report.build(tmp_path/pack.REPORT_TEXT, tmp_path/"final/report.pdf")
    slides(tmp_path, "Finished")
    return tmp_path


def write(root, text):
    (root/pack.REPORT_TEXT).write_text(text, encoding="utf-8")


def slides(root, title, notes=""):
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    slide.shapes.title.text = title
    slide.notes_slide.notes_text_frame.text = notes
    deck.save(root/"final/presentation.pptx")


def missing():
    found, problems = pack.final_files(None)
    assert ("final/report.pdf" in found) == (not any(p.startswith("final/report.pdf") for p in problems))
    return "\n".join(problems)


def test_finished_files_are_accepted(project):
    assert missing() == ""
    assert set(pack.final_files(None)[0]) == {"final/report.pdf", "final/presentation.pptx"}


@pytest.mark.parametrize("text", [SECTIONS, SECTIONS.replace("Invented", CONFIRM)])
def test_renamed_draft_is_refused(project, text):
    write(project, text)
    build_report.build(project/pack.REPORT_TEXT, project/"docs/report_draft.pdf")
    shutil.copy(project/"docs/report_draft.pdf", project/"final/report.pdf")
    assert "final/report.pdf: a draft" in missing()
    assert (CONFIRM in missing()) == (CONFIRM in text)


@pytest.mark.parametrize("marker", [CONFIRM, "[TO CONFIRM: tasks]"])
def test_open_confirmation_is_refused(project, marker):
    write(project, SECTIONS + "\n\n" + marker)
    assert "final/report.pdf: its text still has 1 open" in missing()


def test_final_report_of_an_older_text_is_refused(project):
    write(project, SECTIONS + "\n\nOne more line.")
    assert "not built from the current text" in missing()


def test_open_confirmation_in_slides_or_notes_is_refused(project):
    for title, notes in ((CONFIRM, ""), ("Finished", CONFIRM)):
        slides(project, title, notes)
        assert "final/presentation.pptx: 1 open" in missing()


def test_report_without_its_text_is_refused(project):
    (project/pack.REPORT_TEXT).unlink()
    assert "cannot be checked" in missing()
