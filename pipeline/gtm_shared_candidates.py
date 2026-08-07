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

# Maps the SFDC field-history Field value -> the opp_notes key it corresponds to. NextStep has
# no __c suffix; the custom fields do. Next_Steps_History__c is deliberately absent: it's an
# append-only log already parsed (with dates) into next_steps_log, so its old/new full-blob
# lineage would only duplicate that. See gtm-context/gtm/context/tables/opportunity-field-history.md.
HISTORY_FIELD_MAP = {
    'NextStep': 'next_step',
    'SA_Next_Steps__c': 'sa_next_steps',
    'Manager_Notes__c': 'manager_notes',
    'Account_Executive_notes__c': 'ae_notes',
    'Competitive_Environment_Notes__c': 'competitive_environment_notes',
    'Description': 'description',
    'Loss_Notes__c': 'loss_notes',
    'Technical_Win_Loss_Comments__c': 'technical_win_loss_comments',
}
HISTORY_CAP = 5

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

def _token():
    from azure.identity import AzureCliCredential   # process_timeout=60: default 10s is flaky here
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

def get_base_candidates(out_root=None, live_pull=None, history_pull=None, max_cache_age_seconds=1800, force_live=False):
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
    return build_base_candidates(out_root=out_root, live_pull=live_pull, history_pull=history_pull)

if __name__ == '__main__':
    data, fresh = get_base_candidates()
    print(json.dumps(data['meta'], indent=2))
    print(f"\nWrote {data['meta']['candidates_total']} base candidates -> "
          f"{data_path(_OUT_REPORT, _OUT_NAME)}")
