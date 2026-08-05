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

def report_paths(report, stem, ext="md", *, date=None, out_root=None):
    """(latest, archive) paths for reports/<report>/{latest,archive/<date>}/<stem>[_<date>].<ext>.
    mkdirs both. Shared by publish_report (markdown/PDF) and render_risk_report (HTML)."""
    date = date or datetime.now().strftime("%Y-%m-%d")
    root = _root(out_root) / "reports" / report
    latest, arch = root / "latest", root / "archive" / date
    latest.mkdir(parents=True, exist_ok=True)
    arch.mkdir(parents=True, exist_ok=True)
    return latest / f"{stem}.{ext}", arch / f"{stem}_{date}.{ext}"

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
    import markdown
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

def publish_report(report, stem, markdown_text, *, date=None, out_root=None, pdf=True):
    date = date or datetime.now().strftime("%Y-%m-%d")
    md_latest, md_arch = report_paths(report, stem, "md", date=date, out_root=out_root)
    md_latest.write_text(markdown_text, encoding="utf-8")
    md_arch.write_text(markdown_text, encoding="utf-8")
    pdf_latest = pdf_archive = None
    if pdf:
        pl, pa = report_paths(report, stem, "pdf", date=date, out_root=out_root)
        if _md_to_pdf(markdown_text, pl): pdf_latest = pl
        if _md_to_pdf(markdown_text, pa): pdf_archive = pa
    return {"md_latest": md_latest, "md_archive": md_arch,
            "pdf_latest": pdf_latest, "pdf_archive": pdf_archive, "date": date}
