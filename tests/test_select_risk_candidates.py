import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude/skills/gtm-risk-report/scripts"))
import select_risk_candidates as src


def _fake_base(calls, opp_notes_overrides=None):
    notes = {'next_step': None, 'next_steps_log': [], 'next_steps_last_updated': None,
              'sa_next_steps': None, 'manager_notes': None, 'ae_notes': None,
              'competitive_environment_notes': None, 'description': None,
              'loss_notes': None, 'technical_win_loss_comments': None}
    notes.update(opp_notes_overrides or {})
    return {'meta': {'candidates_total': 1, 'quarter': 'Q3 FY26'},
            'candidates': [{'opportunity_id': '006TEST', 'geo': 'AMS', 'nacv': 1000.0,
                             'calls': calls, 'opp_notes': notes}]}


def _build(tmp_path, monkeypatch, fake):
    monkeypatch.setattr(src, 'get_base_candidates', lambda: (fake, True))
    monkeypatch.setattr(src, 'OUT', tmp_path / 'risk_candidates.json')
    src.build()
    return json.loads((tmp_path / 'risk_candidates.json').read_text())


def test_slip_triage_from_calls(tmp_path, monkeypatch):
    fake = _fake_base([{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
                         'summary': 'They said they will close next quarter.'}])
    out = _build(tmp_path, monkeypatch, fake)
    assert out['candidates'][0]['slip_timing_hits']
    assert out['meta']['candidates_with_timing_hit'] == 1


def test_competitive_triage_names_rival(tmp_path, monkeypatch):
    fake = _fake_base([{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
                         'summary': 'The customer prefers Katalon because it is cheaper.'}])
    out = _build(tmp_path, monkeypatch, fake)
    assert 'Katalon' in out['candidates'][0]['competitors_named']
    assert out['meta']['with_competitor_hit'] == 1


def test_diy_triage(tmp_path, monkeypatch):
    fake = _fake_base([{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
                         'summary': 'Our platform team will build it in-house.'}])
    out = _build(tmp_path, monkeypatch, fake)
    assert out['candidates'][0]['diy_hits']
    assert out['meta']['with_diy_hit'] == 1


def test_refusal_hits_detects_call_and_note_signals():
    calls = [{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
              'summary': 'The customer said the project was cancelled due to budget cuts.'}]
    notes = {'next_step': 'Customer decided not to purchase this quarter.',
             'next_steps_log': [], 'sa_next_steps': None, 'manager_notes': None, 'ae_notes': None,
             'competitive_environment_notes': None}
    hits = src.refusal_hits(calls, notes)
    assert any(h['source'] == 'call' for h in hits)
    assert any(h['source'] == 'note' for h in hits)


def test_build_surfaces_loss_and_technical_win_loss_notes(tmp_path, monkeypatch):
    fake = _fake_base([], {'loss_notes': 'Lost on price', 'technical_win_loss_comments': None})
    out = _build(tmp_path, monkeypatch, fake)
    assert out['candidates'][0]['loss_notes_populated'] is True
    assert out['candidates'][0]['technical_win_loss_populated'] is False
    assert out['meta']['with_loss_notes'] == 1


def test_notes_scan_covers_competitive_environment_notes_for_refusal():
    """Pins the normalization decision: a refusal line in competitive_environment_notes must
    be picked up, which the old loss script's refusal_hits did not scan."""
    notes = {'next_step': None, 'next_steps_log': [], 'sa_next_steps': None, 'manager_notes': None,
             'ae_notes': None, 'competitive_environment_notes': 'IT decided not to move forward with us.'}
    hits = src.refusal_hits([], notes)
    assert any(h['field'] == 'competitive_environment_notes' for h in hits)


def test_one_deal_gets_all_seven_triage_fields(tmp_path, monkeypatch):
    """The point of the merge: a single deal's calls+notes are scanned once and classified
    against all three rubrics in the same pass, surfacing every triage field at once."""
    calls = [{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
              'summary': ("They'll close next quarter, and honestly the team is leaning to "
                          "Katalon or just building their own Playwright suite. Leadership "
                          "decided not to move forward this year.")}]
    fake = _fake_base(calls, {
        'manager_notes': 'Push to Q1 next fiscal year is likely.',
        'loss_notes': 'Prospect signed intent with a rival.',
    })
    out = _build(tmp_path, monkeypatch, fake)
    cand = out['candidates'][0]
    assert cand['slip_timing_hits']
    assert cand['notes_timing_hits']
    assert cand['competitor_hits']
    assert cand['diy_hits']
    assert cand['refusal_hits']
    assert cand['loss_notes_populated'] is True
    assert cand['technical_win_loss_populated'] is False
    assert cand['triaged'] is True


def test_untriaged_deal_marked_false(tmp_path, monkeypatch):
    fake = _fake_base([{'call_time': '2026-07-01 00:00:00', 'clari_url': 'x',
                         'summary': 'Great call, customer is excited about the rollout timeline.'}])
    out = _build(tmp_path, monkeypatch, fake)
    cand = out['candidates'][0]
    assert cand['slip_timing_hits'] == []
    assert cand['notes_timing_hits'] == []
    assert cand['competitor_hits'] == []
    assert cand['diy_hits'] == []
    assert cand['refusal_hits'] == []
    assert cand['loss_notes_populated'] is False
    assert cand['technical_win_loss_populated'] is False
    assert cand['triaged'] is False


def test_no_cross_skill_sys_path_hack():
    """Regression guard: the old select_loss_candidates.py inserted the competitive skill's
    scripts dir onto sys.path to import competitor_hits/diy_hits. The merged module owns all
    regex tables directly and must not need that hack."""
    src_text = Path(src.__file__).read_text()
    assert 'gtm-competitive-risk-report' not in src_text
