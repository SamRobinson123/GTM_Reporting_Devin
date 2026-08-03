import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from render_dashboard import render_dashboard

def test_render_dashboard_writes_four_files(tmp_path):
    reports = {
        'slip': "Subject: Slip-Risk — 1 deal ($10) test\n\n### 1. Acme — 006AAAAAAAAAAAAAAA · $10 · x\n- a\n",
        'loss': "Subject: Loss-Risk — 1 deal ($10) test\n\n### 1. Acme — 006AAAAAAAAAAAAAAA · $10 · y\n- b\n",
        'competitive': "Subject: Competitive-Risk — 0 deals\n\nNo deals.\n",
    }
    written = render_dashboard(reports, out_root=tmp_path)
    assert set(written.keys()) == {'slip', 'loss', 'competitive', 'index'}
    for p in written.values():
        assert p.exists()

def test_cross_link_injected_both_directions(tmp_path):
    reports = {
        'slip': "### 1. Acme — 006AAAAAAAAAAAAAAA · $10 · x\n- a\n",
        'loss': "### 1. Acme — 006AAAAAAAAAAAAAAA · $10 · y\n- b\n",
        'competitive': "No deals.\n",
    }
    written = render_dashboard(reports, out_root=tmp_path)
    slip_html = written['slip'].read_text(encoding='utf-8')
    loss_html = written['loss'].read_text(encoding='utf-8')
    assert 'loss.html#006AAAAAAAAAAAAAAA' in slip_html
    assert 'slip.html#006AAAAAAAAAAAAAAA' in loss_html
    assert 'id="006AAAAAAAAAAAAAAA"' in slip_html

def test_index_lists_all_report_headlines(tmp_path):
    reports = {
        'slip': "Subject: Slip-Risk — 2 deals ($20) test\n\nNo deals.\n",
        'loss': "Subject: Loss-Risk — 1 deal ($10) test\n\nNo deals.\n",
        'competitive': "Subject: Competitive-Risk — 3 deals ($30) test\n\nNo deals.\n",
    }
    written = render_dashboard(reports, out_root=tmp_path)
    index_html = written['index'].read_text(encoding='utf-8')
    assert "2 deals ($20)" in index_html
    assert "1 deal ($10)" in index_html
    assert "3 deals ($30)" in index_html

def test_partial_render_does_not_link_nonexistent_pages(tmp_path):
    """Regression: rendering only 'loss' before slip/competitive have ever been rendered must not
    produce a nav link to slip.html/competitive.html, which would 404 (the original bug)."""
    written = render_dashboard({'loss': "Subject: Loss-Risk — 0 deals\n\nNo deals.\n"}, out_root=tmp_path)
    loss_html = written['loss'].read_text(encoding='utf-8')
    index_html = written['index'].read_text(encoding='utf-8')
    assert 'slip.html' not in loss_html
    assert 'competitive.html' not in loss_html
    assert 'slip.html' not in index_html
    assert 'competitive.html' not in index_html
    assert 'loss.html' in loss_html and 'loss.html' in index_html

def test_later_partial_render_still_links_earlier_pages(tmp_path):
    """Once slip.html exists from an earlier call, a later call rendering only 'loss' should still
    link to the existing slip.html rather than dropping it."""
    render_dashboard({'slip': "Subject: Slip-Risk — 0 deals\n\nNo deals.\n"}, out_root=tmp_path)
    written = render_dashboard({'loss': "Subject: Loss-Risk — 0 deals\n\nNo deals.\n"}, out_root=tmp_path)
    loss_html = written['loss'].read_text(encoding='utf-8')
    index_html = written['index'].read_text(encoding='utf-8')
    assert 'slip.html' in loss_html
    assert 'slip.html' in index_html
    assert '(from a previous run)' in index_html
