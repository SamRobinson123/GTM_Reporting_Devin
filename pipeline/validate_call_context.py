"""
Proofs / data-quality checks for the call-context query (the two-pool pull that
attaches call summaries + call_time to each opp's stage, geo, dates, NACV).

Two failure modes this guards against:
  1. NACV inflation / over-indexing -- the merge is CALL-grain, so summing NACV on
     the merged frame double-counts every opp once per call. A fan-out join
     (non-unique dedicated-side key) inflates it further and also invents calls.
  2. Hallucinated opps / calls -- orphan opp_ids that don't exist in opportunity_live,
     or a join that multiplies the call rows.

Run: python pipeline/validate_call_context.py   (needs VPN + az login; ~2-4 min)
"""
import struct, sys
import pandas as pd, pyodbc
from azure.identity import AzureCliCredential
from config import SYNAPSE_CONN_STR
from pull_call_summaries import _serverless_conn_str

SQL_TOKEN_ATTR = 1256

def _token():
    # process_timeout=60: the default 10s AzureCli subprocess timeout is flaky here.
    t = AzureCliCredential(process_timeout=60).get_token('https://database.windows.net/.default').token
    b = t.encode('utf-16-le')
    return struct.pack(f'<I{len(b)}s', len(b), b)

def _conn(cs):
    return pyodbc.connect(cs, attrs_before={SQL_TOKEN_ATTR: _token()})

CALLS_SQL = """
SELECT cr.call_review_id, ct.call_time, cr.opp_id,
       xo.account_id, te.employee_email AS owner_email, te.employee_name AS owner_name,
       cr.stage_before_call, ct.summary
FROM        [transcripts_lookup].[Call_Review]     cr
INNER JOIN  [transcripts_lookup].[Call_Transcript] ct ON cr.call_review_id = ct.call_review_id
INNER JOIN  [transcripts_lookup].[Opportunity]     xo ON cr.opp_id      = xo.opp_id
LEFT  JOIN  [transcripts_lookup].[Employee]        te ON xo.employee_id = te.employee_id
WHERE LEN(cr.opp_id) = 18
"""

def _opps_sql(opp_ids):
    ids = ",".join("'" + i.replace("'", "''") + "'" for i in opp_ids)
    return f"""
WITH snap_latest AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY Opp_Id ORDER BY snapshot_date DESC) AS rn
    FROM [rep].[trf_opp_daily_snapshot_new] WHERE Opp_Id IN ({ids})
),
stage_sku AS (
    SELECT N.Opportunity_id AS Opp_Id, MAX(N.StageName) AS SKU_Stage,
           SUM(ISNULL(N.NACV_USD,0)) AS SKU_NACV_USD
    FROM [src].[sku_nacv_fact] N
    WHERE N.Period = 'Period_1' AND N.Opportunity_id IN ({ids})
    GROUP BY N.Opportunity_id
)
SELECT o.Id AS Opportunity_Id, o.AccountId, a.Name AS Account_Name,
       o.StageName AS Current_Stage_Live, sk.SKU_Stage AS Current_Stage_SKU,
       o.CreatedDate, o.CloseDate,
       ISNULL(o.NACV__c,0) AS NACV, ISNULL(o.Total_ARR__c,0) AS Total_ARR,
       ISNULL(sk.SKU_NACV_USD,0) AS SKU_NACV_USD, o.CurrencyIsoCode,
       ISNULL(bts.BTS_Geo,'Unassigned') AS Geo,
       ISNULL(bts.BTS_RegionFamily,'Unassigned') AS Geo_Bucket,
       s.Stage_Age, s.S1_Age, s.snapshot_date AS Last_Snapshot,
       s.Stage_1_start_date, s.Stage_2_start_date, s.Stage_3_start_date,
       s.Stage_4_start_date, s.Stage_5_start_date
FROM [sfdc_trf].[opportunity_live] o
LEFT JOIN [sfdc_trf].[account_live] a ON o.AccountId = a.Id
LEFT JOIN snap_latest s               ON s.Opp_Id = o.Id AND s.rn = 1
LEFT JOIN stage_sku   sk              ON sk.Opp_Id = o.Id
LEFT JOIN [sharepoint].[Map_Booking_Team_Static_live] bts
       ON o.Bookings_Team_static__c = bts.Bookings_Team_Static AND bts.ActiveTeam = 'Active'
WHERE o.IsDeleted = 0 AND o.Id IN ({ids})
"""

def run():
    scs = _serverless_conn_str()
    raw_calls = pd.read_sql("SELECT COUNT(*) n, SUM(CASE WHEN LEN(opp_id)=18 THEN 1 ELSE 0 END) n18 "
                            "FROM [transcripts_lookup].[Call_Review] cr "
                            "INNER JOIN [transcripts_lookup].[Call_Transcript] ct ON cr.call_review_id=ct.call_review_id",
                            _conn(scs)).iloc[0]
    calls = pd.read_sql(CALLS_SQL, _conn(scs))
    opp_ids = calls['opp_id'].dropna().unique().tolist()
    opps = pd.read_sql(_opps_sql(opp_ids), _conn(SYNAPSE_CONN_STR))
    merged = calls.merge(opps, left_on='opp_id', right_on='Opportunity_Id', how='left')

    dedup = merged.drop_duplicates('opp_id')
    results = []
    def chk(name, ok, detail):   # hard invariant -- a FAIL means the query is wrong
        results.append((name, 'PASS' if ok else 'FAIL', detail))
    def soft(name, ok, detail):  # data-quality gate -- WARN (filter/clamp), not a query bug
        results.append((name, 'PASS' if ok else 'WARN', detail))
    def warn(name, detail):      # informational -- a number to know, never a gate
        results.append((name, 'INFO', detail))

    # --- Hallucination / grain integrity (hard invariants) ---
    chk("calls.call_review_id unique (no duplicate call rows)",
        calls['call_review_id'].is_unique, f"{len(calls)} rows / {calls['call_review_id'].nunique()} distinct")
    chk("merge did not fan out (len(merged)==len(calls)) -> no invented calls",
        len(merged) == len(calls), f"calls={len(calls)} merged={len(merged)}")
    chk("snapshot deduped to 1 row/opp (rn=1 worked)",
        opps['Opportunity_Id'].is_unique, f"{len(opps)} rows / {opps['Opportunity_Id'].nunique()} opps")
    # orphans: real upstream gap, not a query bug -> drop with dropna(subset=['Opportunity_Id'])
    n_orphan = int(merged['Opportunity_Id'].isna().sum())
    soft("no orphan opps (18-char call opp missing from opportunity_live -> filter)",
         n_orphan == 0, f"{n_orphan} of {len(merged)} call rows unmatched ({n_orphan/len(merged)*100:.2f}%)")

    # --- NACV inflation / over-indexing ---
    nacv_call_grain = merged['NACV'].sum()
    nacv_opp_grain  = dedup['NACV'].sum()
    factor = nacv_call_grain / nacv_opp_grain if nacv_opp_grain else float('nan')
    chk("opp-grain NACV reconciles to source (dedup sum == opps sum)",
        round(nacv_opp_grain, 2) == round(opps['NACV'].sum(), 2),
        f"dedup=${nacv_opp_grain:,.0f} source=${opps['NACV'].sum():,.0f}")
    warn("NACV inflation factor if summed on merged frame (MUST dedupe first)",
         f"call-grain=${nacv_call_grain:,.0f} is {factor:.2f}x the true opp-grain=${nacv_opp_grain:,.0f}")
    # over-indexing: does one opp dominate only because of call fan-out?
    top_call = merged.groupby('opp_id')['NACV'].sum().max()  # inflated per-opp
    top_true = dedup.set_index('opp_id')['NACV'].max()
    warn("top-opp NACV: inflated vs true",
         f"call-grain top opp=${top_call:,.0f} vs true=${top_true:,.0f}")
    # sku vs live NACV reconciliation (product-grain summed vs opp-grain)
    both = opps[(opps['NACV'] > 0) & (opps['SKU_NACV_USD'] > 0)]
    corr = both['NACV'].corr(both['SKU_NACV_USD']) if len(both) > 2 else float('nan')
    warn("sku_nacv_fact summed-NACV vs opportunity_live NACV__c correlation",
         f"corr={corr:.3f} over {len(both)} opps (definitions differ; expect high but not 1.0)")

    # --- Value sanity ---
    ct = pd.to_datetime(merged['call_time'], errors='coerce', utc=True)
    chk("call_time all parseable", ct.notna().all(), f"{ct.isna().sum()} unparseable")
    chk("no future call_time", (ct <= pd.Timestamp.now(tz='UTC')).all(skipna=True),
        f"{(ct > pd.Timestamp.now(tz='UTC')).sum()} in the future")
    for c in ['Stage_Age', 'S1_Age']:
        neg = (pd.to_numeric(merged[c], errors='coerce') < 0).sum()
        chk(f"{c} non-negative", neg == 0, f"{neg} negative values")
    # per-stage start dates monotonic where present
    sd = merged[[f'Stage_{i}_start_date' for i in range(1, 6)]].apply(pd.to_datetime, errors='coerce')
    viol = 0
    for i in range(1, 5):
        pair = sd[[f'Stage_{i}_start_date', f'Stage_{i+1}_start_date']].dropna()
        viol += (pair.iloc[:, 1] < pair.iloc[:, 0]).sum()
    soft("stage start dates monotonic (Stage_i <= Stage_i+1 -> clamp neg durations)",
         viol == 0, f"{viol} inversions")
    # call within opp lifecycle window (soft)
    cd = pd.to_datetime(merged['CreatedDate'], errors='coerce', utc=True)
    outside = ((ct < cd - pd.Timedelta(days=30))).sum()
    warn("calls dated >30d BEFORE opp CreatedDate (soft anomaly)", f"{outside} of {len(merged)} rows")

    # --- Coverage (known losses, not failures) ---
    warn("call rows dropped by LEN(opp_id)=18 filter (hashed opps can't cross pools)",
         f"{int(raw_calls['n'] - raw_calls['n18'])} of {int(raw_calls['n'])} raw calls "
         f"({(1 - raw_calls['n18']/raw_calls['n'])*100:.1f}%)")
    warn("distinct opps in output vs all opps-with-calls",
         f"{dedup['opp_id'].nunique()} joinable / {calls['opp_id'].nunique()} with 18-char id")

    print(pd.DataFrame(results, columns=['check', 'status', 'evidence']).to_string(index=False))
    fails = [r for r in results if r[1] == 'FAIL']
    print(f"\n{len(results)} checks | {sum(r[1]=='PASS' for r in results)} PASS | "
          f"{len(fails)} FAIL | {sum(r[1]=='WARN' for r in results)} WARN | "
          f"{sum(r[1]=='INFO' for r in results)} INFO")
    return 1 if fails else 0   # exit non-zero only on hard-invariant FAIL

if __name__ == '__main__':
    sys.exit(run())
