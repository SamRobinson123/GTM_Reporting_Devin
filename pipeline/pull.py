import struct
import pandas as pd
import pyodbc
from azure.identity import AzureCliCredential
from config import DATA, EXCLUDED_TEAMS, EXCLUDED_STAGES, PRE_QUARTER_BUFFER_START, SNAP_END, SYNAPSE_CONN_STR

SQL_COPT_SS_ACCESS_TOKEN = 1256   # pyodbc connection attribute for a raw AAD access token

def _token_struct():
    # Auth comes from `az login` (run once outside this script), not the connection
    # string's Authentication= keyword — the ODBC driver has no "use the CLI's cached
    # login" mode, so we fetch the token ourselves and hand it to pyodbc directly.
    token = AzureCliCredential().get_token('https://database.windows.net/.default').token
    token_bytes = token.encode('utf-16-le')
    return struct.pack(f'<I{len(token_bytes)}s', len(token_bytes), token_bytes)

def get_conn():
    return pyodbc.connect(SYNAPSE_CONN_STR, attrs_before={SQL_COPT_SS_ACCESS_TOKEN: _token_struct()})

PRODUCT_CASE = """
    CASE
        WHEN N.Record_Type IN ('Service','Platinum Support')             THEN 'Recurring Services'
        WHEN N.Family IN ('Tosca OSV','TTA','TEE','Tosca')               THEN 'Tosca'
        WHEN N.Family IN ('Testim','Testim Salesforce','TTA for SFDC',
                          'TTA for SNOW','TTA SNOW',
                          'Tricentis Device Cloud','Mobile')             THEN 'Testim'
        WHEN N.Family IN ('Tosca BI','Tosca DI')                         THEN 'Data Integrity'
        WHEN N.Family IN ('Vera')                                        THEN 'Vera'
        WHEN N.Family IN ('qTest')                                       THEN 'qTest'
        WHEN N.Family IN ('LiveCompare')                                 THEN 'LiveCompare'
        WHEN N.Family IN ('NeoLoad')                                     THEN 'NeoLoad'
        WHEN N.Family IN ('Tricentis Sealights')                         THEN 'Sealights'
        ELSE N.Family
    END
"""

SKU_SQL = f"""
SELECT
    N.Opportunity_id                                            AS Opportunity_Id,
    CASE WHEN N.Deal_Type = 'New Business' THEN 'New Customer'
         ELSE N.Deal_Type END                                   AS Deal_Type,
    CASE WHEN N.Opportunity_Source_Logic = 'Lead Sourced' THEN 'Marketing Sourced'
         ELSE N.Opportunity_Source_Logic END                    AS Source,
    N.Segment,
    {PRODUCT_CASE}                                             AS Product,
    N.NACV_USD - N.Uplift_USD                                  AS Product_NACV,
    CASE
        WHEN N.StageName IN ('Closed Deferred','Closed Lost')                          THEN 'Closed'
        WHEN N.StageName IN ('6 - Closed/Pending','Closed Won','Stage 5 - Closed Won') THEN 'Closed Won'
        WHEN N.StageName IN ('Closed - Duplicate','Stage 6 - Closed - Admin',
                             'Stage 7 - Churned','Opportunity Rejected',
                             '0 - First Interaction')                                  THEN 'Other'
        ELSE 'Open'
    END                                                        AS Stage,
    N.StageName                                                AS Raw_Stage,
    N.Opp_Closed_Date                                          AS CloseDate,
    N.Booking_Team_Static
FROM [src].[sku_nacv_fact] N
WHERE N.Period                = 'Period_1'
  AND N.NACV_USD             != 0
  AND N.Record_Type          IN ('Product','Service','Platinum support')
  AND N.Deal_Type            IN ('New Business','Expansion','Upsell','Professional services')
  AND N.Booking_Team_Static  NOT IN ({','.join(f"'{t}'" for t in EXCLUDED_TEAMS)})
  AND N.Booking_Team_Static  IS NOT NULL
  AND N.StageName            NOT IN ({','.join(f"'{s}'" for s in EXCLUDED_STAGES)})
"""

# Snapshot pull — for the COVERAGE curve, the timepoint comparisons, and pipe create.
# Filtered on snapshot_date (the actual calendar day), not QuarterStartDate (an
# ETL-assigned tag that reflects when a row was recorded, not the deal's own
# CloseDate quarter — see coverage.py's CloseDate filter for why that tag isn't
# trustworthy). Range is [buffer before the FIRST quarter in config.QUARTERS, end of
# the LAST quarter] — one pull covers every quarter config.QUARTERS lists; CloseDate
# and per-quarter scoping happen downstream in coverage.py/pipe_create.py, not here.
# coverage.py reads the source QuarterWeek column directly rather than deriving it.
SNAP_SQL = f"""
SELECT
    snap.Opp_Id,
    snap.snapshot_date,
    snap.Raw_Stage,
    snap.Stage_Pipe_Category,
    snap.Cal_IACV,
    snap.Bookings_Team_static,
    snap.CloseDate,
    snap.QuarterWeek,
    snap.QuarterStartDate
FROM [rep].[trf_opp_daily_snapshot_new] snap
WHERE snap.snapshot_date     >= '{PRE_QUARTER_BUFFER_START}'
  AND snap.snapshot_date     <= '{SNAP_END}'
  AND snap.Bookings_Team_static IS NOT NULL
  AND snap.Bookings_Team_static NOT IN ({','.join(f"'{t}'" for t in EXCLUDED_TEAMS)})
  AND snap.Raw_Stage NOT IN ({','.join(f"'{s}'" for s in EXCLUDED_STAGES)})
"""

# Latest-snapshot age features — for the MODEL. No quarter filter: training spans
# every historical closed deal, so ages must reach all quarters. Daily snapshot →
# latest snapshot_date per opp = most up-to-date ages. Clean CTE, one row per opp.
AGE_SQL = """
WITH latest_snapshot AS (
    SELECT
        Opp_Id, Stage_Age, S1_Age, NextStep_Age,
        ROW_NUMBER() OVER (PARTITION BY Opp_Id ORDER BY snapshot_date DESC) AS rn
    FROM [rep].[trf_opp_daily_snapshot_new]
)
SELECT Opp_Id, Stage_Age, S1_Age, NextStep_Age
FROM latest_snapshot
WHERE rn = 1
"""

# Territory mapping — geo / region / territory come from here, never derived by CASE.
BTS_SQL = """
SELECT Bookings_Team_Static, BTS_Geo, BTS_Region, BTS_Territory, BTS_ProductFamily, BTS_RegionFamily
FROM [sharepoint].[Map_Booking_Team_Static_live]
WHERE ActiveTeam = 'Active'
"""

def pull():
    conn = get_conn()
    sku  = pd.read_sql(SKU_SQL, conn).drop_duplicates()
    snap = pd.read_sql(SNAP_SQL, conn).drop_duplicates()   # snapshot table emits each row twice
    ages = pd.read_sql(AGE_SQL, conn)                       # one row per opp — already deduped by rn=1
    bts  = pd.read_sql(BTS_SQL, conn)                       # territory mapping, cached for offline joins
    sku.to_parquet(DATA / 'sku_nacv.parquet', index=False)
    snap.to_parquet(DATA / 'snapshot.parquet', index=False)
    ages.to_parquet(DATA / 'opp_ages.parquet', index=False)
    bts.to_parquet(DATA / 'bts.parquet', index=False)
    print(f"Pulled {len(sku)} SKU rows, {len(snap)} snapshot rows, {len(ages)} opp ages, {len(bts)} teams")

if __name__ == '__main__':
    pull()
