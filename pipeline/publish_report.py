"""Shared output paths for the GTM skills: candidate data -> output/data/<report>/;
reports -> output/reports/<report>/{latest,archive}. Keeps the dashboard's flat pipeline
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
    mkdirs both."""
    date = date or datetime.now().strftime("%Y-%m-%d")
    root = _root(out_root) / "reports" / report
    latest, arch = root / "latest", root / "archive" / date
    latest.mkdir(parents=True, exist_ok=True)
    arch.mkdir(parents=True, exist_ok=True)
    return latest / f"{stem}.{ext}", arch / f"{stem}_{date}.{ext}"
