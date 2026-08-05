import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from weekly_brief import load_reports, render_weekly_brief
from publish_report import data_path

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "risk"


def _write_risk_fixtures(tmp_path):
    candidates = json.loads((FIXTURES / "risk_candidates.json").read_text())
    judgments = json.loads((FIXTURES / "risk_judgments.json").read_text())
    data_path("risk", "risk_candidates.json", out_root=tmp_path).write_text(json.dumps(candidates))
    data_path("risk", "risk_judgments.json", out_root=tmp_path).write_text(json.dumps(judgments))


def test_load_reports_only_returns_published(tmp_path):
    assert load_reports(out_root=tmp_path) == {}
    _write_risk_fixtures(tmp_path)
    reports = load_reports(out_root=tmp_path)
    assert set(reports) == {"risk"}
    assert reports["risk"]["kpis"]["deals_flagged"] == 1


def test_brief_is_one_self_contained_file(tmp_path):
    _write_risk_fixtures(tmp_path)
    shot = tmp_path / "cov.png"
    shot.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    reports = load_reports(out_root=tmp_path)
    written = render_weekly_brief(reports, {"coverage": shot}, out_root=tmp_path, date="2026-08-05")
    html = written["latest"].read_text(encoding="utf-8")
    assert written["archive"].name == "gtm_weekly_brief_2026-08-05.html"
    assert html == written["archive"].read_text(encoding="utf-8")
    assert 'src="data:image/png;base64,' in html
    assert 'src="output' not in html
    for expected in ('id="risk"', "Meridian Health Systems", "risk_report.html"):
        assert expected in html


def test_brief_notes_missing_dashboard_visuals(tmp_path):
    written = render_weekly_brief({}, {}, out_root=tmp_path)
    html = written["latest"].read_text(encoding="utf-8")
    assert "Dashboard visuals unavailable" in html
    assert "data:image/png" not in html


def test_brief_notes_missing_risk_report(tmp_path):
    written = render_weekly_brief({}, {}, out_root=tmp_path)
    html = written["latest"].read_text(encoding="utf-8")
    assert "Risk report unavailable" in html
