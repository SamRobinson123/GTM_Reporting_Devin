"""
Ad-hoc pull of raw call summary text, from the transcripts_lookup schema. This
schema lives in the workspace's serverless "Built-in" pool (database AIDatabase),
not the dedicated pool SYNAPSE_CONN_STR otherwise points to -- so we swap Server
host (add -ondemand) and Database in that connection string rather than
hardcoding a second secret in .env.

Only opp_id + summary -- the only two columns anything downstream reads. No
Opportunity table join: opp_stage there reflects stage at call time, not the
opp's current state, and stage logic already has an authoritative source
(tables/opportunity.md's StageName) that this pull must not shadow.
"""
import re
import pyodbc
import pandas as pd
from config import CALL_SUMMARIES_CSV, SYNAPSE_CONN_STR
from pull import SQL_COPT_SS_ACCESS_TOKEN, _token_struct

def _serverless_conn_str(database='AIDatabase'):
    cs = re.sub(r'(Server=(?:tcp:)?)([\w-]+)(\.sql\.azuresynapse\.net)', r'\1\2-ondemand\3', SYNAPSE_CONN_STR, flags=re.I)
    cs = re.sub(r'Database=[^;]+', f'Database={database}', cs, flags=re.I)
    return cs

def get_serverless_conn():
    return pyodbc.connect(_serverless_conn_str(), attrs_before={SQL_COPT_SS_ACCESS_TOKEN: _token_struct()})

CALL_SUMMARY_SQL = """
SELECT
     cr.[opp_id]
    ,ct.[summary]
FROM [transcripts_lookup].[Call_Review] cr
INNER JOIN [transcripts_lookup].[Call_Transcript] ct ON cr.call_review_id = ct.call_review_id
"""

def pull_call_summaries():
    df = pd.read_sql(CALL_SUMMARY_SQL, get_serverless_conn())
    df.to_csv(CALL_SUMMARIES_CSV, index=False)
    print(f"Pulled {len(df)} call summary rows -> {CALL_SUMMARIES_CSV}")
    return df

if __name__ == '__main__':
    pull_call_summaries()
