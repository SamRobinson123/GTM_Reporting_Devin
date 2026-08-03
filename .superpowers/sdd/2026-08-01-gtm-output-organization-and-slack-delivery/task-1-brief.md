# Task 1 brief — publish_report: paths, naming, markdown writes (no PDF yet)

You are implementing ONE task in a Python (GTM analytics) repo on **Windows**. This brief is your
requirements — use the exact values, names, and code verbatim.

## Global constraints (bind every task)
- Platform Windows; build paths with `pathlib`, never hardcoded separators.
- Simple Python, minimal lines.
- Report folders/stems: **competitive** → dir `competitive`, stem `competitive_risk`; **slip** → dir `slip`, stems `slip_strict`, `slip_broad`.
- `latest/` filenames are date-less/stable; `archive/<YYYY-MM-DD>/` filenames carry the date.
- `config.OUTPUT` is `ROOT/'output'` (defined in `pipeline/config.py`). The helper reads it but accepts an `out_root` override for tests.
- Do NOT touch pipeline/dashboard artifacts. Scope is only the files named below.

## Files
- Create: `pipeline/publish_report.py`
- Test: `tests/test_publish_report.py`

## Interfaces this task PRODUCES (later tasks depend on these exact names/signatures)
- `data_path(report: str, filename: str, out_root: Path|None=None) -> Path` — returns `<out_root>/data/<report>/<filename>`, creating parent dirs.
- `publish_report(report: str, stem: str, markdown_text: str, *, date: str|None=None, out_root: Path|None=None, pdf: bool=True) -> dict` — writes `reports/<report>/latest/<stem>.md` and `reports/<report>/archive/<date>/<stem>_<date>.md`; returns dict with keys `md_latest, md_archive, pdf_latest, pdf_archive, date`. In THIS task `pdf_latest`/`pdf_archive` are always `None` (PDF is Task 2). `date` defaults to `datetime.now().strftime("%Y-%m-%d")`.

## Steps (TDD)

### Step 1 — write the failing tests (`tests/test_publish_report.py`)
```python
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import publish_report as pr

def test_data_path_builds_and_creates(tmp_path):
    p = pr.data_path("slip", "slip_candidates.json", out_root=tmp_path)
    assert p == tmp_path / "data" / "slip" / "slip_candidates.json"
    assert p.parent.is_dir()

def test_publish_writes_latest_and_dated_archive(tmp_path):
    out = pr.publish_report("slip", "slip_broad", "# Hi\n\n- a\n- b\n",
                            date="2026-08-01", out_root=tmp_path, pdf=False)
    md_latest = tmp_path / "reports" / "slip" / "latest" / "slip_broad.md"
    md_arch = tmp_path / "reports" / "slip" / "archive" / "2026-08-01" / "slip_broad_2026-08-01.md"
    assert md_latest.read_text(encoding="utf-8").startswith("# Hi")
    assert md_arch.exists()
    assert out["md_latest"] == md_latest and out["date"] == "2026-08-01"
    assert out["pdf_latest"] is None
```

### Step 2 — run tests, verify they FAIL
`python -m pytest tests/test_publish_report.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'publish_report'`). If pytest missing: `pip install pytest`, re-run.

### Step 3 — implement `pipeline/publish_report.py`
```python
"""Shared output publisher for the GTM skills: one place for output paths,
naming, and markdown->PDF. Reports -> output/reports/<report>/{latest,archive};
candidate data -> output/data/<report>/. Keeps the dashboard's flat pipeline
artifacts untouched."""
from datetime import datetime
from pathlib import Path
from config import OUTPUT   # pipeline/ is already on sys.path for the skill scripts

def _root(out_root): return Path(out_root) if out_root else Path(OUTPUT)

def data_path(report, filename, out_root=None):
    d = _root(out_root) / "data" / report
    d.mkdir(parents=True, exist_ok=True)
    return d / filename

def publish_report(report, stem, markdown_text, *, date=None, out_root=None, pdf=True):
    date = date or datetime.now().strftime("%Y-%m-%d")
    root = _root(out_root) / "reports" / report
    latest, arch = root / "latest", root / "archive" / date
    latest.mkdir(parents=True, exist_ok=True); arch.mkdir(parents=True, exist_ok=True)
    md_latest = latest / f"{stem}.md"
    md_arch = arch / f"{stem}_{date}.md"
    md_latest.write_text(markdown_text, encoding="utf-8")
    md_arch.write_text(markdown_text, encoding="utf-8")
    return {"md_latest": md_latest, "md_archive": md_arch,
            "pdf_latest": None, "pdf_archive": None, "date": date}
```
NOTE: the test imports `publish_report` as a top-level module via `sys.path.insert(... / "pipeline")`, and the module does `from config import OUTPUT` — that works because `config.py` is in `pipeline/` too. Confirm `import pytest` works; `pip install pytest` if not.

### Step 4 — run tests, verify PASS
`python -m pytest tests/test_publish_report.py -v` → 2 passed.

### Step 5 — commit
```bash
git add pipeline/publish_report.py tests/test_publish_report.py
git commit -m "feat(output): publish_report path/naming + data_path helper"
```

## Report contract
Write your full report to `.superpowers/sdd/2026-08-01-gtm-output-organization-and-slack-delivery/task-1-report.md` (status, what you did, test command + output, the exact commit hash, any concerns). Return to me ONLY: status (DONE / DONE_WITH_CONCERNS / NEEDS_CONTEXT / BLOCKED), the commit hash, a one-line test summary, and any concerns.
