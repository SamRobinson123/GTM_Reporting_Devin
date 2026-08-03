"""
Assemble competitive-risk candidates from the shared base pull (pipeline/gtm_shared_candidates.py).
Adds two threat triage aids on top of the shared candidates:
  - competitor_hits : sentences naming a Tricentis rival (see reference/tricentis-competitive.md)
  - diy_hits        : sentences suggesting the customer will BUILD/maintain their own testing
The semantic judgement is the skill's job, not this script's -- see SKILL.md. competitor_hits and
diy_hits are public (no leading underscore) so gtm-loss-risk-report's script can reuse them
directly instead of duplicating the competitor/DIY regex tables.

Output: output/data/competitive/competitive_candidates.json
Run needs VPN + `az login`; cached fallback via the shared module.
"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'pipeline'))
from gtm_shared_candidates import get_base_candidates
from publish_report import data_path

OUT = data_path('competitive', 'competitive_candidates.json')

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

def _sentences(text):
    return re.split(r'(?<=[.])\s+', text or '')

def competitor_hits(calls):
    hits = []
    for c in calls:
        for sent in _sentences(c['summary']):
            named = sorted({n for n, rx in _COMPILED.items() if rx.search(sent)})
            if named:
                hits.append({'call_time': c['call_time'], 'competitors': named,
                             'snippet': sent.strip()[:280]})
    return hits

def diy_hits(calls):
    hits = []
    for c in calls:
        for sent in _sentences(c['summary']):
            if _DIY.search(sent):
                hits.append({'call_time': c['call_time'], 'snippet': sent.strip()[:280]})
    return hits

def build():
    base, fresh = get_base_candidates()
    cands = []
    for c in base['candidates']:
        comp = competitor_hits(c['calls'])
        diy = diy_hits(c['calls'])
        cands.append({
            **c,
            'competitors_named': sorted({n for h in comp for n in h['competitors']}),
            'competitor_hits': comp,
            'diy_hits': diy,
        })
    cands.sort(key=lambda c: (c['geo'], -c['nacv']))
    meta = {**base['meta'],
            'with_competitor_hit': sum(1 for c in cands if c['competitor_hits']),
            'with_diy_hit': sum(1 for c in cands if c['diy_hits'])}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({'meta': meta, 'candidates': cands}, indent=2, default=str))
    print(json.dumps(meta, indent=2))
    print(f"\nWrote {len(cands)} candidates -> {OUT}")

if __name__ == '__main__':
    build()
