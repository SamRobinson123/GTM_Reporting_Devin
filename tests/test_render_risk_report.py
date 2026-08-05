import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import render_risk_report as rr  # noqa: E402
from validate_judgments import ValidationError  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "risk"


def _load_fixtures():
    candidates = json.loads((FIXTURES / "risk_candidates.json").read_text())
    judgments = json.loads((FIXTURES / "risk_judgments.json").read_text())
    return candidates, judgments


def test_highlight_exact_substring_is_marked():
    context = "We selected Katalon after the bake-off."
    result = rr._render_context_html(context, [{"text": "selected Katalon", "nth": 1}],
                                     "loss", [], "OID")
    assert '<mark class="hl-loss">selected Katalon</mark>' in result


def test_highlight_whitespace_tolerant_fallback():
    context = "We  selected   Katalon after the bake-off."
    warnings = []
    result = rr._render_context_html(context, [{"text": "selected Katalon", "nth": 1}],
                                     "loss", warnings, "OID")
    assert "<mark" in result
    assert any("whitespace-tolerant" in w for w in warnings)


def test_highlight_unresolvable_warns_and_does_not_corrupt():
    context = "Nothing relevant is said here."
    warnings = []
    result = rr._render_context_html(context, [{"text": "selected Katalon", "nth": 1}],
                                     "loss", warnings, "OID")
    assert "<mark" not in result
    assert result == "Nothing relevant is said here."
    assert any("unresolved" in w for w in warnings)


def test_highlight_nth_occurrence():
    context = "Katalon came up. Later, Katalon came up again."
    result = rr._render_context_html(context, [{"text": "Katalon", "nth": 2}],
                                     "competitive", [], "OID")
    # second occurrence marked, first is not
    assert result.index('<mark class="hl-comp">Katalon</mark>') > result.index("Katalon came up.")
    assert result.count('<mark') == 1


def test_html_escaping_before_marking():
    context = "The rep said <script>bad</script> & selected Katalon anyway."
    result = rr._render_context_html(context, [{"text": "selected Katalon", "nth": 1}],
                                     "loss", [], "OID")
    assert "<script>" not in result
    assert "&lt;script&gt;" in result
    assert '<mark class="hl-loss">selected Katalon</mark>' in result


def test_output_is_self_contained(tmp_path):
    candidates, judgments = _load_fixtures()
    result = rr.render_risk_report(judgments=judgments, candidates=candidates, timepoints=[],
                                   out_root=tmp_path, date="2026-08-05", strict=True)
    text = result["latest"].read_text(encoding="utf-8")
    import re
    # only check static (non-template-literal) src/href attributes -- the embedded JS source
    # legitimately contains href="${...}" template syntax that isn't a real URL until the
    # browser evaluates it.
    static_refs = re.findall(r'(?:src|href)="((?:(?!\$\{)[^"])+)"', text)
    for ref in static_refs:
        assert ref.startswith("data:") or ref.startswith("https://fonts."), ref
    assert "data:image/png;base64," in text


def test_writes_latest_and_dated_archive(tmp_path):
    candidates, judgments = _load_fixtures()
    result = rr.render_risk_report(judgments=judgments, candidates=candidates, timepoints=[],
                                   out_root=tmp_path, date="2026-08-05", strict=True)
    assert result["latest"] == tmp_path / "reports" / "risk" / "latest" / "risk_report.html"
    assert result["archive"] == tmp_path / "reports" / "risk" / "archive" / "2026-08-05" / "risk_report_2026-08-05.html"
    assert result["latest"].read_text(encoding="utf-8") == result["archive"].read_text(encoding="utf-8")


def test_multi_badge_deal_renders_one_row_three_blocks(tmp_path):
    candidates, judgments = _load_fixtures()
    vm = rr.build_view_model(judgments, candidates)
    oid1 = next(d for d in vm["deals"] if d["opportunity_id"] == "OID1")
    assert set(oid1["badges"]) == {"loss", "competitive"}
    assert len(oid1["badges"]) == 2
    # three evidence items total across its two flagged badges
    assert len(oid1["evidence"]) == 3


def test_missing_timepoints_degrades(tmp_path):
    candidates, judgments = _load_fixtures()
    result = rr.render_risk_report(judgments=judgments, candidates=candidates, timepoints=[],
                                   out_root=tmp_path, date="2026-08-05", strict=True)
    text = result["latest"].read_text(encoding="utf-8")
    assert "timepoints" in text  # payload key present even when empty


def test_refuses_to_render_on_validation_error(tmp_path):
    candidates, judgments = _load_fixtures()
    broken = json.loads(json.dumps(judgments))
    del broken["deals"][0]["verdicts"]["competitive"]  # triaged deal missing a rubric
    try:
        rr.render_risk_report(judgments=broken, candidates=candidates, timepoints=[],
                              out_root=tmp_path, date="2026-08-05", strict=True)
        assert False, "expected ValidationError"
    except ValidationError:
        pass
    # non-strict still renders, with warnings
    result = rr.render_risk_report(judgments=broken, candidates=candidates, timepoints=[],
                                   out_root=tmp_path / "nonstrict", date="2026-08-05", strict=False)
    assert result["latest"].exists()
    assert result["warnings"]


def test_view_model_kpis():
    candidates, judgments = _load_fixtures()
    vm = rr.build_view_model(judgments, candidates)
    k = vm["kpis"]
    assert k["deals_flagged"] == 1
    assert k["by_badge"] == {"slip": 0, "loss": 1, "competitive": 1}
    assert k["multi_risk"] == 1
    assert k["nacv_flagged"] == 410000.0
    assert k["nacv_total"] == 410000.0 + 255000.0
