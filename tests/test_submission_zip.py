"""The ZIP builder must refuse a draft report, open confirmations, uncommitted files and unchecked results.

It uses invented files in a temporary folder."""
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile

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


def git(root, *command):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *command], check=True, capture_output=True)


@pytest.fixture
def repository(project, monkeypatch):
    """A small committed project with everything that a submission needs."""
    if not shutil.which("git"):
        pytest.skip("Git is not installed. Only the ZIP builder needs it")
    monkeypatch.setattr(pack, "FILES", ["README.md"])
    monkeypatch.setattr(pack, "MUST_HAVE", ["data/a.csv"])
    for rel in ("README.md", "src/a.py", "tests/b.py", "scripts/c.py", "data/a.csv", "final/results/table.csv"):
        (project/rel).parent.mkdir(parents=True, exist_ok=True)
        (project/rel).write_text(f"Invented {rel}\n")
    (project/".gitignore").write_text("__pycache__/\n*.pyc\n")
    (project/"src/__pycache__").mkdir()
    (project/"src/__pycache__/a.pyc").write_bytes(b"cache")
    monkeypatch.setattr(pack, "run_files", lambda chosen: (
        {"final/results/table.csv": project/"final/results/table.csv"}, []))
    git(project, "init", "-q")
    git(project, "add", ".", ":!final/report.pdf")
    git(project, "commit", "-q", "-m", "Invented")
    return project


def run_builder(monkeypatch, output, *options):
    monkeypatch.setattr(sys, "argv", ["build", "--output", str(output), *options])
    pack.main()


def test_committed_project_is_packed_with_its_fingerprints(repository, tmp_path, monkeypatch, capsys):
    output = tmp_path/"out/submission.zip"
    run_builder(monkeypatch, output)
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {
            "README.md", "src/a.py", "tests/b.py", "scripts/c.py", "data/a.csv", "final/results/table.csv",
            "final/report.pdf", "final/presentation.pptx", "results/README.txt"}
    printed = capsys.readouterr().out
    for name, path in (("final/report.pdf", repository/"final/report.pdf"), (output.name, output),
                       ("final/presentation.pptx", repository/"final/presentation.pptx")):
        assert f"SHA-256 {hashlib.sha256(path.read_bytes()).hexdigest()}  {name}\n" in printed


def changed(root):
    (root/"src/a.py").write_text("changed")


def staged(root):
    (root/"data/new.csv").write_text("new")
    git(root, "add", "data/new.csv")


def changed_result(root):
    (root/"final/results/table.csv").write_text("changed")


def changed_slides(root):
    slides(root, "Finished, but not committed")


def linked_file(root):
    """Even a committed link is refused."""
    (root/"data/link.csv").symlink_to(root/"data/a.csv")
    git(root, "add", ".", ":!final/report.pdf")
    git(root, "commit", "-q", "-m", "Link")


def linked_folder(root):
    (root/"src").rename(root/"elsewhere")
    (root/"src").symlink_to(root/"elsewhere", target_is_directory=True)


@pytest.mark.parametrize("damage, message", [
    (changed, "src/a.py: differs from the committed file"),
    (staged, "data/new.csv: not committed"),
    (lambda root: (root/"data/stray.csv").write_text("stray"), "data/stray.csv: not committed"),
    (lambda root: (root/"src/notes.txt").write_text("stray"), "src/notes.txt: untracked file"),
    (lambda root: (root/"data/hidden.pyc").write_text("ignored by Git"), "data/hidden.pyc: not committed"),
    (lambda root: (root/"final/results/extra.csv").write_text("stray"), "final/results/extra.csv: untracked file"),
    (changed_result, "final/results/table.csv: differs"),
    (changed_slides, "final/presentation.pptx: differs"),
    (linked_file, "data/link.csv: symbolic link"),
    (linked_folder, "src: symbolic link"),
])
def test_files_that_are_not_committed_stop_the_build(repository, tmp_path, monkeypatch, damage, message):
    damage(repository)
    with pytest.raises(SystemExit) as stop:
        run_builder(monkeypatch, tmp_path/"out/submission.zip")
    assert message in str(stop.value) and not (tmp_path/"out").exists()


def test_outside_git_nothing_is_packed(repository, tmp_path, monkeypatch):
    shutil.rmtree(repository/".git")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(repository.parent))
    with pytest.raises(SystemExit, match="needs the Git repository"):
        run_builder(monkeypatch, tmp_path/"out/submission.zip", "--trial")
    assert not (tmp_path/"out").exists()


@pytest.mark.parametrize("code", [0, 1, 2])
def test_result_check_must_pass(tmp_path, monkeypatch, code):
    run, results = tmp_path/"runs/live/invented", tmp_path/"final/results"
    for folder in (run/"claims", run/"receipts", run/"exports/x", results):
        folder.mkdir(parents=True)
    for path in (run/"manifest.json", run/"journal.jsonl", run/"claims/1", run/"receipts/1", *(results/n for n in pack.EXPORT)):
        path.write_text("invented")
    (run/"exports/x/experiment_config.json").write_text(json.dumps(dict(
        backend_mode="live", complete=True, publication_ready=True, source_run_id="invented", checked_at="1", unique_executions=1)))
    monkeypatch.setattr(pack, "ROOT", tmp_path)
    monkeypatch.setattr(pack, "find_run", lambda chosen: (run, None))
    monkeypatch.setattr(pack, "stale_results", lambda *_: [])
    def verify(root, run, say):
        say("FAIL  Published files: reason")
        return code
    monkeypatch.setattr(pack, "verify", verify)
    problems = pack.run_files(None)[1]
    assert problems == ([] if code == 0 else ["scripts/verify_results.py did not pass: FAIL  Published files: reason"])
