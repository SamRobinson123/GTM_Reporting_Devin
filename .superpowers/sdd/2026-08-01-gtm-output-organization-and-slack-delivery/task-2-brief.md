# Task 2 brief — markdown → PDF, wired into publish_report

Python GTM repo on **Windows**. Extend the module from Task 1. Use the exact code/values below.

## Global constraints
- Windows; pathlib for paths.
- Simple Python, minimal lines.
- **The PDF step must never crash a run:** on ANY rendering failure, write a sibling `.html` and return without a PDF path (leave `pdf_*` as `None`). Do not raise.
- Playwright and `markdown` are already pip-installed; the Chromium browser binary may still need `python -m playwright install chromium`.

## Files
- Modify: `pipeline/publish_report.py`
- Test: `tests/test_publish_report.py` (add ONE test; keep the existing two)

## Interfaces
- Consumes (already exists from Task 1): `publish_report(report, stem, markdown_text, *, date=None, out_root=None, pdf=True)` and its return dict `{md_latest, md_archive, pdf_latest, pdf_archive, date}`.
- Produces: `_md_to_pdf(markdown_text: str, pdf_path: Path) -> bool` (True on success). When `pdf=True`, `publish_report` sets `pdf_latest`/`pdf_archive` to the `.pdf` Paths on success, else leaves them `None` and a sibling `.html` is written.

## Steps

### Step 1 — ensure Chromium is present
`python -m playwright install chromium` (installs or reports already-installed).

### Step 2 — write the failing test (append to tests/test_publish_report.py)
```python
def test_pdf_rendered_and_nonempty(tmp_path):
    out = pr.publish_report("slip", "slip_strict", "# Title\n\ntext **bold**\n",
                            date="2026-08-01", out_root=tmp_path, pdf=True)
    assert out["pdf_latest"] is not None
    assert out["pdf_latest"].exists() and out["pdf_latest"].stat().st_size > 1000
```

### Step 3 — run it, verify FAIL
`python -m pytest tests/test_publish_report.py::test_pdf_rendered_and_nonempty -v`
Expected: FAIL (`pdf_latest is None`).

### Step 4 — implement `_md_to_pdf` and wire it into publish_report
Add to imports at top of `pipeline/publish_report.py`:
```python
import markdown
```
Add this module-level CSS + function:
```python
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
In `publish_report`, AFTER writing the two `.md` files and BEFORE returning, replace the current return with:
```python
    pdf_latest = pdf_archive = None
    if pdf:
        pl = latest / f"{stem}.pdf"; pa = arch / f"{stem}_{date}.pdf"
        if _md_to_pdf(markdown_text, pl): pdf_latest = pl
        if _md_to_pdf(markdown_text, pa): pdf_archive = pa
    return {"md_latest": md_latest, "md_archive": md_arch,
            "pdf_latest": pdf_latest, "pdf_archive": pdf_archive, "date": date}
```

### Step 5 — run the FULL test file, verify PASS
`python -m pytest tests/test_publish_report.py -v` → 3 passed.
(If Chromium cannot launch in this environment and the new test cannot pass even after `playwright install chromium`, STOP and report BLOCKED with the exact error — do NOT weaken the test to make it pass.)

### Step 6 — commit
```bash
git add pipeline/publish_report.py tests/test_publish_report.py
git commit -m "feat(output): markdown->PDF via Playwright with HTML fallback"
```

## Report contract
Write your full report to `.superpowers/sdd/2026-08-01-gtm-output-organization-and-slack-delivery/task-2-report.md`. Return ONLY: status, commit hash, one-line test summary, concerns.
