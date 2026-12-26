"""Build the submission ZIP from a fixed list of files. Nothing outside the list is ever packed.

    python scripts/build_submission_zip.py --check    list what is missing, write nothing
    python scripts/build_submission_zip.py --trial    build without the final files, marked as a trial
    python scripts/build_submission_zip.py            build the submission, or stop if a file is missing

Places for the final files:
    final/report.pdf           the final report
    final/presentation.pptx    the final slides
    final/results/             tables, settings, figures and map of the final run, made by a replay
    runs/live/RUN_ID/          the finished final run, only on our computer. It is not in the repository

Before packing, scripts/verify_results.py must pass. Project files are packed only if they are committed and
unchanged. Untracked files and symbolic links in the packed folders stop the build.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.verify_results import verify

NAME = "LEG_Israel_Submission_Leon_Adham"
MARKER = "[AFTER RUN]"  # README text that still waits for the final results.
OPEN = "[TO CONFIRM"  # The students still have to confirm something.
REPORT_TEXT = "docs/report_draft.md"

FILES = [
    "README.md", "requirements.txt", "pytest.ini", "docs/component_diagram.png",
    # Explanations of the dataset and the algorithms.
    "docs/quality-audit/S1_FROZEN.md", "docs/quality-audit/S1_GEOGRAPHY.md",
    "docs/quality-audit/S1_EVIDENCE_CLOSURE.md", "docs/quality-audit/S2_ALGORITHMS.md",
    # Records that the tests read.
    "docs/quality-audit/S1_CBS_REVIEW.zip", "docs/quality-audit/S5_PREFLIGHT.json",
    "docs/quality-audit/S5_PREFLIGHT_V2.json", "results/experiment_runs_raw.csv",
]
FOLDERS = {"src": ".py", "tests": ".py", "scripts": ".py", "data": ""}
MUST_HAVE = ["data/frozen/s1-2024-v1/localities.csv", "data/frozen/s1-2024-v1/source_manifest.json",
             "data/advice/expert_advice_v2.json", "data/expert_advice.json", "scripts/run_experiments.py",
             "scripts/run_toy_example.py"]
# Builders of the old report and slides. A test imports them, so they are packed with a warning
# and without ID numbers. The repository files are not changed.
OLD_BUILDERS = {"scripts/build_report_pdf.py", "scripts/build_presentation_he.py"}
OLD_HEADER = b"""# OLD BUILDER. Its text and numbers describe an earlier experiment, not the final results.
# A test checks that it refuses other data. It did not produce the final report or slides.
"""

DOCUMENTS = {"final/report.pdf": (b"%PDF", "docs/LEG_Israel_Project_Report.pdf"),
             "final/presentation.pptx": (b"PK", "docs/LEG_Israel_Presentation_HE.pptx")}
EXPORT = ["experiment_config.json", "experiment_runs_raw.csv", "experiment_summary.csv",
          "experiment_iterations.csv", "figure_data.json", "fig1_verbal_vs_quantitative.png",
          "fig2_alpha_tradeoff.png", "fig3_budget_and_radius_comparison.png",
          "fig4_maps.png", "fig4_spatial_and_district_comparison.png", "israel_allocation_map.html"]

OLD_NOTE = """experiment_runs_raw.csv in this folder is from an EARLIER experiment on an older dataset.
It is NOT a result of this project. Two tests and the archive check read it.
The final results are in final/results/.
"""
SECRETS = re.compile(rb"AIza[0-9A-Za-z_\-]{35}|\bAQ\.[0-9A-Za-z_\-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY")


def base_files():
    """Files that do not depend on the final run, and what is missing among them."""
    found = {rel: ROOT/rel for rel in FILES}
    for folder, suffix in FOLDERS.items():
        for path in sorted((ROOT/folder).rglob("*")):
            rel = path.relative_to(ROOT)
            hidden = any(part.startswith(".") or part == "__pycache__" for part in rel.parts)
            if path.is_file() and path.name.endswith(suffix) and not hidden:
                found[rel.as_posix()] = path
    missing = [f"{rel}: file not found" for rel in sorted({*found, *MUST_HAVE})
               if rel not in found or not found[rel].is_file()]
    return found, missing


def git(*command):
    done = subprocess.run(["git", "-C", str(ROOT), *command], capture_output=True)
    if done.returncode:
        raise SystemExit(f"ERROR: this needs the Git repository. {done.stderr.decode(errors='replace').strip()}")
    return [entry for entry in done.stdout.decode().split("\0") if entry]


def repository_problems(found):
    """Reasons why the project files are not exactly the committed ones. The run and the report have other checks."""
    saved = {}
    for entry in git("ls-tree", "-r", "-z", "--full-tree", "HEAD"):
        kind, name = entry.split("\t", 1)
        saved[name] = kind.split()[2]
    problems = []
    for rel, path in sorted(found.items()):
        if not path.is_file():
            continue  # Reported as missing.
        data = path.read_bytes()
        if rel not in saved:
            problems.append(f"{rel}: not committed in Git")
        elif hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != saved[rel]:
            problems.append(f"{rel}: differs from the committed file")
    folders = [*FOLDERS, "final/results"]
    problems += [f"{rel}: untracked file in a packed folder"
                 for rel in git("ls-files", "--others", "--exclude-standard", "-z", "--", *folders) if rel not in found]
    paths = {p for folder in folders for p in (ROOT/folder).rglob("*")}
    paths |= {p for path in found.values() for p in (path, *path.parents) if p.is_relative_to(ROOT) and p != ROOT}
    return problems + [f"{p.relative_to(ROOT).as_posix()}: symbolic link" for p in sorted(paths) if p.is_symlink()]


def find_run(chosen):
    """The only full live run, unless --run names one. Returns (folder, problem)."""
    if chosen:
        folders = [chosen.resolve()]
    else:
        folders = [p.parent for p in sorted((ROOT/"runs/live").glob("*/manifest.json"))
                   if json.loads(p.read_bytes())["config"]["profile"] == "full"]
    if not folders:
        return None, "runs/live/RUN_ID: no full live run found"
    if len(folders) > 1:
        return None, "runs/live: more than one full live run. Choose one with --run"
    path = folders[0]/"manifest.json"
    if not path.is_file():
        return None, f"{folders[0]}: not a run directory"
    config = json.loads(path.read_bytes())["config"]
    if (config["mode"], config["profile"]) != ("live", "full"):
        return None, f"{folders[0].name}: not the final live run"
    return folders[0], None


def run_files(chosen):
    """The run evidence, and final/results/ if it shows the same numbers as the run's newest complete export."""
    run, problem = find_run(chosen)
    if problem:
        return {}, [f"final/results: {problem}"]
    exports = []
    for path in (run/"exports").glob("*/experiment_config.json"):
        meta = json.loads(path.read_bytes())
        if (meta.get("backend_mode") == "live" and meta.get("complete") is True
                and meta.get("publication_ready") is True and meta.get("source_run_id") == run.name):
            exports.append((meta["checked_at"], meta["unique_executions"], path.parent))
    if not exports:
        return {}, [f"final/results: run {run.name} has no complete export yet. The final run is not finished"]
    _, executions, export = max(exports, key=lambda e: e[0])
    found = {f"final/results/{name}": ROOT/"final/results"/name for name in EXPORT}
    evidence = [run/"manifest.json", run/"journal.jsonl", *sorted(run.glob("cut-off-*")),
                *sorted((run/"claims").iterdir()), *sorted((run/"receipts").iterdir())]
    found |= {f"runs/live/{run.name}/{p.relative_to(run).as_posix()}": p for p in evidence}
    missing = [f"{rel}: file not found" for rel, path in found.items() if not path.is_file()]
    if len(list((run/"receipts").iterdir())) != executions:
        missing.append("final/results: the export and the run evidence have different numbers of executions")
    if not missing:
        missing += stale_results(ROOT/"final/results", export, run.name)
        lines = []
        if verify(root=ROOT, run=run, say=lines.append) != 0:
            missing.append("scripts/verify_results.py did not pass: " + " ".join(lines[-2:]))
    return found, missing


def stale_results(folder, export, run_name):
    """Reasons why final/results/ does not belong to the final run or to the current drawing code."""
    problems = [f"final/results/{name}: differs from the final run" for name in
                ("experiment_summary.csv", "experiment_iterations.csv", "figure_data.json")
                if (folder/name).read_bytes() != (export/name).read_bytes()]
    meta = json.loads((folder/"experiment_config.json").read_bytes())
    if not (meta.get("backend_mode") == "live" and meta.get("complete") is True
            and meta.get("publication_ready") is True and meta.get("source_run_id") == run_name):
        problems.append("final/results/experiment_config.json: not a complete export of the final run")
    if meta["plotting"]["sha256"] != hashlib.sha256((ROOT/"src/visualization.py").read_bytes()).hexdigest():
        problems.append("final/results: the figures were drawn by another version of src/visualization.py. Replay the run")
    return problems


def open_points(rel, data):
    """Reasons why the report or the slides are not finished. A renamed draft is found here."""
    if rel.endswith(".pptx"):
        with zipfile.ZipFile(io.BytesIO(data)) as deck:
            texts = [deck.read(name).decode() for name in deck.namelist() if re.match(r"ppt/(slides|notesSlides)/[^/]*xml$", name)]
        found = sum(re.sub("<[^>]+>", "", text).count(OPEN) for text in texts)
        return [f"{rel}: {found} open {OPEN}] markers"] if found else []
    source = ROOT/REPORT_TEXT
    if not source.is_file():
        return [f"{rel}: cannot be checked without {REPORT_TEXT}"]
    text = source.read_text(encoding="utf-8")
    problems = [f"{rel}: its text still has {text.count(OPEN)} open {OPEN}] markers"] if OPEN in text else []
    if f"Final report, text {hashlib.sha256(text.encode()).hexdigest()}".encode() not in data:
        problems.append(f"{rel}: a draft, or not built from the current text. Use scripts/build_report.py --final")
    return problems


def final_files(chosen):
    found, missing = run_files(chosen)
    for rel, (start, old) in DOCUMENTS.items():
        path = ROOT/rel
        if not path.is_file():
            missing.append(f"{rel}: file not found")
        elif not path.read_bytes().startswith(start):
            missing.append(f"{rel}: wrong file format")
        elif (ROOT/old).is_file() and path.read_bytes() == (ROOT/old).read_bytes():
            missing.append(f"{rel}: this is the old file {old}")
        elif problems := open_points(rel, path.read_bytes()):
            missing += problems
        else:
            found[rel] = path
    readme = ROOT/"README.md"
    if readme.is_file() and MARKER in readme.read_text(encoding="utf-8"):
        missing.append(f"README.md: still contains {MARKER}")
    return found, missing


def packed(rel, path):
    """File content as it goes into the ZIP."""
    data = path.read_bytes()
    if rel in OLD_BUILDERS:
        data = OLD_HEADER + re.sub(rb"(?<!\d)\d{9}(?!\d)", b"[removed]", data)
    return data


def unsafe(rel, data):
    """Reasons not to pack a file: a forbidden name, a key, or a personal folder path."""
    parts = Path(rel).parts
    if any(p in (".git", ".venv", "authorizations") or p.startswith(".env") for p in parts):
        return "forbidden file"
    if parts[-1].startswith("AIFQ1928") or "הנחיות" in rel:
        return "source document that must not be redistributed"
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as inner:
            data += b"\n".join(inner.read(name) for name in inner.namelist())
    keys = [os.environ.get(name, "").strip().encode() for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY")]
    if SECRETS.search(data) or any(key and key in data for key in keys):
        return "looks like it contains a key"
    if str(Path.home()).encode() in data:
        return "contains a personal folder path"
    return None


def build(found, output, notes):
    """Read and check everything first, so that a refused build leaves no file behind."""
    if output.exists():
        raise SystemExit(f"ERROR: {output} already exists. Remove it or choose another --output.")
    contents = {rel: packed(rel, path) for rel, path in sorted(found.items())}
    contents |= {rel: text.encode() for rel, text in notes.items()}
    problems = [f"{rel}: {reason}" for rel, data in contents.items() if (reason := unsafe(rel, data))]
    if problems:
        raise SystemExit("ERROR: unsafe content, no ZIP was written:\n  " + "\n  ".join(problems))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for rel, data in contents.items():
            archive.writestr(rel, data)
    print(f"Created {output} ({len(contents)} files, {output.stat().st_size/1e6:.1f} MB)")
    for name, data in [*((rel, contents[rel]) for rel in DOCUMENTS if rel in contents), (output.name, output.read_bytes())]:
        print(f"SHA-256 {hashlib.sha256(data).hexdigest()}  {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--check", action="store_true", help="List what is missing and write nothing")
    choice.add_argument("--trial", action="store_true", help="Build a test ZIP without any final file")
    parser.add_argument("--run", type=Path, help="The final run directory (default: the only full live run)")
    parser.add_argument("--output", type=Path, help="ZIP path (default: next to the project folder)")
    args = parser.parse_args()

    base, missing_base = base_files()
    final, missing_final = final_files(args.run)
    missing_base += repository_problems(base)
    results = {rel: path for rel, path in final.items() if rel.startswith("final/") and rel != "final/report.pdf"}
    missing_final += [p for p in repository_problems(results) if p not in missing_base]
    missing = missing_base + missing_final
    report = "\n".join(f"  - {item}" for item in missing)
    if args.check:
        print(f"Missing or wrong for the submission ({len(missing)}):\n{report}" if missing else "Nothing is missing.")
        sys.exit(bool(missing))
    if missing_base or (missing and not args.trial):
        raise SystemExit(f"ERROR: the submission is not complete. No ZIP was written.\n{report}")
    notes = {"results/README.txt": OLD_NOTE}
    if args.trial:
        final = {}
        notes["TRIAL_NOT_FOR_SUBMISSION.txt"] = f"Trial build without the final files. Still missing:\n{report}\n"
    output = args.output or ROOT.parent/f"{NAME}{'_TRIAL' if args.trial else ''}.zip"
    build(base | final, output.resolve(), notes)


if __name__ == "__main__":
    main()
