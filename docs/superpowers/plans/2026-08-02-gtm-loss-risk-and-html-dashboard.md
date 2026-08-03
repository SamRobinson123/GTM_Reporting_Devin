# GTM Loss-Risk Report + Combined HTML Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `gtm-loss-risk-report` skill (deals at risk of Closed Lost, not just slip) and a static multi-page HTML dashboard combining it with the existing slip-risk and competitive-risk reports, on top of one shared candidate-data pull.

**Architecture:** `pipeline/gtm_shared_candidates.py` owns the one DB round-trip (calls + opportunity/notes, including two new loss-focused SFDC fields) and returns a base candidate list. Each risk skill's `select_*_candidates.py` becomes a thin wrapper that loads the shared base and layers its own triage regex on top. `pipeline/render_dashboard.py` converts each skill's already-assembled markdown report into cross-linked HTML pages — a pure rendering step, no judgment.

**Tech Stack:** Python 3.13, pandas/pyodbc (existing DB pull pattern), `markdown` (already a dependency, from the earlier PDF work), pytest.

## Global Constraints

- Scope for loss-risk matches slip/competitive: open opportunities whose CloseDate is in the CURRENT fiscal quarter, with ≥1 reviewed call.
- One shared data pull (`pipeline/gtm_shared_candidates.py`); triage-field logic (regex, hit-detection) stays owned by each skill's own script — only DB access and `opp_notes` parsing move to the shared module.
- New SFDC fields pulled for `opp_notes`: `Loss_Notes__c` → `loss_notes`, `Technical_Win_Loss_Comments__c` → `technical_win_loss_comments`.
- Loss-risk is severity-tagged (🔴 Strong / 🟠 Moderate / 🟡 Weak), like competitive-risk — not strict/broad like slip-risk.
- No changes to slip-risk's or competitive-risk's judgment criteria — only where their input data comes from and how output is rendered.
- HTML dashboard replaces Markdown/PDF generation and Slack delivery entirely for all three skills. `pipeline/publish_report.py` stays in place (small, harmless) but is no longer called by any skill.
- Dashboard is static HTML, no server required to view; `render_dashboard.py` never re-runs judgment — it only converts markdown a skill has already assembled.
- Windows/pathlib; simple Python, minimal lines (per repo `CLAUDE.md`).

---

### Task 1: Shared candidate-data pull — `pipeline/gtm_shared_candidates.py`

**Files:**
- Create: `pipeline/gtm_shared_candidates.py`
- Test: `tests/test_gtm_shared_candidates.py`

**Interfaces:**
- Produces:
  - `NOTE_FIELDS` — list of `(json_key, sql_alias)` tuples, now including `('loss_notes', 'Loss_Notes')` and `('technical_win_loss_comments', 'Technical_Win_Loss_Comments')`.
  - `build_base_candidates(out_root=None, live_pull=None) -> tuple[dict, bool]` — always attempts a live pull (or the injected `live_pull` callable), writes `output/data/shared/gtm_candidates.json`, returns `(data, fresh)` where `data = {'meta': {...}, 'candidates': [...]}`. On live-pull failure, falls back to the existing cached file with `meta['data'] = 'cached'` and returns `fresh=False`.
  - `get_base_candidates(out_root=None, live_pull=None, max_cache_age_seconds=1800, force_live=False) -> tuple[dict, bool]` — if a cached file exists, is younger than `max_cache_age_seconds`, and `force_live` is `False`, returns it directly (`meta['data'] = 'reused (same run)'`, `fresh=True`) **without invoking `live_pull`**. Otherwise delegates to `build_base_candidates`. This is what every skill script calls.
  - Each candidate dict: `opportunity_id, geo, nacv, account_id, account_name, account_executive, ae_email, stage, stage_age_days, deal_type, segment, source, close_date, created_date, n_calls, most_recent_call_time, calls` (list, newest-first, each `{call_time, clari_url, summary}`), `opp_notes` (dict with all `NOTE_FIELDS` keys plus `next_steps_last_updated` and `next_steps_log` — a newest-first list of `{date, author, text}`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_gtm_shared_candidates.py
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import pandas as pd
import gtm_shared_candidates as gsc

def _fake_pull():
    calls = pd.DataFrame([{
        "call_review_id": "cr1", "call_time": "2026-07-01 10:00:00", "opp_id": "006AAAAAAAAAAAAAAA",
        "review_page_url": "https://x/1", "summary": "Customer said they'll decide later.",
        "owner_email": "ae@x.com", "owner_name": "Jane AE",
    }])
    opps = pd.DataFrame([{
        "Opportunity_Id": "006AAAAAAAAAAAAAAA", "AccountId": "001", "Account_Name": "Acme Co",
        "Stage": "4 - Technical Evaluation", "CreatedDate": "2026-01-01", "CloseDate": "2026-09-15",
        "NACV_live": 1000.0, "Total_NACV": 50000.0, "Deal_Type": "Expansion", "Segment": "Tier 1",
        "Source": "Sales Sourced", "RegionFamily": "AMS", "Stage_Age": 50, "Last_Snapshot": "2026-07-01",
        "NextStep": "Follow up", "Next_Steps_History": "Added by Jane on 2026-07-01 - Follow up",
        "Next_Steps_Last_Updated": "2026-07-01", "SA_Next_Steps": None, "Manager_Notes": None,
        "AE_Notes": None, "Competitive_Environment_Notes": None, "Opp_Description": None,
        "Loss_Notes": None, "Technical_Win_Loss_Comments": None,
    }])
    return calls, opps

def test_build_base_candidates_shapes_output(tmp_path):
    data, fresh = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull)
    assert fresh is True
    assert data['meta']['candidates_total'] == 1
    c = data['candidates'][0]
    assert c['opportunity_id'] == "006AAAAAAAAAAAAAAA"
    assert c['geo'] == "AMS"
    assert c['nacv'] == 50000.0
    assert c['opp_notes']['loss_notes'] is None
    assert c['opp_notes']['next_steps_log'][0]['text'] == "Follow up"
    assert (tmp_path / "data" / "shared" / "gtm_candidates.json").exists()

def test_build_base_candidates_falls_back_to_cache_on_failure(tmp_path):
    gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull)
    def _raise(): raise RuntimeError("no VPN")
    data, fresh = gsc.build_base_candidates(out_root=tmp_path, live_pull=_raise)
    assert fresh is False
    assert data['meta']['data'] == 'cached'
    assert data['meta']['candidates_total'] == 1

def test_get_base_candidates_reuses_recent_cache_without_live_pull(tmp_path):
    calls_made = {"n": 0}
    def _pull():
        calls_made["n"] += 1
        return _fake_pull()
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull)
    assert calls_made["n"] == 1
    def _should_not_run():
        calls_made["n"] += 100
        return _fake_pull()
    data, fresh = gsc.get_base_candidates(out_root=tmp_path, live_pull=_should_not_run, max_cache_age_seconds=1800)
    assert calls_made["n"] == 1
    assert fresh is True
    assert data['meta']['data'] == 'reused (same run)'

def test_get_base_candidates_force_live_ignores_cache(tmp_path):
    calls_made = {"n": 0}
    def _pull():
        calls_made["n"] += 1
        return _fake_pull()
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull)
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull, force_live=True)
    assert calls_made["n"] == 2
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/test_gtm_shared_candidates.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'gtm_shared_candidates'`).

- [ ] **Step 3: Write the implementation**

```python
# pipeline/gtm_shared_candidates.py
"""
Shared candidate-data pull for the GTM risk skills (slip, competitive, loss). Runs the two-pool
pull (serverless call summaries; dedicated opportunity/snapshot/sku/territory pool) ONCE per run
and writes output/data/shared/gtm_candidates.json. Each skill's own select_*_candidates.py script
loads this shared base and computes its own triage fields on top -- no triage logic lives here,
only the DB access and the opp_notes parsing every skill needs.

Scope: open opportunities whose CloseDate is in the CURRENT fiscal quarter with >=1 reviewed call
(same scope every risk skill uses). Falls back to the cached JSON if the live pull fails.
"""
import json, re, struct, sys, datetime as dt
from pathlib import Path
import pandas as pd, pyodbc

ROOT = Path(__file__).resolve().parent.parent   # pipeline/.. = repo root
sys.path.insert(0, str(ROOT / 'pipeline'))
from config import SYNAPSE_CONN_STR, QUARTER_START, QUARTER_END, fq_label, geo_bucket, \
    EXCLUDED_TEAMS, EXCLUDED_STAGES
from pull_call_summaries import _serverless_conn_str
from publish_report import data_path

# AE / SFDC opportunity note fields carried into every candidate as `opp_notes`. AUTHOR = internal
# (AE/SA/manager) except where a field relays the customer -- each skill's own judging rules say
# how to weigh them. loss_notes / technical_win_loss_comments are reps' own loss-reasoning fields,
# useful even while a deal is still open.
NOTE_FIELDS = [
    ('next_step',                     'NextStep'),
    ('next_steps_history',            'Next_Steps_History'),
    ('sa_next_steps',                 'SA_Next_Steps'),
    ('manager_notes',                 'Manager_Notes'),
    ('ae_notes',                      'AE_Notes'),
    ('competitive_environment_notes', 'Competitive_Environment_Notes'),
    ('description',                   'Opp_Description'),
    ('loss_notes',                    'Loss_Notes'),
    ('technical_win_loss_comments',   'Technical_Win_Loss_Comments'),
]

def _clean(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    return s or None

_HIST = re.compile(
    r'Added by\s+(?P<author>.+?)\s+on\s+(?P<date>\d{4}-\d{2}-\d{2})\s*-\s*(?P<text>.*?)'
    r'(?=(?:\s*)Added by\s+.+?\s+on\s+\d{4}-\d{2}-\d{2}\s*-|\Z)', re.S)

def _parse_history(text):
    if not text:
        return []
    out = [{'date': m.group('date'), 'author': m.group('author').strip(),
            'text': re.sub(r'\s+', ' ', m.group('text')).strip()[:600]}
           for m in _HIST.finditer(text)]
    out.sort(key=lambda e: e['date'], reverse=True)
    return out

def _opp_notes(row_get):
    notes = {k: _clean(row_get(col)) for k, col in NOTE_FIELDS}
    lu = row_get('Next_Steps_Last_Updated')
    notes['next_steps_last_updated'] = str(pd.to_datetime(lu).date()) if pd.notna(lu) else None
    notes['next_steps_log'] = _parse_history(notes.get('next_steps_history'))
    return notes

def _token():
    from azure.identity import AzureCliCredential
    t = AzureCliCredential(process_timeout=60).get_token('https://database.windows.net/.default').token
    b = t.encode('utf-16-le')
    return struct.pack(f'<I{len(b)}s', len(b), b)

def _conn(cs):
    return pyodbc.connect(cs, attrs_before={1256: _token()})

CALLS_SQL = """
SELECT cr.call_review_id, ct.call_time, cr.opp_id, cr.review_page_url, ct.summary,
       te.employee_email AS owner_email, te.employee_name AS owner_name
FROM        [transcripts_lookup].[Call_Review]     cr
INNER JOIN  [transcripts_lookup].[Call_Transcript] ct ON cr.call_review_id = ct.call_review_id
INNER JOIN  [transcripts_lookup].[Opportunity]     xo ON cr.opp_id      = xo.opp_id
LEFT  JOIN  [transcripts_lookup].[Employee]        te ON xo.employee_id = te.employee_id
WHERE LEN(cr.opp_id) = 18
"""

def _opps_sql(opp_ids):
    ids = ",".join("'" + i.replace("'", "''") + "'" for i in opp_ids)
    ex_team = ",".join(f"'{t}'" for t in EXCLUDED_TEAMS)
    ex_stage = ",".join(f"'{s}'" for s in EXCLUDED_STAGES)
    return f"""
WITH snap_latest AS (
    SELECT Opp_Id, Stage_Age, snapshot_date,
           ROW_NUMBER() OVER (PARTITION BY Opp_Id ORDER BY snapshot_date DESC) AS rn
    FROM [rep].[trf_opp_daily_snapshot_new] WHERE Opp_Id IN ({ids})
),
sku AS (
    SELECT N.Opportunity_id AS Opp_Id,
           SUM(N.NACV_USD - N.Uplift_USD) AS Total_NACV,
           MAX(CASE WHEN N.Deal_Type = 'New Business' THEN 'New Customer' ELSE N.Deal_Type END) AS Deal_Type,
           MAX(N.Segment) AS Segment,
           MAX(CASE WHEN N.Opportunity_Source_Logic = 'Lead Sourced' THEN 'Marketing Sourced'
                    ELSE N.Opportunity_Source_Logic END) AS Source
    FROM [src].[sku_nacv_fact] N
    WHERE N.Opportunity_id IN ({ids})
      AND N.Period = 'Period_1' AND N.NACV_USD != 0
      AND N.Record_Type IN ('Product','Service','Platinum support')
      AND N.Deal_Type IN ('New Business','Expansion','Upsell','Professional services')
      AND N.Booking_Team_Static IS NOT NULL AND N.Booking_Team_Static NOT IN ({ex_team})
      AND N.StageName NOT IN ({ex_stage})
    GROUP BY N.Opportunity_id
)
SELECT o.Id AS Opportunity_Id, o.AccountId, a.Name AS Account_Name,
       o.StageName AS Stage, o.CreatedDate, o.CloseDate, ISNULL(o.NACV__c,0) AS NACV_live,
       sku.Total_NACV, sku.Deal_Type, sku.Segment, sku.Source,
       ISNULL(bts.BTS_RegionFamily,'Unassigned') AS RegionFamily,
       s.Stage_Age, s.snapshot_date AS Last_Snapshot,
       o.NextStep AS NextStep,
       o.Next_Steps_History__c AS Next_Steps_History,
       o.Next_Steps_Last_Updated__c AS Next_Steps_Last_Updated,
       o.SA_Next_Steps__c AS SA_Next_Steps,
       o.Manager_Notes__c AS Manager_Notes,
       o.Account_Executive_notes__c AS AE_Notes,
       o.Competitive_Environment_Notes__c AS Competitive_Environment_Notes,
       o.Description AS Opp_Description,
       o.Loss_Notes__c AS Loss_Notes,
       o.Technical_Win_Loss_Comments__c AS Technical_Win_Loss_Comments
FROM [sfdc_trf].[opportunity_live] o
LEFT JOIN [sfdc_trf].[account_live] a ON o.AccountId = a.Id
LEFT JOIN sku                          ON sku.Opp_Id = o.Id
LEFT JOIN snap_latest s                ON s.Opp_Id = o.Id AND s.rn = 1
LEFT JOIN [sharepoint].[Map_Booking_Team_Static_live] bts
       ON o.Bookings_Team_static__c = bts.Bookings_Team_Static AND bts.ActiveTeam = 'Active'
WHERE o.IsDeleted = 0 AND o.IsClosed = 0
  AND o.CloseDate >= '{QUARTER_START}' AND o.CloseDate <= '{QUARTER_END}'
  AND o.Id IN ({ids})
"""

def _default_live_pull():
    calls = pd.read_sql(CALLS_SQL, _conn(_serverless_conn_str()))
    opp_ids = calls['opp_id'].dropna().unique().tolist()
    opps = pd.read_sql(_opps_sql(opp_ids), _conn(SYNAPSE_CONN_STR))
    return calls, opps

_OUT_REPORT, _OUT_NAME = 'shared', 'gtm_candidates.json'

def build_base_candidates(out_root=None, live_pull=None):
    """Live-pulls (or falls back to cache on failure) and writes the shared base candidate JSON.
    Returns (data, fresh) where data = {'meta':..., 'candidates':[...]} and fresh is a bool."""
    live_pull = live_pull or _default_live_pull
    out = data_path(_OUT_REPORT, _OUT_NAME, out_root=out_root)
    try:
        calls, opps = live_pull()
    except Exception as e:
        print(f"LIVE PULL FAILED: {e}\nFalling back to cached {out} if present.", file=sys.stderr)
        if out.exists():
            data = json.loads(out.read_text())
            data['meta'] = {**data['meta'], 'data': 'cached'}
            return data, False
        raise

    opps = opps.drop_duplicates('Opportunity_Id')
    opps['NACV'] = opps['Total_NACV'].fillna(opps['NACV_live']).fillna(0.0)
    opps['Geo'] = opps['RegionFamily'].map(geo_bucket)
    calls = calls.sort_values('call_time', ascending=False)
    calls_by_opp = {oid: g for oid, g in calls.groupby('opp_id')}

    cands = []
    for _, o in opps.iterrows():
        g = calls_by_opp.get(o['Opportunity_Id'])
        if g is None or g.empty:
            continue
        call_list = [{'call_time': str(c['call_time']), 'clari_url': c['review_page_url'],
                      'summary': (c['summary'] or '').strip()} for _, c in g.iterrows()]
        owner = g.iloc[0]
        cands.append({
            'opportunity_id': o['Opportunity_Id'], 'geo': o['Geo'],
            'nacv': round(float(o['NACV']), 2), 'account_id': o['AccountId'],
            'account_name': o['Account_Name'],
            'account_executive': owner.get('owner_name') or owner.get('owner_email'),
            'ae_email': owner.get('owner_email'), 'stage': o['Stage'],
            'stage_age_days': None if pd.isna(o['Stage_Age']) else int(float(o['Stage_Age'])),
            'deal_type': o['Deal_Type'], 'segment': o['Segment'], 'source': o['Source'],
            'close_date': str(pd.to_datetime(o['CloseDate']).date()) if pd.notna(o['CloseDate']) else None,
            'created_date': str(pd.to_datetime(o['CreatedDate']).date()) if pd.notna(o['CreatedDate']) else None,
            'n_calls': len(call_list),
            'most_recent_call_time': call_list[0]['call_time'],
            'calls': call_list,
            'opp_notes': _opp_notes(o.get),
        })

    cands.sort(key=lambda c: (c['geo'], -c['nacv']))
    geos = sorted({c['geo'] for c in cands})
    meta = {
        'generated_at': dt.datetime.now().isoformat(timespec='seconds'),
        'quarter': fq_label(QUARTER_START), 'quarter_start': QUARTER_START, 'quarter_end': QUARTER_END,
        'data': 'freshly pulled',
        'candidates_total': len(cands),
        'candidates_per_geo': {g: sum(1 for c in cands if c['geo'] == g) for g in geos},
    }
    data = {'meta': meta, 'candidates': cands}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, default=str))
    return data, True

def get_base_candidates(out_root=None, live_pull=None, max_cache_age_seconds=1800, force_live=False):
    """Loads the shared base candidates. If a cached copy exists and is younger than
    max_cache_age_seconds, reuses it WITHOUT calling live_pull (this is what lets three skill
    scripts run back-to-back with exactly one live DB pull). Pass force_live=True to bypass."""
    out = data_path(_OUT_REPORT, _OUT_NAME, out_root=out_root)
    if not force_live and out.exists():
        try:
            cached = json.loads(out.read_text())
            gen = dt.datetime.fromisoformat(cached['meta']['generated_at'])
            if (dt.datetime.now() - gen).total_seconds() <= max_cache_age_seconds:
                cached['meta'] = {**cached['meta'], 'data': 'reused (same run)'}
                return cached, True
        except Exception:
            pass
    return build_base_candidates(out_root=out_root, live_pull=live_pull)

if __name__ == '__main__':
    data, fresh = get_base_candidates()
    print(json.dumps(data['meta'], indent=2))
    print(f"\nWrote {data['meta']['candidates_total']} base candidates -> "
          f"{data_path(_OUT_REPORT, _OUT_NAME)}")
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python -m pytest tests/test_gtm_shared_candidates.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add pipeline/gtm_shared_candidates.py tests/test_gtm_shared_candidates.py
git commit -m "feat(gtm): shared candidate-data pull for the risk skills"
```

---

### Task 2: Port slip-risk and competitive-risk scripts to the shared pull

**Files:**
- Modify: `.claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py`
- Modify: `.claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py`
- Test: `tests/test_select_slip_and_competitive_candidates.py`

**Interfaces:**
- Consumes: `gtm_shared_candidates.get_base_candidates() -> (data, fresh)` from Task 1.
- Produces: `select_competitive_candidates.competitor_hits(calls)` and `.diy_hits(calls)` — **renamed from the previous private `_competitor_hits`/`_diy_hits`** (dropping the leading underscore) so Task 3's loss-risk script can import and reuse them directly instead of duplicating the regex table.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_select_slip_and_competitive_candidates.py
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/test_select_slip_and_competitive_candidates.py -v`
Expected: FAIL (`AttributeError` — `get_base_candidates`/`OUT` don't exist yet on the un-ported modules, or the modules still try a live DB pull).

- [ ] **Step 3: Rewrite `select_slip_candidates.py`**

```python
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
```

- [ ] **Step 4: Rewrite `select_competitive_candidates.py`**

```python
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
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `python -m pytest tests/test_select_slip_and_competitive_candidates.py -v`
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add ".claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py" \
        ".claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py" \
        tests/test_select_slip_and_competitive_candidates.py
git commit -m "refactor(gtm): port slip/competitive scripts onto the shared candidate pull"
```

---

### Task 3: New loss-risk candidate script — `gtm-loss-risk-report/scripts/select_loss_candidates.py`

**Files:**
- Create: `.claude/skills/gtm-loss-risk-report/scripts/select_loss_candidates.py`
- Test: `tests/test_select_loss_candidates.py`

**Interfaces:**
- Consumes: `gtm_shared_candidates.get_base_candidates()` (Task 1); `select_competitive_candidates.competitor_hits(calls)` / `.diy_hits(calls)` (Task 2, imported via a `sys.path` addition to that skill's `scripts/` directory).
- Produces: `refusal_hits(calls, notes) -> list[dict]` (each `{source: 'call'|'note', call_time?|field?, date?, snippet}`); writes `output/data/loss/loss_candidates.json` with each candidate carrying `competitors_named`, `competitor_hits`, `diy_hits`, `refusal_hits`, `loss_notes_populated: bool`, `technical_win_loss_populated: bool`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_select_loss_candidates.py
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/test_select_loss_candidates.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'select_loss_candidates'`).

- [ ] **Step 3: Write the implementation**

```python
# .claude/skills/gtm-loss-risk-report/scripts/select_loss_candidates.py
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
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python -m pytest tests/test_select_loss_candidates.py -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add ".claude/skills/gtm-loss-risk-report/scripts/select_loss_candidates.py" tests/test_select_loss_candidates.py
git commit -m "feat(gtm): loss-risk candidate script (competitor-commitment + refusal triage)"
```

---

### Task 4: `gtm-loss-risk-report` SKILL.md

**Files:**
- Create: `.claude/skills/gtm-loss-risk-report/SKILL.md`

Doc-only; no test. Full content (mirrors the structure and severity style of `gtm-competitive-risk-report/SKILL.md`, and the data-dictionary/workflow style of `gtm-slip-risk-report/SKILL.md`):

- [ ] **Step 1: Write the SKILL.md file**

```markdown
---
name: gtm-loss-risk-report
description: >-
  Generate a "loss-risk" report for the Tricentis GTM pipeline: find OPEN opportunities closing
  this quarter that are at risk of going CLOSED LOST -- not just slipping to a later quarter, but
  dying outright -- because the customer has committed to a competitor or explicitly refused to
  buy for any reason. Use this whenever the user asks which deals we're going to lose, which deals
  are dying, "will we win this," deals with a stated refusal/cancellation/budget-cut, or "which
  deals are we about to lose to a competitor" -- even if they don't say "report" or "loss." This
  is distinct from gtm-slip-risk-report (deals merely delayed, not lost) and gtm-competitive-risk-report
  (any competitor mention, regardless of whether the deal is actually at risk of dying).
---

# GTM loss-risk report

A slipping deal still closes eventually. A losing deal never does. This skill finds the open,
in-quarter deals where the evidence says the customer will not buy from us at all -- either
because they've committed to a rival, or because they've stated a refusal for any other reason
(budget cut, project cancelled, no longer a priority). It is the narrowest and highest-stakes of
the three risk reports: a deal only belongs here when the evidence goes past "the customer
mentioned a competitor" or "this deal feels slow" into "we are going to lose this."

**Load the competitive reference first:** `gtm-context/gtm/context/reference/tricentis-competitive.md`
(same reference `gtm-competitive-risk-report` uses) -- it names our products, the competitor
landscape, and the transcript-spelling gotchas. Your judgment on the competitor signal should rest
on it, not on guesswork.

## Data this reads

`output/data/loss/loss_candidates.json`, from this skill's `select_loss_candidates.py` -- built on
the same shared candidate pull as the other two risk skills (`pipeline/gtm_shared_candidates.py`),
scoped to **open opps closing in the CURRENT quarter with >=1 reviewed call**, sorted by Geo then
NACV desc (no cap). Each candidate carries:

| Field | Meaning |
|-------|---------|
| `opportunity_id` · `geo` · `nacv` | ID, Geo bucket, opp-grain USD NACV (safe to rank on) |
| `account_name` · `account_executive` / `ae_email` | Real SFDC account name; the employee working the deal |
| `stage` / `stage_age_days` · `deal_type` / `segment` / `source` · `close_date` / `created_date` | Enrichment |
| `competitors_named` / `competitor_hits` / `diy_hits` | **Reused from competitive-risk's triage** -- rival/build-in-house mentions across all calls (triage, not verdict; a mere mention is NOT enough here -- see the judging bar below) |
| `refusal_hits` | Sentences/notes stating the customer will not buy, any reason -- each `{source: 'call'|'note', call_time or field, date?, snippet}` (**triage, not verdict**) |
| `loss_notes_populated` / `technical_win_loss_populated` | `true` when the rep has already logged something in SFDC's `Loss_Notes__c` or `Technical_Win_Loss_Comments__c` fields -- a strong signal even on a still-open deal; read the actual note text via `opp_notes.loss_notes` / `opp_notes.technical_win_loss_comments` |
| `opp_notes` | Full AE/SFDC note set (same shape as the other two skills), including `loss_notes` and `technical_win_loss_comments` |
| `calls` | All calls, newest first -- each `{call_time, clari_url, summary}` |

## Workflow

### 1. Authenticate (Synapse needs a live `az login`)

Check `az account show` (read-only). If it errors, **stop and ask the user** to type `! az login`
and re-invoke -- never fabricate a token. (If slip-risk or competitive-risk already ran this
session, the shared candidate pull may already be cached and fresh -- see step 2.)

### 2. Build the candidate set (deterministic)

```
python .claude/skills/gtm-loss-risk-report/scripts/select_loss_candidates.py
```

Reuses the shared candidate pull (`gtm_shared_candidates.get_base_candidates`) -- if slip-risk or
competitive-risk already pulled fresh data this run (within the last 30 minutes), this reuses it
without a second DB round-trip. Writes `output/data/loss/loss_candidates.json` and prints the
quarter, freshness, per-Geo counts, and how many candidates carry each triage hit. On pull failure
it falls back to the cached JSON -- say so in the report; never present cached data as live.

### 3. Judge the loss risk -- read the calls and notes (the point of the skill)

Walk each Geo's candidates (largest NACV first). Use `competitor_hits`, `refusal_hits`,
`loss_notes_populated`, and `technical_win_loss_populated` to prioritize, but **confirm against the
actual call or note before flagging** -- the triage over-fires, same as the other two skills.

**A deal only belongs in this report if the evidence crosses one of these two bars:**

1. **Committed-to-a-competitor** (narrower than competitive-risk's bar). Competitive-risk flags
   any customer mention, evaluation, or preference of a rival -- that includes deals we can still
   win. Loss-risk flags only the subset where the customer has **decided on, selected, or is
   finalizing** a rival: "we've selected Katalon," "going with Worksoft," "lost the bake-off to
   UiPath." A deal merely "evaluating" or "leaning toward" a rival stays competitive-risk-only --
   don't pull it into loss-risk on a soft mention.
2. **Explicit refusal to buy, for any stated reason** -- not just competitive. "Project was
   cancelled," "budget got cut," "decided not to move forward," "no longer a priority," "walking
   away." The reason doesn't have to be competitive; any customer-stated refusal counts.
   `loss_notes_populated` / `technical_win_loss_populated` are a strong version of this signal --
   a rep pre-logging loss reasoning on a still-open deal is rarely wrong.

**Two shared rules, same as the other risk skills:**
- **Customer's stance, not the seller's or an internal guess.** An AE saying "I'm worried we'll
  lose this" without a customer-sourced reason is `gtm-at-risk-report` territory (general risk),
  not loss-risk -- this report needs the customer's own words or a rep's *logged reason*
  (`loss_notes`/`technical_win_loss_comments`), not a hunch.
- **Most-recent evidence governs.** Read the newest call/note first; if a newer one walks back an
  older refusal or competitive-loss signal ("actually, we're back in the mix"), don't flag it.

**Severity-tag every flagged deal**, same style as competitive-risk:
- 🔴 **Strong** -- an explicit refusal, a stated competitor decision, or a populated
  `loss_notes`/`technical_win_loss_comments` field.
- 🟠 **Moderate** -- a strong implicit signal (e.g. the deal has gone quiet after a competitive
  loss elsewhere in the account, or a refusal-adjacent phrase without full confirmation).
- 🟡 **Weak** -- thin or ambiguous evidence that still clears the bar but isn't conclusive.
Quote or tightly paraphrase the exact line, name the field/date or call date, and let the wording
carry the severity.

### 4. Assemble the report → `output/reports/loss/latest/loss.md` (via the dashboard renderer, no PDF)

Order Geos **AMS → EMEA → APAC → Public Sector**, then **Unassigned**. Within a Geo, NACV desc,
severity as a visible tag per card. List every flagged deal (no cap). Template:

```markdown
Subject: Loss-Risk — <N> in-quarter deals ($<total NACV>) at risk of Closed Lost (<quarter>)

Hi team,

Open deals dated to close in <quarter> where the evidence says we may lose the deal outright --
not slip to later, lose it. Total NACV at risk: **$<total>**. Data as of <YYYY-MM-DD>
(<freshly pulled | cached, ~Nh old | reused from this run's earlier pull>).

## AMS — <n> deals, $<geo NACV>

### 1. <account_name> — <opportunity_id> · $<nacv> · <severity emoji + word>
- **AE:** <account_executive> · **Stage:** <stage> · <stage_age_days>d · <deal_type> · <segment> · <source>
- **Signal:** <competitor-commitment | explicit refusal | loss/technical-win-loss note>: "<quoted line>"
  — <call on Mon DD, YYYY ([call](url)) | field, Mon DD, YYYY>.
- **Why it's loss risk, not just slip or competitive:** <one line distinguishing this from a mere
  mention or a timing delay>
- **Calls:** <Mon DD> ([call](url)) · <Mon DD> ([call](url))

### 2. ...

## EMEA — ...

_APAC and Public Sector: no in-quarter deals at loss risk._

## Unassigned (unmapped territory) — <n> flagged
_Same test; opps with no active territory mapping. If none, one line._
```

Hand the assembled markdown to `pipeline/render_dashboard.py` (see the other two skills'
Step 4/5 for the exact call) -- it becomes the "loss" page of the combined HTML dashboard.
There is no PDF and no Slack delivery for this report.

### 5. Report back

Give the headline (`<N> deals, $<total> at risk of loss`), per-Geo counts, the
competitor-commitment vs. explicit-refusal split, data freshness, and any empty Geo.

## Notes & gotchas

- **This is narrower than competitive-risk on purpose.** Every loss-risk deal with a competitor
  signal could also appear in competitive-risk, but not every competitive-risk deal belongs here --
  most competitive mentions are deals we can still win. Don't flag on a soft mention.
- **This is not slip-risk.** A deal that will close *later* is slip-risk's job. A deal that will
  never close is this skill's job. A deal can appear in both reports only if there's evidence it
  will BOTH slip in timing on some parts AND is separately at risk of dying on others -- rare; when
  in doubt, put it in the report that matches the strongest evidence.
- **`loss_notes_populated`/`technical_win_loss_populated` are a strong, underused signal** -- reps
  sometimes log these fields before the opportunity is formally marked Closed Lost. Always read the
  actual text (`opp_notes.loss_notes`, `opp_notes.technical_win_loss_comments`), don't just report
  the boolean.
- **NACV is already opp-grain** -- rank on `nacv` directly.
- **Current quarter comes from `pipeline/config.py`.**
- **Freshness honesty** -- say whether data was freshly pulled, cached, or reused from an earlier
  pull this run (`meta['data']` will say which).
```

- [ ] **Step 2: Commit**

```bash
git add ".claude/skills/gtm-loss-risk-report/SKILL.md"
git commit -m "docs(gtm): add gtm-loss-risk-report skill instructions"
```

---

### Task 5: HTML dashboard renderer — `pipeline/render_dashboard.py`

**Files:**
- Create: `pipeline/render_dashboard.py`
- Test: `tests/test_render_dashboard.py`

**Interfaces:**
- Consumes: nothing from earlier tasks except `config.OUTPUT` (existing). Takes plain markdown
  strings the calling skill has already assembled — does not read any candidate JSON.
- Produces: `render_dashboard(reports: dict[str, str], out_root=None) -> dict[str, Path]` where
  `reports` has keys from `{'slip', 'loss', 'competitive'}` (any subset) mapping to that report's
  full markdown text. Returns the written file paths, keyed the same plus `'index'`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_render_dashboard.py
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
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/test_render_dashboard.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'render_dashboard'`).

- [ ] **Step 3: Write the implementation**

```python
# pipeline/render_dashboard.py
"""
Static multi-page HTML dashboard combining the GTM risk reports (slip, loss, competitive). Purely
a rendering step -- it does NOT re-run any judgment, it converts each skill's ALREADY-ASSEMBLED
markdown report into a styled HTML page, with a shared nav bar and cross-links between reports
that flag the same opportunity_id. No server required -- open output/reports/dashboard/index.html
directly in a browser.
"""
import re
from pathlib import Path
import markdown
from config import OUTPUT

_PAGES = {'slip': 'slip.html', 'loss': 'loss.html', 'competitive': 'competitive.html'}
_TITLES = {'slip': 'Slip-Risk', 'loss': 'Loss-Risk', 'competitive': 'Competitive-Risk'}

# Matches a report card heading like "### 1. Acme — 006AAAAAAAAAAAAAAA · $10 · ..."
_OID_HEADING = re.compile(r'^(#{2,3}\s+.*?—\s+)(006[0-9A-Za-z]{12,15})(\b.*)$', re.M)

_CSS = """
body{font:14px/1.5 -apple-system,Arial,sans-serif;margin:0;color:#111;background:#fafafa}
nav{background:#1a1a2e;padding:.8em 1.5em}
nav a{color:#eee;text-decoration:none;margin-right:1.5em;font-weight:600}
nav a:hover{color:#8ecfff}
main{max-width:900px;margin:2em auto;background:#fff;padding:2em 2.5em;border-radius:6px;
     box-shadow:0 1px 4px rgba(0,0,0,.08)}
h1,h2,h3{font-family:-apple-system,Arial,sans-serif;line-height:1.25}
h3{border-top:1px solid #eee;padding-top:1em;margin-top:1.5em}
code{font-family:Consolas,monospace;background:#f2f2f2;padding:1px 3px}
table{border-collapse:collapse;margin:.6em 0} th,td{border:1px solid #bbb;padding:4px 8px;text-align:left}
blockquote{border-left:3px solid #ccc;margin:.6em 0;padding:.1em 1em;color:#333}
.cross-link{font-size:.85em;color:#555;margin:-0.5em 0 1em 0}
a{color:#0645ad;text-decoration:none} a:hover{text-decoration:underline}
"""

_PAGE_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title}</title><style>{css}</style></head>
<body>{nav}<main>{body}</main></body></html>"""


def _nav(current):
    items = ['<a href="index.html">Overview</a>']
    for key, url in _PAGES.items():
        label = _TITLES[key]
        items.append(f'<a href="{url}">{label}</a>')
    return '<nav>' + ' '.join(items) + '</nav>'


def _find_oids_by_report(reports):
    found = {}
    for name, md in reports.items():
        for m in _OID_HEADING.finditer(md):
            found.setdefault(m.group(2), set()).add(name)
    return found


def _inject_cross_links(md, this_report, oid_reports):
    def repl(m):
        prefix, oid, suffix = m.group(1), m.group(2), m.group(3)
        heading_line = prefix + oid + suffix
        anchor = f'<a id="{oid}"></a>\n'
        others = sorted(r for r in oid_reports.get(oid, []) if r != this_report)
        if not others:
            return anchor + heading_line
        links = ' · '.join(f'[{_TITLES[r]}]({_PAGES[r]}#{oid})' for r in others)
        return anchor + heading_line + f'\n\n<div class="cross-link">Also flagged in: {links}</div>\n'
    return _OID_HEADING.sub(repl, md)


def _headline(md):
    for line in md.splitlines():
        if line.startswith('Subject:'):
            return line[len('Subject:'):].strip()
    return ''


def render_dashboard(reports, out_root=None):
    """reports: dict like {'slip': slip_markdown, 'loss': loss_markdown, 'competitive': competitive_markdown}
    (any subset of the three keys). Writes output/reports/dashboard/{index,slip,loss,competitive}.html
    and returns their paths, keyed the same plus 'index'."""
    out = (Path(out_root) if out_root else Path(OUTPUT)) / "reports" / "dashboard"
    out.mkdir(parents=True, exist_ok=True)
    oid_reports = _find_oids_by_report(reports)

    written = {}
    for name, md in reports.items():
        enriched = _inject_cross_links(md, name, oid_reports)
        body = markdown.markdown(enriched, extensions=['tables', 'fenced_code'])
        page = _PAGE_TEMPLATE.format(title=f"{_TITLES[name]} — GTM Risk", css=_CSS, nav=_nav(name), body=body)
        p = out / _PAGES[name]
        p.write_text(page, encoding='utf-8')
        written[name] = p

    rows = ''.join(
        f'<li><a href="{_PAGES[k]}">{_TITLES[k]}</a> — {_headline(reports[k])}</li>'
        for k in ('slip', 'loss', 'competitive') if k in reports
    )
    index_body = f'<h1>GTM Risk Dashboard</h1><ul>{rows}</ul>'
    index_html = _PAGE_TEMPLATE.format(title="GTM Risk Dashboard", css=_CSS, nav=_nav(None), body=index_body)
    idx = out / "index.html"
    idx.write_text(index_html, encoding='utf-8')
    written['index'] = idx
    return written
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python -m pytest tests/test_render_dashboard.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add pipeline/render_dashboard.py tests/test_render_dashboard.py
git commit -m "feat(gtm): static HTML dashboard renderer with cross-report linking"
```

---

### Task 6: Update slip-risk and competitive-risk SKILL.md — dashboard instead of PDF/Slack

**Files:**
- Modify: `.claude/skills/gtm-slip-risk-report/SKILL.md`
- Modify: `.claude/skills/gtm-competitive-risk-report/SKILL.md`

Doc-only; no test.

- [ ] **Step 1: Update the slip-risk SKILL.md**

Read the file first to find the exact current Step 4 header and the `### 5b. Deliver to Slack`
section (added in an earlier round). Replace the Step 4 "publish via `publish_report`" instruction
block with:

```markdown
### 4. Assemble BOTH reports → hand off to the combined HTML dashboard

Write each finished report as markdown (same template as before), then pass **both** strings to
the dashboard renderer alongside whatever competitive-risk and loss-risk markdown is available
this run:

    import sys; sys.path.insert(0, "pipeline")
    from render_dashboard import render_dashboard
    render_dashboard({"slip": broad_markdown, ...other reports if already assembled this run...})

This writes `output/reports/dashboard/slip.html` (and re-writes `index.html` and any other
included pages). If competitive-risk or loss-risk haven't been assembled yet this run, pass just
`{"slip": broad_markdown}` — call `render_dashboard` again later with the fuller set once they are;
it's safe to call multiple times, each call rewrites the pages it's given. There is no PDF and no
Slack delivery for this report.
```

Delete the entire `### 5b. Deliver to Slack (owner's DM)` section.

- [ ] **Step 2: Update the competitive-risk SKILL.md**

Same change: replace the `publish_report(...)` instruction in its Step 4 with the equivalent
`render_dashboard({"competitive": markdown_text, ...})` call, and delete its Slack delivery section
if one is present.

- [ ] **Step 3: Verify**

```bash
grep -n "render_dashboard(" ".claude/skills/gtm-slip-risk-report/SKILL.md" ".claude/skills/gtm-competitive-risk-report/SKILL.md"
grep -n "Slack" ".claude/skills/gtm-slip-risk-report/SKILL.md" ".claude/skills/gtm-competitive-risk-report/SKILL.md"
```

Expected: each file shows a `render_dashboard(...)` call; the `Slack` grep returns nothing (or only
an incidental non-instructional mention, if any — there should be none).

- [ ] **Step 4: Commit**

```bash
git add ".claude/skills/gtm-slip-risk-report/SKILL.md" ".claude/skills/gtm-competitive-risk-report/SKILL.md"
git commit -m "docs(gtm): switch slip-risk and competitive-risk to the HTML dashboard, drop Slack"
```

---

## Verification (end-to-end, after all tasks)

1. **Unit tests:** `python -m pytest tests/test_gtm_shared_candidates.py tests/test_select_slip_and_competitive_candidates.py tests/test_select_loss_candidates.py tests/test_render_dashboard.py -v` → all pass.
2. **Shared pull, single round-trip:** run `select_slip_candidates.py`, then `select_competitive_candidates.py`, then `select_loss_candidates.py` back-to-back (needs `az login`) → only the first prints a live-pull log; the other two's `meta['data']` reads `"reused (same run)"`; each still writes its own `output/data/<report>/*.json` with its own triage fields.
3. **Dashboard smoke test:** assemble a small sample markdown for each of the three reports (by hand or from a prior run's output) and call `render_dashboard` with all three → `output/reports/dashboard/{index,slip,loss,competitive}.html` open correctly in a browser, nav links work, and a shared opportunity_id cross-links between pages.
4. Confirm neither `select_slip_candidates.py` nor `select_competitive_candidates.py` still imports `publish_report.publish_report` (only `data_path`), and neither SKILL.md mentions Slack.

## Self-review notes

- Spec §1 (shared data layer) → Task 1. §2 (loss-risk skill) → Tasks 3–4. §3 (HTML dashboard) →
  Task 5. Migration of the two existing skills → Task 2 (scripts) + Task 6 (docs). All spec
  sections covered.
- Renamed `_competitor_hits`/`_diy_hits` → `competitor_hits`/`diy_hits` (Task 2) specifically so
  Task 3 can import them — flagged in Task 2's Interfaces block so this isn't a surprise to a
  reader of Task 3 alone.
- `get_base_candidates`'s cache-reuse window (`max_cache_age_seconds=1800`) is a new parameter not
  in the original two scripts — it's what makes "one live pull across all three skills in one run"
  actually true; documented in Task 1's Produces block and exercised by its own test.
- No task deletes `pipeline/publish_report.py` — left in place per the spec's explicit call
  (small, harmless, not worth removing this round).
