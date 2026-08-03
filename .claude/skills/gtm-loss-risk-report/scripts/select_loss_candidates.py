"""
Assemble loss-risk candidates from the shared base pull (pipeline/gtm_shared_candidates.py).
Reuses competitive-risk's rival/build-in-house triage (imported, not duplicated) and adds a new,
loss-specific triage:
  - refusal_hits         : sentences/notes stating the customer will NOT buy, for any reason
  - loss_notes_populated / technical_win_loss_populated : reps' own pre-emptive loss reasoning,
    surfaced whenever either SFDC field has content on a still-open deal
The semantic judgement -- has a competitor mention hardened into a DECISION, or is there a real
refusal signal -- is the skill's job, not this script's. See SKILL.md.

Output: output/data/loss/loss_candidates.json
Run needs VPN + `az login`; cached fallback via the shared module.
"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'pipeline'))
sys.path.insert(0, str(ROOT / '.claude' / 'skills' / 'gtm-competitive-risk-report' / 'scripts'))
from gtm_shared_candidates import get_base_candidates
from publish_report import data_path
from select_competitive_candidates import competitor_hits, diy_hits  # reused, not duplicated

OUT = data_path('loss', 'loss_candidates.json')

_REFUSAL = re.compile(
    r"not mov(e|ing) forward|no longer (a )?priorit|project (was |is )?cancel?led|"
    r"budget (was |got |has been )?cut|decided not to (purchase|buy|move forward|proceed)|"
    r"go(ing)? (a )?different direction|walk(ing|ed)? away|not going to (buy|purchase|sign)|"
    r"chose (another|a different) vendor|selected (another|a different) vendor|"
    r"went with (a )?competitor|lost (the deal|this )?to |no interest in (moving forward|proceeding)|"
    r"put(ting)? (this|it) on ice|shelv(ed|ing) the project|no longer (in the )?budget", re.I)

def _sentences(text):
    return re.split(r'(?<=[.])\s+', text or '')

def refusal_hits(calls, notes):
    hits = []
    for c in calls:
        for sent in _sentences(c['summary']):
            if _REFUSAL.search(sent):
                hits.append({'source': 'call', 'call_time': c['call_time'], 'snippet': sent.strip()[:280]})
    for e in notes.get('next_steps_log') or []:
        for line in re.split(r'(?<=[.])\s+', e['text']):
            line = line.strip()
            if line and _REFUSAL.search(line):
                hits.append({'source': 'note', 'field': 'next_steps_history', 'date': e['date'],
                             'snippet': line[:280]})
    for key in ('next_step', 'sa_next_steps', 'manager_notes', 'ae_notes'):
        txt = notes.get(key)
        if not txt:
            continue
        for line in re.split(r'[\r\n]+|(?<=[.])\s+', txt):
            line = line.strip()
            if line and _REFUSAL.search(line):
                hits.append({'source': 'note', 'field': key, 'date': None, 'snippet': line[:280]})
    return hits

def build():
    base, fresh = get_base_candidates()
    cands = []
    for c in base['candidates']:
        comp = competitor_hits(c['calls'])
        diy = diy_hits(c['calls'])
        notes = c['opp_notes']
        refusal = refusal_hits(c['calls'], notes)
        cands.append({
            **c,
            'competitors_named': sorted({n for h in comp for n in h['competitors']}),
            'competitor_hits': comp,
            'diy_hits': diy,
            'refusal_hits': refusal,
            'loss_notes_populated': bool(notes.get('loss_notes')),
            'technical_win_loss_populated': bool(notes.get('technical_win_loss_comments')),
        })
    cands.sort(key=lambda c: (c['geo'], -c['nacv']))
    meta = {**base['meta'],
            'with_competitor_hit': sum(1 for c in cands if c['competitor_hits']),
            'with_refusal_hit': sum(1 for c in cands if c['refusal_hits']),
            'with_loss_notes': sum(1 for c in cands if c['loss_notes_populated']),
            'with_technical_win_loss_notes': sum(1 for c in cands if c['technical_win_loss_populated'])}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({'meta': meta, 'candidates': cands}, indent=2, default=str))
    print(json.dumps(meta, indent=2))
    print(f"\nWrote {len(cands)} candidates -> {OUT}")

if __name__ == '__main__':
    build()
