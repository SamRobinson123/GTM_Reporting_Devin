import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from weekly_brief import load_reports, render_weekly_brief

SLIP = ("Subject: Slip-Risk — 2 deals ($20) dated this quarter\n\n"
        "## AMS\n\n### 1. Acme — 006AAAAAAAAAAAAAAA · $20 · (explicit)\n- slipping\n")
LOSS = ("Subject: Loss-Risk — 1 deal ($10) dying\n\n"
        "## EMEA\n\n### 1. Globex — 006BBBBBBBBBBBBBBB · $10 · 🔴\n- lost\n")


def _write(tmp_path, folder, stem, text):
    p = tmp_path / "reports" / folder / "latest"
    p.mkdir(parents=True, exist_ok=True)
    (p / f"{stem}.md").write_text(text, encoding="utf-8")


def test_load_reports_only_returns_published(tmp_path):
    _write(tmp_path, "slip", "slip_strict", SLIP)
    assert set(load_reports(out_root=tmp_path)) == {"slip"}


def test_brief_is_one_self_contained_file(tmp_path):
    shot = tmp_path / "cov.png"
    shot.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    written = render_weekly_brief({"slip": SLIP, "loss": LOSS}, {"coverage": shot},
                                  out_root=tmp_path, date="2026-08-03")
    html = written["latest"].read_text(encoding="utf-8")
    assert written["archive"].name == "gtm_weekly_brief_2026-08-03.html"
    assert html == written["archive"].read_text(encoding="utf-8")
    assert 'src="data:image/png;base64,' in html
    assert 'src="output' not in html and "<script" not in html
    for expected in ("2 deals ($20)", "1 deal ($10)", 'id="slip"', 'id="loss"', "Acme", "Globex"):
        assert expected in html
    assert 'id="competitive"' not in html


def test_brief_notes_missing_dashboard_visuals(tmp_path):
    written = render_weekly_brief({"slip": SLIP}, {}, out_root=tmp_path)
    html = written["latest"].read_text(encoding="utf-8")
    assert "Dashboard visuals unavailable" in html
    assert "data:image/png" not in html
