from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import publish_report as pr

def test_data_path_builds_and_creates(tmp_path):
    p = pr.data_path("risk", "risk_candidates.json", out_root=tmp_path)
    assert p == tmp_path / "data" / "risk" / "risk_candidates.json"
    assert p.parent.is_dir()

def test_report_paths_html_convention(tmp_path):
    latest, arch = pr.report_paths("risk", "risk_report", "html", date="2026-08-05", out_root=tmp_path)
    assert latest == tmp_path / "reports" / "risk" / "latest" / "risk_report.html"
    assert arch == tmp_path / "reports" / "risk" / "archive" / "2026-08-05" / "risk_report_2026-08-05.html"
    assert latest.parent.is_dir() and arch.parent.is_dir()
