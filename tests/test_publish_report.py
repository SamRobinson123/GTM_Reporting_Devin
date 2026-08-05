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

def test_report_paths_html_convention(tmp_path):
    latest, arch = pr.report_paths("risk", "risk_report", "html", date="2026-08-05", out_root=tmp_path)
    assert latest == tmp_path / "reports" / "risk" / "latest" / "risk_report.html"
    assert arch == tmp_path / "reports" / "risk" / "archive" / "2026-08-05" / "risk_report_2026-08-05.html"
    assert latest.parent.is_dir() and arch.parent.is_dir()

def test_pdf_rendered_and_nonempty(tmp_path):
    out = pr.publish_report("slip", "slip_strict", "# Title\n\ntext **bold**\n",
                            date="2026-08-01", out_root=tmp_path, pdf=True)
    assert out["pdf_latest"] is not None
    assert out["pdf_latest"].exists() and out["pdf_latest"].stat().st_size > 1000
