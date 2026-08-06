# Note-Field Change History Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pull per-note-field change lineage from `[sfdc_trf].[opportunity_field_history_live]` and attach it to each risk candidate's `opp_notes`, so the `gtm-risk-report` skill can judge whether a note is fresh evidence or stale, then re-run the skill against live data.

**Architecture:** One new query + one new attach step in `pipeline/gtm_shared_candidates.py` (the shared base-candidate pull every risk skill script builds on), a new GTM context doc describing the source table, and a `SKILL.md` instruction addition teaching the skill to use the new `<field>_history` arrays as a credibility check. `select_risk_candidates.py` needs no code change — it already spreads `opp_notes` through unchanged via `**c`.

**Tech Stack:** Python, pandas, pyodbc, Synapse dedicated pool (`SYNAPSE_CONN_STR`), pytest.

## Global Constraints

- `CreatedById` is a raw SFDC User ID — never resolve or fabricate a name for it (spec section 1: no `user_live`-equivalent table exists in this schema).
- Cap history at **5** most recent entries per field per opportunity (spec section 2).
- All 9 existing `NOTE_FIELDS` get a `<key>_history` array, not a subset (spec section 2).
- A history-pull failure must never fail the whole candidate build — fall back to empty history per field, exactly like the rest of the pull already falls back to cache on failure (spec section 2).
- No new triage fields, no staleness computation in Python — grouping/capping is the only pipeline logic; judgment stays in the skill (spec section 2 and 3).
- `Field` value `NextStep` has **no** `__c` suffix; the 8 custom fields do (spec section 1).

---

### Task 1: Context doc for `opportunity_field_history_live`

**Files:**
- Create: `gtm-context/gtm/context/tables/opportunity-field-history.md`
- Modify: `gtm-context/gtm/context/README.md` (task→file map)

**Interfaces:**
- Produces: a documented field-name mapping table (`opp_notes` key ↔ SFDC `Field` value) that Task 2 and Task 3 both reference by the same names.

- [ ] **Step 1: Write the context doc**

Create `gtm-context/gtm/context/tables/opportunity-field-history.md` with this exact content:

```markdown
# Opportunity Field History — opportunity_field_history_live

**When to load**: You need to know when a note field (NextStep, SA_Next_Steps__c, Loss_Notes__c,
etc.) was last changed, who changed it, or what it said before — e.g. judging whether a note is
fresh evidence or stale. Not for opp-level current state → `tables/opportunity.md`.

**Source table**: `[sfdc_trf].[opportunity_field_history_live]`
**Primary key**: none — natural key is `(OpportunityId, Field, CreatedDate)`
**Row grain**: one row per field-change event
**Related**: `tables/opportunity.md` (the fields this tracks) · `models/implementation.md` (how the
risk skill's shared candidate pull consumes this)

---

## Columns

| Column | Semantic | Notes |
|--------|----------|-------|
| `OpportunityId` | FK → `opportunity_live.Id` | 18-char SFDC ID, same join key the rest of the pipeline uses |
| `Field` | API name of the field that changed | e.g. `SA_Next_Steps__c`, `NextStep` — **`NextStep` has no `__c`, the 8 custom fields do** |
| `OldValue` | Field value before the change | Free text, null if the field was previously empty |
| `NewValue` | Field value after the change | Free text |
| `CreatedDate` | When the change was made | The real timestamp — sort/filter on this |
| `CreatedById` | SFDC User ID of who made the change | **Not resolved to a name.** No `user_live`-equivalent table exists in this schema (confirmed: `sfdc_trf.user_live` does not exist) — treat as an opaque ID, never fabricate a name for it |
| `snaplogic_extract_date`, `snap_source_hash`, `dif_load_date` | ETL infrastructure | Never use in business queries |

## Caveat: overlapping history sources

Some fields (`SA_Next_Steps__c` observed) already contain a manually-typed running log *inside the
field's own text* (e.g. `18/11/25 - SK ...` lines prefixed on every edit). This means this table's
`CreatedDate` can overlap or duplicate the dates already embedded in `next_steps_history`'s parsed
log (`_parse_history` in `pipeline/gtm_shared_candidates.py`). Treat them as two views of similar
information, not double-count them as separate evidence.

## Field-name mapping (opp_notes key ↔ SFDC Field value)

| `opp_notes` key | SFDC `Field` value |
|---|---|
| `next_step` | `NextStep` |
| `next_steps_history` | `Next_Steps_History__c` |
| `sa_next_steps` | `SA_Next_Steps__c` |
| `manager_notes` | `Manager_Notes__c` |
| `ae_notes` | `Account_Executive_notes__c` |
| `competitive_environment_notes` | `Competitive_Environment_Notes__c` |
| `description` | `Description` |
| `loss_notes` | `Loss_Notes__c` |
| `technical_win_loss_comments` | `Technical_Win_Loss_Comments__c` |
```

- [ ] **Step 2: Add the README task→file map row**

In `gtm-context/gtm/context/README.md`, in the `## Task → file map` table, add this row directly
after the `Competitor threat / build-vs-buy risk in deals` row:

```markdown
| Note change lineage / staleness check on an AE note | `tables/opportunity-field-history.md` |
```

- [ ] **Step 3: Commit**

```bash
git add gtm-context/gtm/context/tables/opportunity-field-history.md gtm-context/gtm/context/README.md
git commit -m "Add opportunity_field_history_live context doc"
```

---

### Task 2: Pull and attach note-field history in `gtm_shared_candidates.py`

**Files:**
- Modify: `pipeline/gtm_shared_candidates.py`
- Test: `tests/test_gtm_shared_candidates.py`

**Interfaces:**
- Consumes: `NOTE_FIELDS` (existing module-level list, line 26), `_clean()` (existing helper, line 38), `_conn()` / `SYNAPSE_CONN_STR` (existing).
- Produces: `HISTORY_FIELD_MAP` (dict, `Field` value → `opp_notes` key), `_history_sql(opp_ids)` (str), `_default_history_pull(opp_ids)` (returns `pd.DataFrame` with columns `OpportunityId, Field, OldValue, NewValue, CreatedDate, CreatedById`), `_attach_notes_history(cands, hist_df)` (mutates each `cands[i]['opp_notes']` in place, adding one `<key>_history` list per `NOTE_FIELDS` entry). `build_base_candidates(..., history_pull=None)` — new optional kwarg, injectable for tests exactly like the existing `live_pull` kwarg.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_gtm_shared_candidates.py`:

```python
def _fake_history(opp_ids):
    return pd.DataFrame([
        {"OpportunityId": "006AAAAAAAAAAAAAAA", "Field": "SA_Next_Steps__c",
         "OldValue": "old text", "NewValue": "newest text",
         "CreatedDate": "2026-07-15", "CreatedById": "005USER1"},
        {"OpportunityId": "006AAAAAAAAAAAAAAA", "Field": "SA_Next_Steps__c",
         "OldValue": None, "NewValue": "old text",
         "CreatedDate": "2026-01-01", "CreatedById": "005USER1"},
        {"OpportunityId": "006AAAAAAAAAAAAAAA", "Field": "Unmapped_Field__c",
         "OldValue": None, "NewValue": "ignored",
         "CreatedDate": "2026-06-01", "CreatedById": "005USER1"},
    ])

def test_build_base_candidates_attaches_notes_history(tmp_path):
    data, _ = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull,
                                         history_pull=_fake_history)
    notes = data['candidates'][0]['opp_notes']
    assert notes['sa_next_steps_history'] == [
        {"date": "2026-07-15", "changed_by": "005USER1",
         "old_value": "old text", "new_value": "newest text"},
        {"date": "2026-01-01", "changed_by": "005USER1",
         "old_value": None, "new_value": "old text"},
    ]
    assert notes['loss_notes_history'] == []
    assert 'unmapped_field' not in notes

def test_build_base_candidates_caps_history_at_five(tmp_path):
    rows = [{"OpportunityId": "006AAAAAAAAAAAAAAA", "Field": "NextStep",
              "OldValue": None, "NewValue": f"v{i}",
              "CreatedDate": f"2026-01-{i:02d}", "CreatedById": "005USER1"} for i in range(1, 8)]
    def _many(opp_ids):
        return pd.DataFrame(rows)
    data, _ = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull, history_pull=_many)
    assert len(data['candidates'][0]['opp_notes']['next_step_history']) == 5
    assert data['candidates'][0]['opp_notes']['next_step_history'][0]['new_value'] == 'v7'

def test_build_base_candidates_continues_when_history_pull_fails(tmp_path):
    def _raise(opp_ids):
        raise RuntimeError("history query failed")
    data, fresh = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull, history_pull=_raise)
    assert fresh is True
    assert data['candidates'][0]['opp_notes']['sa_next_steps_history'] == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_gtm_shared_candidates.py -v`
Expected: the three new tests FAIL with `AttributeError: module 'gtm_shared_candidates' has no attribute` or `TypeError: build_base_candidates() got an unexpected keyword argument 'history_pull'`.

- [ ] **Step 3: Add `HISTORY_FIELD_MAP`, `_history_sql`, `_default_history_pull`, `_attach_notes_history`**

In `pipeline/gtm_shared_candidates.py`, after the `NOTE_FIELDS` list (after line 36), add:

```python
# Maps the SFDC field-history Field value -> the opp_notes key it corresponds to. NextStep has
# no __c suffix; the 8 custom fields do. See gtm-context/gtm/context/tables/opportunity-field-history.md.
HISTORY_FIELD_MAP = {
    'NextStep': 'next_step',
    'Next_Steps_History__c': 'next_steps_history',
    'SA_Next_Steps__c': 'sa_next_steps',
    'Manager_Notes__c': 'manager_notes',
    'Account_Executive_notes__c': 'ae_notes',
    'Competitive_Environment_Notes__c': 'competitive_environment_notes',
    'Description': 'description',
    'Loss_Notes__c': 'loss_notes',
    'Technical_Win_Loss_Comments__c': 'technical_win_loss_comments',
}
HISTORY_CAP = 5
```

After the `_opp_notes` function (after line 62), add:

```python
def _history_sql(opp_ids):
    ids = ",".join("'" + i.replace("'", "''") + "'" for i in opp_ids)
    fields = ",".join(f"'{f}'" for f in HISTORY_FIELD_MAP)
    return f"""
SELECT OpportunityId, Field, OldValue, NewValue, CreatedDate, CreatedById
FROM [sfdc_trf].[opportunity_field_history_live]
WHERE OpportunityId IN ({ids}) AND Field IN ({fields})
ORDER BY OpportunityId, Field, CreatedDate DESC
"""

def _default_history_pull(opp_ids):
    return pd.read_sql(_history_sql(opp_ids), _conn(SYNAPSE_CONN_STR))

def _attach_notes_history(cands, hist_df):
    """Mutates each candidate's opp_notes in place, adding one <key>_history list (newest
    first, capped at HISTORY_CAP) per NOTE_FIELDS entry -- [] when a field has no history rows."""
    grouped = {}
    if hist_df is not None and not hist_df.empty:
        hist_df = hist_df.sort_values('CreatedDate', ascending=False)
        for (oid, field), g in hist_df.groupby(['OpportunityId', 'Field']):
            key = HISTORY_FIELD_MAP.get(field)
            if not key:
                continue
            entries = [{'date': str(pd.to_datetime(r['CreatedDate']).date()),
                        'changed_by': r['CreatedById'],
                        'old_value': _clean(r['OldValue']), 'new_value': _clean(r['NewValue'])}
                       for _, r in g.head(HISTORY_CAP).iterrows()]
            grouped.setdefault(oid, {})[key] = entries
    for c in cands:
        field_hist = grouped.get(c['opportunity_id'], {})
        for key in HISTORY_FIELD_MAP.values():
            c['opp_notes'][f'{key}_history'] = field_hist.get(key, [])
```

- [ ] **Step 4: Wire the history pull into `build_base_candidates`**

In `pipeline/gtm_shared_candidates.py`, modify the `build_base_candidates` signature and body
(lines 143–200):

```python
def build_base_candidates(out_root=None, live_pull=None, history_pull=None):
    """Live-pulls (or falls back to cache on failure) and writes the shared base candidate JSON.
    Returns (data, fresh) where data = {'meta':..., 'candidates':[...]} and fresh is a bool."""
    live_pull = live_pull or _default_live_pull
    history_pull = history_pull or _default_history_pull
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

    opp_ids = calls['opp_id'].dropna().unique().tolist()
    try:
        hist_df = history_pull(opp_ids)
    except Exception as e:
        print(f"HISTORY PULL FAILED: {e}\nContinuing without note history.", file=sys.stderr)
        hist_df = pd.DataFrame(columns=['OpportunityId', 'Field', 'OldValue', 'NewValue',
                                         'CreatedDate', 'CreatedById'])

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

    _attach_notes_history(cands, hist_df)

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
```

(Only the signature line, the two new lines computing `opp_ids`/`hist_df` right after the
`live_pull()` try/except, and the `_attach_notes_history(cands, hist_df)` call before `cands.sort`
are new — the rest of the function body is unchanged, reproduced here for exact placement.)

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/test_gtm_shared_candidates.py -v`
Expected: all tests PASS, including the 3 new ones and the pre-existing ones (`test_build_base_candidates_shapes_output` etc. still pass since `history_pull` defaults and `_fake_pull`-only callers get an empty-but-present `hist_df` via `_default_history_pull` — but since those tests don't pass `history_pull`, they'll try a live DB call. Fix: give `_fake_pull`-based tests that don't care about history an explicit `history_pull=lambda ids: pd.DataFrame()` too — update `test_build_base_candidates_shapes_output`, `test_build_base_candidates_falls_back_to_cache_on_failure`, `test_get_base_candidates_reuses_recent_cache_without_live_pull`, and `test_get_base_candidates_force_live_ignores_cache` to pass `history_pull=lambda ids: pd.DataFrame()` alongside their existing `live_pull=_fake_pull` / `live_pull=_pull` arguments before re-running.)

- [ ] **Step 6: Run the full test file once more to confirm nothing regressed**

Run: `python -m pytest tests/test_gtm_shared_candidates.py -v`
Expected: all tests PASS.

- [ ] **Step 7: Commit**

```bash
git add pipeline/gtm_shared_candidates.py tests/test_gtm_shared_candidates.py
git commit -m "Pull and attach note-field change history to shared candidates"
```

---

### Task 3: Teach the skill to use note history, then re-run against live data

**Files:**
- Modify: `.claude/skills/gtm-risk-report/SKILL.md`

**Interfaces:**
- Consumes: `opp_notes.<key>_history` shape produced by Task 2 (`[{date, changed_by, old_value, new_value}]`, newest first, capped at 5, `[]` when empty).

- [ ] **Step 1: Add the new field to the "Data this reads" candidate-fields table**

In `.claude/skills/gtm-risk-report/SKILL.md`, in the candidate-fields table (the `| Field | Meaning |` table under "## Data this reads"), add a row directly after the `opp_notes` row:

```markdown
| `opp_notes.<field>_history` | Up to 5 most recent changes to that note field, newest first, each `{date, changed_by, old_value, new_value}`. `changed_by` is a raw SFDC user ID, not a name — never resolve or invent one. Use to judge a note's freshness and whether it's been superseded — not new evidence itself. |
```

- [ ] **Step 2: Add the lineage-check instruction to the judging workflow**

In `.claude/skills/gtm-risk-report/SKILL.md`, in step 3 of the "## Workflow" section, directly
after the existing paragraph that ends "...but always cite the most recent evidence that supports
the verdict." (the "Most-recent evidence governs" bullet), add:

```markdown
- **Check a note's lineage before leaning on it.** When a note field is meaningful evidence for
  any of the three rubrics, look at its `<field>_history` before citing it. If the history shows
  the field was edited *after* the wording you're relying on, read the newer `new_value` — it may
  have already resolved or changed the picture. If the current value has sat unedited for many
  months (compare `next_steps_last_updated` / the top history entry's `date` against the deal's
  other recent activity) while newer calls show the deal has moved on, treat the note as stale
  supporting color rather than fresh evidence — cite the newer call instead, or note in `why` that
  the note is stale. Lineage is a credibility check on a note already in evidence, not a new
  source of flags on its own.
```

- [ ] **Step 3: Commit**

```bash
git add .claude/skills/gtm-risk-report/SKILL.md
git commit -m "Teach gtm-risk-report to weigh note-field change lineage"
```

- [ ] **Step 4: Re-run the `gtm-risk-report` skill end to end**

Run the skill's normal workflow against live data (steps 1–7 already in `SKILL.md`, unchanged by
this plan):

1. `az account show` — confirm authenticated.
2. `python .claude/skills/gtm-risk-report/scripts/select_risk_candidates.py` — this now pulls
   `opp_notes.<key>_history` for every candidate automatically (no script change was needed; it
   passes `opp_notes` through unchanged via `**c`). Confirm the run log shows no `HISTORY PULL
   FAILED` warning; if it does, note that plainly when reporting back (same honesty rule as any
   other live-pull fallback).
3. Judge all candidates per the updated `SKILL.md`, applying the new lineage-check instruction
   where a note is cited as evidence.
4. Write `output/data/risk/risk_judgments.json`.
5. `python .claude/skills/gtm-risk-report/scripts/validate_judgments.py` — fix and re-run until
   clean.
6. Render: `python -c "import sys; sys.path.insert(0, 'pipeline'); from render_risk_report import render_risk_report; print(render_risk_report())"`.
7. Report back per `SKILL.md` step 7 — file path, headline, per-badge counts, multi-risk count,
   data freshness, validation warnings.

No commit for this step — it's a data run, not a code change.

---

## Self-Review Notes

- **Spec coverage**: Task 1 covers spec section 1 in full. Task 2 covers spec section 2 in full,
  including the failure-fallback requirement and the 5-entry cap. Task 3 covers spec section 3 in
  full (both SKILL.md additions) plus the actual re-run the user asked for.
- **Placeholder scan**: no TBD/TODO; every step has literal code or literal markdown to insert.
- **Type consistency**: `HISTORY_FIELD_MAP`, `_history_sql`, `_default_history_pull`,
  `_attach_notes_history`, `HISTORY_CAP` are named identically everywhere they're referenced across
  Task 2's steps. The `<key>_history` list shape (`date`/`changed_by`/`old_value`/`new_value`) is
  identical in Task 2's implementation, Task 2's tests, and Task 3's SKILL.md table row.
