"""
Assemble risk candidates from the shared base pull (pipeline/gtm_shared_candidates.py):
OPEN opportunities whose CloseDate lands in the CURRENT fiscal quarter, with every call summary
and AE/SFDC note field attached. This script computes the union of all three risk skills'
triage fields on every candidate in one pass -- slip timing, competitor/DIY mentions, and
refusal signals -- so the deal only needs its calls and notes read once. The *semantic*
judgement -- does this actually rise to a slip / loss / competitive risk -- is deliberately NOT
done here; that's the skill's job. This script only adds triage aids on top of the shared
candidates.

Output: output/data/risk/risk_candidates.json
Run: python .claude/skills/gtm-risk-report/scripts/select_risk_candidates.py
Needs VPN + `az login`. Falls back to the cached JSON if the live pull fails (via the shared module).
"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'pipeline'))
from gtm_shared_candidates import get_base_candidates
from publish_report import data_path

OUT = data_path('risk', 'risk_candidates.json')

# --- slip: "closes later than this quarter" phrasing -- a TRIAGE aid for the judgment step,
# never the decision. Tuned to fire on later-timeframe language, not in-quarter dates. ---
_TIMING = re.compile(
    r'(20(2[7-9]|[3-9]\d)|next year|next quarter|next fiscal|next[- ]fiscal year|next fy|fy ?2[7-9]|'
    r'following (year|quarter)|early 202[7-9]|mid[- ]?next year|after (the|their) fiscal year|'
    r'upcoming fiscal year|end of 202[7-9]|q[14] ?202[7-9]|beyond (this|the current) quarter|'
    r'not (closing |going to close )?(this|in the current) quarter|push(ed)? (out|to|back)|'
    r'postpone|delayed? (to|until)|on hold|paused|next budget|next[- ]year budget)', re.I)

# --- competitive: rival tools + build-in-house intent. ---
_COMPETITORS = {
    'Selenium': r'selenium', 'Playwright': r'playwright', 'Cypress': r'cypress', 'Appium': r'appium',
    'Katalon': r'\b[ck]atal[oa]n', 'UFT': r'\buft\b|micro focus|quicktest', 'OpenText': r'open ?text',
    'TestComplete': r'test ?complete', 'Ranorex': r'ran?orex|renorex', 'Leapwork': r'leap ?work',
    'Eggplant': r'eggplant|keysight', 'ACCELQ': r'accelq', 'UiPath': r'ui ?path',
    'mabl': r'\bmabl\b', 'Functionize': r'functionize', 'testRigor': r'test ?rigor',
    'Applitools': r'applitools', 'BugBug': r'bugbug', 'Worksoft': r'work ?soft',
    'Panaya': r'panaya', 'Basis Technologies': r'basis technolog|testimony',
    'JMeter': r'j ?meter', 'k6': r'\bk6\b', 'Gatling': r'gatling', 'LoadRunner': r'load ?runner',
    'BlazeMeter': r'blaze ?meter', 'Locust': r'\blocust\b',
    'Xray': r'\bx-?ray\b', 'Zephyr': r'zephyr', 'TestRail': r'test ?rail', 'PractiTest': r'practitest',
    'BrowserStack': r'browser ?stack', 'Sauce Labs': r'sauce ?labs?', 'LambdaTest': r'lambda ?test',
    'Perfecto': r'perfecto', 'QuerySurge': r'query ?surge', 'iCEDQ': r'icedq', 'Datagaps': r'datagaps',
    'Monte Carlo': r'monte ?carlo', 'Great Expectations': r'great expectations',
    'Codecov': r'codecov', 'Launchable': r'launchable', 'SmartBear': r'smart ?bear|soap ?ui',
}
_COMPILED = {name: re.compile(pat, re.I) for name, pat in _COMPETITORS.items()}

_DIY = re.compile(
    r"build(ing)? (our|their|its|out) own|in[- ]house|home[- ]?grown|roll(ing)? (our|their) own|"
    r"our own (framework|tool|solution|automation|suite|scripts?|harness)|maintain (it|them)? ?"
    r"(ourselves|themselves|in[- ]house)|internal (qe|quality[- ]engineering|sdet|automation|"
    r"platform|dev) team|do(ing)? it (internally|in[- ]house|ourselves|manually)|"
    r"keep(ing)? (doing )?(it )?manual|develop(ing)? (our|their) own|build it (ourselves|themselves)|"
    r"custom (framework|harness|automation)", re.I)

# --- loss: explicit refusal to buy, for any stated reason. ---
_REFUSAL = re.compile(
    r"not mov(e|ing) forward|no longer (a )?priorit|project (was |is )?cancel?led|"
    r"budget (was |got |has been )?cut|decided not to (purchase|buy|move forward|proceed)|"
    r"go(ing)? (a )?different direction|walk(ing|ed)? away|not going to (buy|purchase|sign)|"
    r"chose (another|a different) vendor|selected (another|a different) vendor|"
    r"went with (a )?competitor|lost (the deal|this )?to |no interest in (moving forward|proceeding)|"
    r"put(ting)? (this|it) on ice|shelv(ed|ing) the project|no longer (in the )?budget", re.I)

# Note fields scanned by every triage pass, normalized to one shared list (previously slip
# scanned competitive_environment_notes and loss didn't -- now both do). description,
# loss_notes, and technical_win_loss_comments stay booleans; their full text is read by the
# judging agent, not regex-scanned.
NOTE_TEXT_FIELDS = ('next_step', 'sa_next_steps', 'manager_notes', 'ae_notes',
                    'competitive_environment_notes')


def _sentences(text):
    return re.split(r'(?<=[.])\s+', text or '')


def _iter_call_sentences(calls):
    """Yield (call_time, sentence) for every sentence in every call summary."""
    for c in calls:
        for sent in _sentences(c['summary']):
            yield c['call_time'], sent


def _iter_note_lines(notes):
    """Yield (field, date, line) for every line in next_steps_log plus every flat note field
    in NOTE_TEXT_FIELDS. Splitting matches today's behavior exactly: log entries and flat
    fields both split on sentence boundaries, flat fields also split on newlines."""
    for e in notes.get('next_steps_log') or []:
        for line in re.split(r'(?<=[.])\s+', e['text']):
            line = line.strip()
            if line:
                yield 'next_steps_history', e['date'], line
    for key in NOTE_TEXT_FIELDS:
        txt = notes.get(key)
        if not txt:
            continue
        date = notes.get('next_steps_last_updated') if key == 'next_step' else None
        for line in re.split(r'[\r\n]+|(?<=[.])\s+', txt):
            line = line.strip()
            if line:
                yield key, date, line


def slip_timing_hits(calls):
    return [{'call_time': ct, 'snippet': sent.strip()[:280]}
            for ct, sent in _iter_call_sentences(calls) if _TIMING.search(sent)]


def notes_timing_hits(notes):
    return [{'field': field, 'date': date, 'snippet': line[:280]}
            for field, date, line in _iter_note_lines(notes) if _TIMING.search(line)]


def competitor_hits(calls):
    hits = []
    for ct, sent in _iter_call_sentences(calls):
        named = sorted({n for n, rx in _COMPILED.items() if rx.search(sent)})
        if named:
            hits.append({'call_time': ct, 'competitors': named, 'snippet': sent.strip()[:280]})
    return hits


def diy_hits(calls):
    return [{'call_time': ct, 'snippet': sent.strip()[:280]}
            for ct, sent in _iter_call_sentences(calls) if _DIY.search(sent)]


def refusal_hits(calls, notes):
    hits = [{'source': 'call', 'call_time': ct, 'snippet': sent.strip()[:280]}
            for ct, sent in _iter_call_sentences(calls) if _REFUSAL.search(sent)]
    for field, date, line in _iter_note_lines(notes):
        if _REFUSAL.search(line):
            hits.append({'source': 'note', 'field': field, 'date': date, 'snippet': line[:280]})
    return hits


def build():
    base, fresh = get_base_candidates()
    cands = []
    for c in base['candidates']:
        notes = c['opp_notes']
        slip_hits = slip_timing_hits(c['calls'])
        notes_hits = notes_timing_hits(notes)
        comp = competitor_hits(c['calls'])
        diy = diy_hits(c['calls'])
        refusal = refusal_hits(c['calls'], notes)
        loss_notes_populated = bool(notes.get('loss_notes'))
        technical_win_loss_populated = bool(notes.get('technical_win_loss_comments'))
        triaged = bool(slip_hits or notes_hits or comp or diy or refusal
                       or loss_notes_populated or technical_win_loss_populated)
        cands.append({
            **c,
            'slip_timing_hits': slip_hits,
            'notes_timing_hits': notes_hits,
            'competitors_named': sorted({n for h in comp for n in h['competitors']}),
            'competitor_hits': comp,
            'diy_hits': diy,
            'refusal_hits': refusal,
            'loss_notes_populated': loss_notes_populated,
            'technical_win_loss_populated': technical_win_loss_populated,
            'triaged': triaged,
        })
    cands.sort(key=lambda c: (c['geo'], -c['nacv']))
    meta = {**base['meta'],
            'candidates_with_timing_hit': sum(1 for c in cands if c['slip_timing_hits']),
            'candidates_with_notes_timing_hit': sum(1 for c in cands if c['notes_timing_hits']),
            'with_competitor_hit': sum(1 for c in cands if c['competitor_hits']),
            'with_diy_hit': sum(1 for c in cands if c['diy_hits']),
            'with_refusal_hit': sum(1 for c in cands if c['refusal_hits']),
            'with_loss_notes': sum(1 for c in cands if c['loss_notes_populated']),
            'with_technical_win_loss_notes': sum(1 for c in cands if c['technical_win_loss_populated']),
            'triaged_total': sum(1 for c in cands if c['triaged'])}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({'meta': meta, 'candidates': cands}, indent=2, default=str))
    print(json.dumps(meta, indent=2))
    print(f"\nWrote {len(cands)} candidates -> {OUT}")


if __name__ == '__main__':
    build()
