"""Package a clean, submission-ready ZIP archive excluding secrets (.env) and .venv.

Output: LEG_Israel_Submission_Leon_Adham.zip
"""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_ZIP = ROOT / "LEG_Israel_Submission_Leon_Adham.zip"

INCLUDE_FILES = [
    "README.md",
    "requirements.txt",
    "pytest.ini",
    ".env.example",
    ".gitignore",
    "data/israel_localities.csv",
    "data/expert_advice.json",
    "data/advice/expert_advice_v2.json",
    "docs/LEG_Israel_Project_Report.pdf",
    "docs/LEG_Israel_Presentation_HE.pptx",
    "docs/component_diagram.png",
    "docs/presentation_outline.md",
]

INCLUDE_DIRS = [
    "src",
    "scripts",
    "tests",
    "results",
]

EXCLUDE_NAMES = {"__pycache__", ".pytest_cache", ".venv", ".env"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}


def main() -> None:
    added: list[str] = []
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in INCLUDE_FILES:
            p = ROOT / rel
            if p.exists():
                zf.write(p, arcname=rel)
                added.append(rel)

        for d_rel in INCLUDE_DIRS:
            base = ROOT / d_rel
            if not base.exists():
                continue
            for p in sorted(base.rglob("*")):
                if p.is_dir():
                    continue
                if any(part in EXCLUDE_NAMES for part in p.parts):
                    continue
                if p.suffix in EXCLUDE_SUFFIXES:
                    continue
                rel = p.relative_to(ROOT).as_posix()
                zf.write(p, arcname=rel)
                added.append(rel)

    size_mb = OUT_ZIP.stat().st_size / (1024 * 1024)
    print(f"Created clean submission ZIP: {OUT_ZIP.name} ({len(added)} files, {size_mb:.2f} MB)")
    assert not any(".env" == Path(f).name for f in added), "SECURITY ERROR: .env was included!"
    print("Security check passed: .env and .venv are excluded.")


if __name__ == "__main__":
    main()
