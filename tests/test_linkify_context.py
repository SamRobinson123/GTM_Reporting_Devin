import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import linkify_context as lc


def _root(tmp_path):
    root = tmp_path / "context"
    (root / "tables").mkdir(parents=True)
    (root / "sql").mkdir(parents=True)
    (root / "analysis").mkdir(parents=True)
    (root / "tables" / "opportunity.md").write_text("# Opportunity\n", encoding="utf-8")
    (root / "sql" / "conventions.md").write_text("# Conventions\n", encoding="utf-8")
    return root


def test_root_relative_ref_in_subdir_gets_dotdot_target(tmp_path):
    root = _root(tmp_path)
    src = root / "analysis" / "coverage-curve.md"
    src.write_text("See `tables/opportunity.md` for the fields.", encoding="utf-8")
    lc.linkify_file(src, root)
    text = src.read_text(encoding="utf-8")
    assert "[`tables/opportunity.md`](../tables/opportunity.md)" in text


def test_display_text_preserved_verbatim(tmp_path):
    root = _root(tmp_path)
    src = root / "sql" / "patterns.md"
    src.write_text("Requires `sql/conventions.md` first.", encoding="utf-8")
    lc.linkify_file(src, root)
    text = src.read_text(encoding="utf-8")
    assert "`sql/conventions.md`" in text
    assert "[`sql/conventions.md`]" in text


def test_same_dir_ref_uses_bare_relative_target(tmp_path):
    root = _root(tmp_path)
    src = root / "sql" / "patterns.md"
    src.write_text("Requires `sql/conventions.md` first.", encoding="utf-8")
    lc.linkify_file(src, root)
    text = src.read_text(encoding="utf-8")
    assert "](conventions.md)" in text


def test_idempotent_on_second_run(tmp_path):
    root = _root(tmp_path)
    src = root / "analysis" / "coverage-curve.md"
    src.write_text("See `tables/opportunity.md` for the fields.", encoding="utf-8")
    lc.linkify_file(src, root)
    once = src.read_text(encoding="utf-8")
    lc.linkify_file(src, root)
    twice = src.read_text(encoding="utf-8")
    assert once == twice
    assert twice.count("](../tables/opportunity.md)") == 1


def test_skips_inside_code_fence(tmp_path):
    root = _root(tmp_path)
    src = root / "sql" / "patterns.md"
    src.write_text("```\n`sql/conventions.md` in a fence\n```\nReal ref: `sql/conventions.md`", encoding="utf-8")
    lc.linkify_file(src, root)
    text = src.read_text(encoding="utf-8")
    assert "```\n`sql/conventions.md` in a fence\n```" in text
    assert "[`sql/conventions.md`](conventions.md)" in text


def test_skips_nonexistent_target(tmp_path):
    root = _root(tmp_path)
    src = root / "sql" / "patterns.md"
    src.write_text("See `SKILL.md` for the workflow.", encoding="utf-8")
    lc.linkify_file(src, root)
    text = src.read_text(encoding="utf-8")
    assert text == "See `SKILL.md` for the workflow."


def test_anchor_fragment_preserved(tmp_path):
    root = _root(tmp_path)
    src = root / "sql" / "patterns.md"
    src.write_text("See `tables/opportunity.md#stage-values`.", encoding="utf-8")
    lc.linkify_file(src, root)
    text = src.read_text(encoding="utf-8")
    assert "[`tables/opportunity.md#stage-values`](../tables/opportunity.md#stage-values)" in text
