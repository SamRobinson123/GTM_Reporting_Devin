import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def _fake_base(calls, opp_notes_overrides=None):
    notes = {'next_step': None, 'next_steps_log': [], 'next_steps_last_updated': None,
              'sa_next_steps': None, 'manager_notes': None, 'ae_notes': None,
              'competitive_environment_notes': None, 'description': None,
              'loss_notes': None, 'technical_win_loss_comments': None}
    notes.update(opp_notes_overrides or {})
    return {'meta': {'candidates_total': 1, 'quarter': 'Q3 FY26'},
            'candidates': [{'opportunity_id': '006TEST', 'geo': 'AMS', 'nacv': 1000.0,
                             'calls': calls, 'opp_notes': notes}]}

def test_slip_build_adds_triage_and_writes(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / ".claude/skills/gtm-slip-risk-report/scripts"))
    import select_slip_candidates as ssc
    fake = _fake_base([{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
                         'summary': 'They said they will close next quarter.'}])
    monkeypatch.setattr(ssc, 'get_base_candidates', lambda: (fake, True))
    monkeypatch.setattr(ssc, 'OUT', tmp_path / 'slip_candidates.json')
    ssc.build()
    out = json.loads((tmp_path / 'slip_candidates.json').read_text())
    assert out['candidates'][0]['slip_timing_hits']
    assert out['meta']['candidates_with_timing_hit'] == 1

def test_competitive_build_adds_triage_and_writes(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / ".claude/skills/gtm-competitive-risk-report/scripts"))
    import select_competitive_candidates as scc
    fake = _fake_base([{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
                         'summary': 'The customer prefers Katalon because it is cheaper.'}])
    monkeypatch.setattr(scc, 'get_base_candidates', lambda: (fake, True))
    monkeypatch.setattr(scc, 'OUT', tmp_path / 'competitive_candidates.json')
    scc.build()
    out = json.loads((tmp_path / 'competitive_candidates.json').read_text())
    assert 'Katalon' in out['candidates'][0]['competitors_named']
    assert out['meta']['with_competitor_hit'] == 1
