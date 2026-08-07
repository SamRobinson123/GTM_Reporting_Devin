import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / ".claude" / "skills" / "gtm-risk-report" / "scripts"))
import render_vault as rv
import render_risk_report as rr

FIXTURES = ROOT / "tests" / "fixtures" / "risk"


def _view_model():
    candidates = json.loads((FIXTURES / "risk_candidates.json").read_text())
    judgments = json.loads((FIXTURES / "risk_judgments.json").read_text())
    return rr.build_view_model(judgments, candidates)


# ---- merge() -----------------------------------------------------------

def test_first_creation_seeds_user_section():
    out = rv.merge(None, "GENERATED-A")
    assert out == "GENERATED-A\n\n## My notes\n\n"


def test_user_text_below_end_marker_survives_byte_for_byte():
    tail = "\n\n## My notes\n\nSpoke to AE 8/7\ttabs and  spaces \xe2\x9c\x94\n```\ncode block\n```\n---\nno trailing newline"
    existing = f"OLD-HEAD\n{rv.END}{tail}"
    merged = rv.merge(existing, "NEW-HEAD")
    assert merged.endswith(tail)
    assert merged == f"NEW-HEAD{tail}"


def test_second_run_replaces_only_managed_head():
    tail = "\n\n## My notes\n\nmy original thought"
    first = rv.merge(None, f"GEN-1{rv.END}")
    # simulate a user editing the free space
    edited = first.replace("## My notes\n\n", "## My notes\n\nmy original thought")
    second = rv.merge(edited, f"GEN-2{rv.END}")
    assert second.endswith(tail)
    assert second.startswith("GEN-2")


def test_ten_runs_round_trip():
    tail = "\n\n## My notes\n\nnever touch this"
    doc = rv.merge(None, f"GEN-0{rv.END}")
    doc = doc.replace("## My notes\n\n", "## My notes\n\nnever touch this")
    for i in range(1, 11):
        doc = rv.merge(doc, f"GEN-{i}{rv.END}")
    assert doc.endswith(tail)
    assert doc.startswith("GEN-10")


def test_missing_end_marker_skips_and_warns():
    existing = "no markers here at all"
    assert rv.merge(existing, "GEN") is None


def test_duplicate_end_marker_skips_and_warns():
    existing = f"HEAD{rv.END}\n\n## My notes\n{rv.END} pasted again"
    assert rv.merge(existing, "GEN") is None


def test_user_text_containing_the_literal_end_marker_string():
    # a user who pastes the marker text into their own notes must not corrupt the file
    existing = f"HEAD{rv.END}\n\n## My notes\n\nI wrote {rv.END} in my notes once"
    assert rv.merge(existing, "GEN") is None


def test_unchanged_content_does_not_rewrite(tmp_path):
    p = tmp_path / "note.md"
    existing = f"HEAD{rv.END}\n\n## My notes\n"
    p.write_text(existing, encoding="utf-8")
    rv.write_if_changed(p, existing)
    mtime1 = p.stat().st_mtime_ns
    rv.write_if_changed(p, existing)
    mtime2 = p.stat().st_mtime_ns
    assert mtime1 == mtime2


# ---- emit_vault() -------------------------------------------------------

def test_no_vault_configured_returns_none_and_writes_nothing(tmp_path):
    vm = _view_model()
    result = rv.emit_vault(vm, date="2026-08-06", vault_root=None)
    assert result is None
    assert list(tmp_path.iterdir()) == []


def test_missing_vault_path_returns_none_and_does_not_create_it(tmp_path):
    ghost = tmp_path / "does-not-exist"
    vm = _view_model()
    result = rv.emit_vault(vm, date="2026-08-06", vault_root=ghost)
    assert result is None
    assert not ghost.exists()


def test_emit_creates_deal_and_run_notes(tmp_path):
    vm = _view_model()
    result = rv.emit_vault(vm, date="2026-08-06", vault_root=tmp_path)
    assert result is not None
    deals_dir = tmp_path / "GTM" / "Deals"
    run_dir = tmp_path / "GTM" / "Risk Reports"
    assert deals_dir.exists() and run_dir.exists()
    assert len(list(deals_dir.glob("*.md"))) == len(vm["deals"])
    assert (run_dir / "2026-08-06.md").exists()


def test_frontmatter_has_badges_and_tags(tmp_path):
    vm = _view_model()
    rv.emit_vault(vm, date="2026-08-06", vault_root=tmp_path)
    deal = next(d for d in vm["deals"] if d["opportunity_id"] == "OID1")
    note = rv.deal_note_path(tmp_path, deal).read_text(encoding="utf-8")
    assert "badges: [loss, competitive]" in note
    assert "gtm/risk/loss" in note
    assert "gtm/risk/competitive" in note


def test_history_accumulates_across_two_dates_and_hand_edit_survives(tmp_path):
    vm = _view_model()
    rv.emit_vault(vm, date="2026-08-06", vault_root=tmp_path)
    deal = next(d for d in vm["deals"] if d["opportunity_id"] == "OID1")
    p = rv.deal_note_path(tmp_path, deal)
    text = p.read_text(encoding="utf-8")
    edited = text.replace("## My notes\n\n", "## My notes\n\nMy own read on this deal.\n")
    p.write_text(edited, encoding="utf-8")

    rv.emit_vault(vm, date="2026-08-13", vault_root=tmp_path)
    final = p.read_text(encoding="utf-8")
    assert "My own read on this deal." in final
    assert final.count("2026-08-06") >= 1 and "2026-08-13" in final


def test_deal_absent_from_second_run_is_untouched(tmp_path):
    vm = _view_model()
    rv.emit_vault(vm, date="2026-08-06", vault_root=tmp_path)
    deal = next(d for d in vm["deals"] if d["opportunity_id"] == "OID1")
    p = rv.deal_note_path(tmp_path, deal)
    before = p.read_text(encoding="utf-8")
    before_mtime = p.stat().st_mtime_ns

    vm2 = {**vm, "deals": []}
    rv.emit_vault(vm2, date="2026-08-13", vault_root=tmp_path)

    after = p.read_text(encoding="utf-8")
    assert after == before
    assert p.stat().st_mtime_ns == before_mtime


def test_account_rename_renames_note_instead_of_duplicating(tmp_path):
    vm = _view_model()
    rv.emit_vault(vm, date="2026-08-06", vault_root=tmp_path)
    deal = next(d for d in vm["deals"] if d["opportunity_id"] == "OID1")
    old_path = rv.deal_note_path(tmp_path, deal)
    old_text = old_path.read_text(encoding="utf-8")
    edited = old_text.replace("## My notes\n\n", "## My notes\n\nkeep me\n")
    old_path.write_text(edited, encoding="utf-8")

    renamed_deal = {**deal, "account_name": "Meridian Health Systems (Renamed)"}
    vm2 = {**vm, "deals": [renamed_deal if d["opportunity_id"] == "OID1" else d for d in vm["deals"]]}
    rv.emit_vault(vm2, date="2026-08-13", vault_root=tmp_path)

    new_path = rv.deal_note_path(tmp_path, renamed_deal)
    assert not old_path.exists()
    assert new_path.exists()
    assert "keep me" in new_path.read_text(encoding="utf-8")
    assert len(list((tmp_path / "GTM" / "Deals").glob("*.md"))) == 1


def test_history_older_than_five_runs_is_collapsed(tmp_path):
    vm = _view_model()
    for i in range(7):
        rv.emit_vault(vm, date=f"2026-01-{i + 1:02d}", vault_root=tmp_path)
    deal = next(d for d in vm["deals"] if d["opportunity_id"] == "OID1")
    note = rv.deal_note_path(tmp_path, deal).read_text(encoding="utf-8")
    assert "<details>" in note
