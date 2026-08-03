"""One-shot migration of existing flat output/ files into the reports/<report>/{latest,archive}
and data/<report>/ tree. Idempotent: re-running after files are moved is a no-op. Leaves the
dashboard's flat pipeline artifacts (gtm_*, win_prob_odds_ratios.csv) untouched."""
import re, shutil, sys
from pathlib import Path
from collections import defaultdict
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from publish_report import publish_report
OUT = ROOT / "output"

MAP = [   # (fullmatch regex on filename) -> (report_dir, stem);  legacy combined pattern kept LAST
    (re.compile(r"competitive_risk_report_(\d{4}-\d{2}-\d{2})\.md"), ("competitive", "competitive_risk")),
    (re.compile(r"slip_risk_report_strict_(\d{4}-\d{2}-\d{2})\.md"), ("slip", "slip_strict")),
    (re.compile(r"slip_risk_report_broad_(\d{4}-\d{2}-\d{2})\.md"),  ("slip", "slip_broad")),
    (re.compile(r"at_risk_report_(\d{4}-\d{2}-\d{2})\.md"),          ("at_risk", "at_risk")),
    (re.compile(r"slip_risk_report_(\d{4}-\d{2}-\d{2})\.md"),        ("slip", "slip_legacy")),
]
ARCHIVE_ONLY = {"slip_legacy"}   # pre-split combined report: preserve in archive, never latest
CAND = {"competitive_candidates.json": "competitive", "slip_candidates.json": "slip",
        "at_risk_selection.json": "at_risk"}

def classify(name):
    for rx, (rep, stem) in MAP:
        m = rx.fullmatch(name)
        if m:
            return rep, stem, m.group(1)
    return None

def archive_only(rep, stem, date, src):
    dst = OUT / "reports" / rep / "archive" / date
    dst.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst / f"{stem}_{date}.md"))
    print(f"archived {src.name} -> reports/{rep}/archive/{date}/")

def main():
    groups = defaultdict(list)              # (rep,stem) -> [(date, path)]
    for f in OUT.glob("*.md"):
        c = classify(f.name)
        if c:
            groups[(c[0], c[1])].append((c[2], f))
    for (rep, stem), items in groups.items():
        items.sort()                        # by date asc; newest last
        if stem in ARCHIVE_ONLY:
            for date, f in items:
                archive_only(rep, stem, date, f)
            continue
        for date, f in items[:-1]:          # older dates -> archive only
            archive_only(rep, stem, date, f)
        date, f = items[-1]                 # newest -> latest + archive + PDF
        publish_report(rep, stem, f.read_text(encoding="utf-8"), date=date)
        f.unlink()
        print(f"published latest {rep}/{stem} ({date}) + archive + pdf")
    for name, rep in CAND.items():
        src = OUT / name
        if src.exists():
            dst = OUT / "data" / rep / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            print(f"moved {name} -> data/{rep}/")
    print("Left in place: gtm_*, win_prob_odds_ratios.csv (dashboard contract).")

if __name__ == "__main__":
    main()
