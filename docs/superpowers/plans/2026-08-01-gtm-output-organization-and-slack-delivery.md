# GTM Output Organization & Slack Delivery — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the GTM skills a clean, predictable output layout (reports vs data, per-skill, latest + archive), a PDF of each report, and a one-step Slack DM of a summary + PDF.

**Architecture:** A single shared helper (`pipeline/publish_report.py`) owns all output-path, naming, and markdown→PDF logic; both skills call it. Candidate JSON moves to `output/data/<report>/`. A migration script relocates existing files. Slack delivery is an agent-driven workflow step in each SKILL.md using the claude.ai Slack connector (no bot token, no new dependency).

**Tech Stack:** Python 3.13, `markdown` (already installed), Playwright Chromium (already installed for dashboard testing), pytest (add for the helper's unit tests), the claude.ai Slack MCP connector.

## Global Constraints

- Platform is Windows; paths built with `pathlib`, never hardcoded separators.
- Code style: simple Python, minimal lines (per repo `CLAUDE.md`).
- **Do NOT move the pipeline/dashboard artifacts** (`gtm_coverage.*`, `gtm_timepoints.*`, `gtm_pipe_create.*`, `gtm_intel.*`, `win_prob_odds_ratios.csv`). `dashboard/index.html` fetches `output/gtm_coverage.json` by that exact path — moving them breaks the dashboard. Scope is the two skills' outputs only.
- Report folders (`report`) and stems: **competitive** → dir `competitive`, stem `competitive_risk`; **slip** → dir `slip`, stems `slip_strict` and `slip_broad`.
- `latest/` filenames are date-less and stable; `archive/<YYYY-MM-DD>/` filenames carry the date.
- The PDF step must **never crash a run**: on any rendering failure, fall back to writing the HTML and return without a PDF path.
- `output/reports/` is tracked in git; `output/data/` is gitignored.
- A Slack DM leaves the machine (external boundary) — it runs as an explicit final step, never silently, and only to the owner's own DM.
- `config.OUTPUT` is `ROOT/'output'` (`pipeline/config.py:8`); the shared helper reads it but accepts an `out_root` override for tests.

---

### Task 1: `publish_report` — paths, naming, markdown writes (no PDF yet)

**Files:**
- Create: `pipeline/publish_report.py`
- Test: `tests/test_publish_report.py`

**Interfaces:**
- Produces:
  - `data_path(report: str, filename: str, out_root: Path|None=None) -> Path` — returns `<out_root>/data/<report>/<filename>`, creating parent dirs.
  - `publish_report(report: str, stem: str, markdown_text: str, *, date: str|None=None, out_root: Path|None=None, pdf: bool=True) -> dict` — writes `reports/<report>/latest/<stem>.md` and `reports/<report>/archive/<date>/<stem>_<date>.md`; returns `{"md_latest","md_archive","pdf_latest","pdf_archive","date"}` (pdf_* are `None` in this task).
  - `date` defaults to `datetime.now().strftime("%Y-%m-%d")`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_publish_report.py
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

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/test_publish_report.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'publish_report'`). If pytest is missing: `pip install pytest`, then re-run.

- [ ] **Step 3: Write the minimal implementation**

```python
# pipeline/publish_report.py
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

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python -m pytest tests/test_publish_report.py -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**

```bash
git add pipeline/publish_report.py tests/test_publish_report.py
git commit -m "feat(output): publish_report path/naming + data_path helper"
```

---

### Task 2: markdown → PDF, wired into `publish_report`

**Files:**
- Modify: `pipeline/publish_report.py`
- Test: `tests/test_publish_report.py` (add one)

**Interfaces:**
- Consumes: `publish_report(...)` from Task 1.
- Produces: `_md_to_pdf(markdown_text: str, pdf_path: Path) -> bool` (True on success). `publish_report(..., pdf=True)` now sets `pdf_latest`/`pdf_archive` to the `.pdf` Paths when rendering succeeds, else leaves them `None` and writes a sibling `.html`.

- [ ] **Step 1: Ensure the Chromium binary is present**

Run: `python -m playwright install chromium`
Expected: installs or reports already-installed. (Import of `playwright`/`markdown` already verified.)

- [ ] **Step 2: Write the failing test**

```python
def test_pdf_rendered_and_nonempty(tmp_path):
    out = pr.publish_report("slip", "slip_strict", "# Title\n\ntext **bold**\n",
                            date="2026-08-01", out_root=tmp_path, pdf=True)
    assert out["pdf_latest"] is not None
    assert out["pdf_latest"].exists() and out["pdf_latest"].stat().st_size > 1000
```

- [ ] **Step 3: Run it to verify it fails**

Run: `python -m pytest tests/test_publish_report.py::test_pdf_rendered_and_nonempty -v`
Expected: FAIL (`pdf_latest is None`).

- [ ] **Step 4: Implement `_md_to_pdf` and wire it in**

```python
import markdown  # add to imports

_CSS = """
body{font:14px/1.5 Georgia,serif;margin:2.5em;color:#111}
h1,h2,h3{font-family:Arial,sans-serif;line-height:1.25}
h1{font-size:20px;border-bottom:2px solid #333;padding-bottom:.2em}
h2{font-size:16px;margin-top:1.4em} code{font-family:Consolas,monospace;background:#f2f2f2;padding:1px 3px}
table{border-collapse:collapse;margin:.6em 0} th,td{border:1px solid #bbb;padding:4px 8px;text-align:left}
blockquote{border-left:3px solid #ccc;margin:.6em 0;padding:.1em 1em;color:#333}
a{color:#0645ad;text-decoration:none}
"""

def _md_to_pdf(markdown_text, pdf_path):
    html = ("<html><head><meta charset='utf-8'><style>%s</style></head><body>%s</body></html>"
            % (_CSS, markdown.markdown(markdown_text, extensions=["tables", "fenced_code"])))
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(); pg.set_content(html, wait_until="load")
            pg.pdf(path=str(pdf_path), format="A4",
                   margin={"top": "1.5cm", "bottom": "1.5cm", "left": "1.2cm", "right": "1.2cm"})
            b.close()
        return True
    except Exception as e:
        pdf_path.with_suffix(".html").write_text(html, encoding="utf-8")
        print(f"PDF render failed ({e}); wrote HTML fallback next to {pdf_path.name}")
        return False
```

In `publish_report`, after writing the two `.md` files and before returning:

```python
    pdf_latest = pdf_archive = None
    if pdf:
        pl = latest / f"{stem}.pdf"; pa = arch / f"{stem}_{date}.pdf"
        if _md_to_pdf(markdown_text, pl): pdf_latest = pl
        if _md_to_pdf(markdown_text, pa): pdf_archive = pa
    return {"md_latest": md_latest, "md_archive": md_arch,
            "pdf_latest": pdf_latest, "pdf_archive": pdf_archive, "date": date}
```

- [ ] **Step 5: Run the full test file**

Run: `python -m pytest tests/test_publish_report.py -v`
Expected: PASS (3 passed).

- [ ] **Step 6: Commit**

```bash
git add pipeline/publish_report.py tests/test_publish_report.py
git commit -m "feat(output): markdown->PDF via Playwright with HTML fallback"
```

---

### Task 3: Redirect candidate JSON to `output/data/<report>/`

**Files:**
- Modify: `.claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py:27`
- Modify: `.claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py:41`

**Interfaces:**
- Consumes: `data_path(...)` from Task 1.

- [ ] **Step 1: Point each script's `OUT` at `data_path`**

Competitive (replace line 27 `OUT = Path(OUTPUT) / 'competitive_candidates.json'`):

```python
from publish_report import data_path
OUT = data_path('competitive', 'competitive_candidates.json')
```

Slip (replace line 41 `OUT = Path(OUTPUT) / 'slip_candidates.json'`):

```python
from publish_report import data_path
OUT = data_path('slip', 'slip_candidates.json')
```

(Both scripts already `sys.path.insert(0, ROOT/'pipeline')` and import from `config`, so `publish_report` imports cleanly. Update the module docstring's "Output:" line in each to the new path.)

- [ ] **Step 2: Verify the path resolves without a DB pull**

Run:
```bash
python -c "import sys; sys.path.insert(0,'pipeline'); from publish_report import data_path; print(data_path('slip','slip_candidates.json'))"
```
Expected: prints `...\output\data\slip\slip_candidates.json` and the folder now exists.

- [ ] **Step 3: Commit**

```bash
git add .claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py .claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py
git commit -m "refactor(skills): write candidate JSON under output/data/<report>/"
```

---

### Task 4: Gitignore `output/data/`, keep `output/reports/`

**Files:**
- Modify (or create): `.gitignore`

- [ ] **Step 1: Add the ignore rule**

Append to `.gitignore`:
```
# Machine artifacts from the GTM skills (reports/ stays tracked)
output/data/
```

- [ ] **Step 2: Verify**

Run: `git status --porcelain output/data 2>NUL; git check-ignore output/data/slip/slip_candidates.json`
Expected: `check-ignore` echoes the path (ignored); `git status` shows nothing under `output/data`.

- [ ] **Step 3: Commit**

```bash
git add .gitignore
git commit -m "chore: gitignore output/data (machine artifacts)"
```

---

### Task 5: One-time migration of existing `output/`

**Files:**
- Create: `scripts/migrate_output.py`

**Interfaces:**
- Consumes: `publish_report(...)` (to render PDFs for the migrated `latest/`).

- [ ] **Step 1: Write the migration script**

```python
# scripts/migrate_output.py — one-shot; safe to re-run (skips already-moved files).
import re, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from publish_report import publish_report
OUT = ROOT / "output"

# (regex -> (report_dir, stem)) for the flat report files we own
MAP = [
    (re.compile(r"competitive_risk_report_(\d{4}-\d{2}-\d{2})\.md"), ("competitive", "competitive_risk")),
    (re.compile(r"slip_risk_report_strict_(\d{4}-\d{2}-\d{2})\.md"), ("slip", "slip_strict")),
    (re.compile(r"slip_risk_report_broad_(\d{4}-\d{2}-\d{2})\.md"),  ("slip", "slip_broad")),
    (re.compile(r"at_risk_report_(\d{4}-\d{2}-\d{2})\.md"),          ("at_risk", "at_risk")),
]
CAND = {"competitive_candidates.json": "competitive", "slip_candidates.json": "slip",
        "at_risk_selection.json": "at_risk"}

def newest_per(stem_dates):  # keep the newest date per (report,stem) to also seed latest/
    best = {}
    for (rep, stem, date) in stem_dates:
        best[(rep, stem)] = max(best.get((rep, stem), date), date)
    return best

def main():
    found = []
    for f in OUT.glob("*.md"):
        for rx, (rep, stem) in MAP:
            m = rx.fullmatch(f.name)
            if m: found.append((rep, stem, m.group(1), f)); break
    latest_of = newest_per([(r, s, d) for (r, s, d, _) in found])
    for rep, stem, date, f in found:
        md = f.read_text(encoding="utf-8")
        is_latest = latest_of[(rep, stem)] == date
        # archive always; render latest only for the newest date of each stem
        publish_report(rep, stem, md, date=date, pdf=is_latest)
        f.unlink()
        print(f"moved {f.name} -> reports/{rep}/archive/{date}/ " + ("(+latest)" if is_latest else ""))
    for name, rep in CAND.items():
        src = OUT / name
        if src.exists():
            dst = OUT / "data" / rep / name; dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst)); print(f"moved {name} -> data/{rep}/")
    print("Pipeline/dashboard artifacts left in place (gtm_*, win_prob_odds_ratios.csv).")

if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Dry-run mentally, then run it**

Run: `python scripts/migrate_output.py`
Expected: prints each move; `output/reports/{competitive,slip,at_risk}/archive/<date>/…` populated, newest of each also in `latest/` with a `.pdf`; `output/data/<report>/*.json` populated; flat report `.md` and candidate `.json` gone from `output/` root; `gtm_*`/parquet/csv still at `output/` root.

- [ ] **Step 3: Verify the dashboard data is untouched**

Run: `ls output/gtm_coverage.json output/gtm_intel.parquet`
Expected: both still present at the flat path the dashboard reads.

- [ ] **Step 4: Commit**

```bash
git add scripts/migrate_output.py output/reports
git commit -m "chore(output): migrate existing skill reports into reports/<report>/ tree"
```
(Note: `output/data/` is gitignored from Task 4, so only `output/reports/` is staged.)

---

### Task 6: Update both SKILL.md — publish step + Slack delivery

**Files:**
- Modify: `.claude/skills/gtm-competitive-risk-report/SKILL.md`
- Modify: `.claude/skills/gtm-slip-risk-report/SKILL.md`

Doc-only; no test. Two edits per file.

- [ ] **Step 1: Replace the "write the file" instruction in the report-assembly step**

In each SKILL's Step 4, replace the "write to `output/<name>_<date>.md`" guidance with:

> Write each finished report by calling the shared publisher — do not hand-write output paths:
> ```
> python pipeline/publish_report.py  # imported; or in-process:
> from publish_report import publish_report
> publish_report("<report>", "<stem>", markdown_text)
> ```
> `competitive` → stem `competitive_risk`; `slip` → stems `slip_strict`, `slip_broad`. It writes
> `output/reports/<report>/latest/<stem>.md` + `.pdf` and an archived dated copy, and returns their paths.

- [ ] **Step 2: Add "Step 5b — Deliver to Slack (owner DM)"**

Append to each SKILL after the report-back step:

> ### 5b. Deliver to Slack (owner's DM)
> After `publish_report` returns, DM the report owner a summary + the PDF via the **claude.ai Slack connector**.
> - **First run only:** call `mcp__claude_ai_Slack__authenticate`, give the user the OAuth URL, finish with `mcp__claude_ai_Slack__complete_authentication`. Then check whether the connector exposes a file-upload tool and record the result here.
> - **Each run:** post to the owner's own DM — a summary (headline: N deals · $ exposed · per-Geo counts · data freshness) and attach `pdf_latest`.
> - **If the connector is message-only** (no file upload): post the summary + the `pdf_latest` path; the PDF still lives in `reports/<report>/latest/`.
> - A DM crosses to Slack (external boundary): run this as an explicit final step, never silently, and only to the owner's own DM.

- [ ] **Step 3: Commit**

```bash
git add .claude/skills/gtm-competitive-risk-report/SKILL.md .claude/skills/gtm-slip-risk-report/SKILL.md
git commit -m "docs(skills): use publish_report + add Slack DM delivery step"
```

---

## Verification (end-to-end, after all tasks)

1. **Unit:** `python -m pytest tests/test_publish_report.py -v` → 3 passed.
2. **Publish a real report:**
   `python -c "import sys;sys.path.insert(0,'pipeline');from publish_report import publish_report as P;P('slip','slip_broad',open('docs/superpowers/specs/2026-08-01-gtm-output-organization-and-slack-delivery-design.md',encoding='utf-8').read())"`
   → confirm `output/reports/slip/latest/slip_broad.md` + `.pdf` exist and the PDF opens.
3. **Candidate JSON path:** run `select_slip_candidates.py` (needs `az login`) → JSON at `output/data/slip/slip_candidates.json`; `git status` shows nothing under `output/data`.
4. **Slack (one-time + one send):** authenticate the connector; DM self a summary + `slip_broad.pdf`; confirm arrival, or that the message-only fallback posts the path.
5. **Dashboard intact:** open the dashboard / confirm `output/gtm_coverage.json` still resolves.

## Self-review notes

- Spec §1 structure → Tasks 1, 5. §2 publisher → Tasks 1, 2. §3 PDF → Task 2. §4 Slack → Task 6. §5 migration + gitignore → Tasks 4, 5. §"Files to change" all covered. Pipeline-artifact move from the spec is **intentionally dropped** (dashboard contract) — recorded in Global Constraints.
- No pytest for the Slack step (interactive connector) or the DB-backed scripts — verified by running, per the plan's verification section.
