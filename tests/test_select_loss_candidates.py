import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/gtm-loss-risk-report/scripts"))

def test_refusal_hits_detects_call_and_note_signals():
    import select_loss_candidates as slc
    calls = [{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
              'summary': 'The customer said the project was cancelled due to budget cuts.'}]
    notes = {'next_step': 'Customer decided not to purchase this quarter.',
             'next_steps_log': [], 'sa_next_steps': None, 'manager_notes': None, 'ae_notes': None}
    hits = slc.refusal_hits(calls, notes)
    assert any(h['source'] == 'call' for h in hits)
    assert any(h['source'] == 'note' for h in hits)

def test_build_surfaces_loss_and_technical_win_loss_notes(tmp_path, monkeypatch):
    import select_loss_candidates as slc
    fake_base = {'meta': {'candidates_total': 1}, 'candidates': [{
        'opportunity_id': '006TEST', 'geo': 'AMS', 'nacv': 1000.0,
        'calls': [], 'opp_notes': {'loss_notes': 'Lost on price', 'technical_win_loss_comments': None,
                                    'next_step': None, 'next_steps_log': [], 'sa_next_steps': None,
                                    'manager_notes': None, 'ae_notes': None},
    }]}
    monkeypatch.setattr(slc, 'get_base_candidates', lambda: (fake_base, True))
    monkeypatch.setattr(slc, 'OUT', tmp_path / 'loss_candidates.json')
    slc.build()
    out = json.loads((tmp_path / 'loss_candidates.json').read_text())
    assert out['candidates'][0]['loss_notes_populated'] is True
    assert out['candidates'][0]['technical_win_loss_populated'] is False
    assert out['meta']['with_loss_notes'] == 1
