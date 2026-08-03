"""
Assemble slip-risk candidates from the shared base pull (pipeline/gtm_shared_candidates.py):
OPEN opportunities whose CloseDate lands in the CURRENT fiscal quarter, with every call summary
and AE/SFDC note field attached. The *semantic* judgement -- does the most recent call or note
explicitly say the customer won't close this quarter -- is deliberately NOT done here; that's the
skill's job. This script only adds slip-specific triage on top of the shared candidates.

Output: output/data/slip/slip_candidates.json
Run: python .claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py
Needs VPN + `az login`. Falls back to the cached JSON if the live pull fails (via the shared module).
"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'pipeline'))
from gtm_shared_candidates import get_base_candidates
from publish_report import data_path

OUT = data_path('slip', 'slip_candidates.json')

# "Closes later than this quarter" phrasing -- a TRIAGE aid for the judgment step, never the
# decision. Tuned to fire on later-timeframe language, not in-quarter dates.
_TIMING = re.compile(
    r'(20(2[7-9]|[3-9]\d)|next year|next quarter|next fiscal|next[- ]fiscal year|next fy|fy ?2[7-9]|'
    r'following (year|quarter)|early 202[7-9]|mid[- ]?next year|after (the|their) fiscal year|'
    r'upcoming fiscal year|end of 202[7-9]|q[14] ?202[7-9]|beyond (this|the current) quarter|'
    r'not (closing |going to close )?(this|in the current) quarter|push(ed)? (out|to|back)|'
    r'postpone|delayed? (to|until)|on hold|paused|next budget|next[- ]year budget)', re.I)

def _timing_hits(calls):
    hits = []
    for c in calls:
        for sent in re.split(r'(?<=[.])\s+', c['summary'] or ''):
            if _TIMING.search(sent):
                hits.append({'call_time': c['call_time'], 'snippet': sent.strip()[:280]})
    return hits

_NOTE_TIMING_FLAT = ('next_step', 'sa_next_steps', 'manager_notes', 'ae_notes', 'competitive_environment_notes')

def _notes_timing_hits(notes):
    hits = []
    for e in notes.get('next_steps_log') or []:
        for line in re.split(r'(?<=[.])\s+', e['text']):
            line = line.strip()
            if line and _TIMING.search(line):
                hits.append({'field': 'next_steps_history', 'date': e['date'], 'snippet': line[:280]})
    for key in _NOTE_TIMING_FLAT:
        txt = notes.get(key)
        if not txt:
            continue
        date = notes.get('next_steps_last_updated') if key == 'next_step' else None
        for line in re.split(r'[\r\n]+|(?<=[.])\s+', txt):
            line = line.strip()
            if line and _TIMING.search(line):
                hits.append({'field': key, 'date': date, 'snippet': line[:280]})
    return hits

def build():
    base, fresh = get_base_candidates()
    cands = []
    for c in base['candidates']:
        cands.append({
            **c,
            'slip_timing_hits': _timing_hits(c['calls']),
            'notes_timing_hits': _notes_timing_hits(c['opp_notes']),
        })
    cands.sort(key=lambda c: (c['geo'], -c['nacv']))
    meta = {**base['meta'],
            'candidates_with_timing_hit': sum(1 for c in cands if c['slip_timing_hits']),
            'candidates_with_notes_timing_hit': sum(1 for c in cands if c['notes_timing_hits'])}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({'meta': meta, 'candidates': cands}, indent=2, default=str))
    print(json.dumps(meta, indent=2))
    print(f"\nWrote {len(cands)} candidates -> {OUT}")

if __name__ == '__main__':
    build()
