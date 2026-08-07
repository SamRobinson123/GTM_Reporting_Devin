import os
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

ROOT        = Path(__file__).parent.parent
DATA        = ROOT / 'data'
OUTPUT      = ROOT / 'output'
MODELS      = ROOT / 'models'
SIGNALS_CSV = ROOT / 'data' / 'call_signals_features.csv'
CALL_SUMMARIES_CSV = ROOT / 'data' / 'call_summaries.csv'
TARGET_MONTHLY_CSV = ROOT / 'Target_Monthly.csv'

load_dotenv(ROOT / '.env')            # load Synapse creds from the .env at repo root
SYNAPSE_CONN_STR = os.environ['SYNAPSE_CONN_STR']
VAULT_ROOT = os.environ.get('GTM_VAULT_PATH')   # optional Obsidian vault; render_vault skips if unset

QUARTER_STARTS = ['2026-07-01', '2026-10-01']   # oldest first; [0] MUST stay the in-flight
# quarter — PRE_QUARTER_BUFFER_START and coverage.py's verified week-1 anchor logic both
# assume the buffer sits immediately before QUARTER_STARTS[0]. When Q4 becomes current,
# roll this list forward (and re-pull) rather than reordering it.

def q_end(start):
    """Last day of the 3-month quarter beginning `start`."""
    return (pd.Timestamp(start) + pd.DateOffset(months=3) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')

def fq_label(start):
    """'2026-07-01' -> 'Q3 FY26' (Tricentis fiscal year == calendar year)."""
    t = pd.Timestamp(start)
    return f"Q{(t.month - 1) // 3 + 1} FY{t.year % 100}"

QUARTER_START = QUARTER_STARTS[0]      # unchanged meaning downstream — the in-flight quarter
QUARTER_END   = q_end(QUARTER_START)
SNAP_END      = q_end(QUARTER_STARTS[-1])   # pull.py fetches through here so one pull covers
                                              # every quarter in QUARTERS (CloseDate scoping
                                              # still happens per-quarter in coverage.py)

# Pull.py also grabs this many days of snapshot history BEFORE QUARTER_START, so
# week 1 can anchor to the true last-snapshot-of-prior-quarter baseline instead of
# the first in-quarter snapshot. Some opps enter the daily snapshot feed 1-4 days
# late (created right at the quarter boundary but not captured until the ETL's next
# run) — without a buffer, week 1 picks up their first available (post-boundary) row
# as if it were the day-1 state, overstating day-1 pipe. Matches Coverage Curve
# Analysis/backend/coverage_builder.py's ENTRY_BUFFER pattern.
PRE_QUARTER_BUFFER_START = (pd.Timestamp(QUARTER_START) - pd.Timedelta(days=14)).strftime('%Y-%m-%d')

# Target_Monthly.csv is read ONCE here (not once per loader) — stripping both the column
# names and every object column's values, since the raw CSV has stray whitespace in
# ' Target_Type ', ' Geo ', ' GeoSubTerritory_AccountOwnerBookingsTeam' that would
# otherwise silently create blank-key rows and zero out real teams.
_TARGETS_RAW = pd.read_csv(TARGET_MONTHLY_CSV, low_memory=False)
_TARGETS_RAW.columns = [c.strip() for c in _TARGETS_RAW.columns]
for _c in _TARGETS_RAW.select_dtypes(include='object').columns:
    _TARGETS_RAW[_c] = _TARGETS_RAW[_c].str.strip()

def _target_by_team(target_type, quarter_start=QUARTER_START):
    """Team x month DataFrame for one Target_Type, for the 3 months of the quarter
    starting `quarter_start` — monthly, not summed to a single quarter total, so
    callers (pipe_create.py's weekly allocator) can prorate partial weeks themselves.
    Shared by load_territory_targets() and load_pipe_create_targets() so the CSV is
    parsed exactly once (_TARGETS_RAW above) and the month-column derivation lives
    in exactly one place.
    """
    start = pd.Timestamp(quarter_start)
    month_cols = [f"M{(start + pd.DateOffset(months=i)).strftime('%Y%m')}" for i in range(3)]
    df = _TARGETS_RAW[_TARGETS_RAW['Target_Type'] == target_type]
    return df.groupby('GeoSubTerritory_AccountOwnerBookingsTeam')[month_cols].sum()

def load_territory_targets(quarter_start=QUARTER_START):
    """Per-Territory Bookings targets for the quarter starting `quarter_start`, from
    Target_Monthly.csv.

    `GeoSubTerritory_AccountOwnerBookingsTeam` matches `Bookings_Team_Static` (the
    live Synapse mapping table) almost exactly — all but 2 of 28 teams (APAC Asia
    AGE/SEA, a recent split finance hasn't allocated a target to yet; the parent
    'APAC Asia' team still has one). Region/Geo targets are summed bottom-up from
    this in coverage.py via the bts mapping, so Territory -> Region -> Geo -> All
    always reconcile exactly — no separate hardcoded Geo dict to keep in sync.
    """
    return _target_by_team('Bookings', quarter_start).sum(axis=1).to_dict()

TERRITORY_TARGETS = load_territory_targets()

def load_pipe_create_targets(quarter_start=QUARTER_START):
    """Per-Territory Pipe Create $ target (Target_Type == 'Pipeline') and opp-count
    target (Target_Type == 'Opportunities'), both monthly, for the quarter starting
    `quarter_start`. Returns (pipe_target_by_month, opp_target_by_month) — two
    team x month DataFrames.

    ASP is NOT a row in this file — always derive it as pipe_target / opp_target at
    matching grain. Same team-key match and same 2 missing teams (APAC Asia AGE/SEA)
    as Bookings targets. The opp-count target's unit is unconfirmed: its rows carry
    a Product dimension, so it may count opp-product-lines rather than distinct
    opps — treat opp-count/ASP attainment as provisional until reconciled.
    """
    return _target_by_team('Pipeline', quarter_start), _target_by_team('Opportunities', quarter_start)

def quarter_week(d, quarter_start=QUARTER_START):
    """Week-of-quarter (1-based, Mon-Sun) for date `d` — reproduces the source
    snapshot table's own QuarterWeek column exactly (verified against every
    in-quarter date). Used only to build the forward-looking week calendar for
    pipe-create target allocation in pipe_create.py — actuals should read
    snap['QuarterWeek'] directly, never re-derive it with this.
    """
    anchor = pd.Timestamp(quarter_start)
    anchor = anchor - pd.Timedelta(days=anchor.weekday())   # Monday of the week containing quarter_start
    return (pd.Timestamp(d) - anchor).days // 7 + 1

COVERAGE_BENCHMARK = {'Q3 FY26': 3.5, 'Q4 FY26': 4.0}   # the deck's "needed coverage" line —
                                                          # a display benchmark, not a dollar target

QUARTERS = [{
    'label': fq_label(s), 'start': s, 'end': q_end(s),
    'targets': load_territory_targets(s),
    'benchmark': COVERAGE_BENCHMARK.get(fq_label(s)),
} for s in QUARTER_STARTS]

EXCLUDED_TEAMS = ['Account Management', 'Global', 'QAS Account Management', 'AMS Sealights']
EXCLUDED_STAGES = [
    'Closed - Duplicate', 'Stage 6 - Closed - Admin', 'Stage 7 - Churned',
    'Opportunity Rejected', 'Stage 0 - Renewal Outreach Not Started', '0 - First Interaction',
]

CAT_FEATURES    = ['Deal_Type', 'Source', 'Segment', 'Product']
NUM_FEATURES    = ['Stage_Age', 'S1_Age', 'NextStep_Age']
# call sentiment — NOT model features; used only by the agent/dashboard layer
SIGNAL_COLS     = [
    'risk_building_own_tool', 'risk_competitor_present', 'risk_needs_business_case',
    'win_urgency_signal', 'win_renewal_language', 'win_active_negotiation',
    'win_champion_present', 'win_planning_rollout', 'win_stakeholder_aligned',
    'win_explicit_commitment',
]

def geo_bucket(rf):
    """Map BTS_RegionFamily → the 4 reporting geos. Values are prefixed APAC, not APJ."""
    if rf and ('pubsec' in rf.lower() or 'public sector' in rf.lower()): return 'Public Sector'
    if rf and rf.startswith('AMS'):  return 'AMS'
    if rf and rf.startswith('EMEA'): return 'EMEA'
    if rf and rf.startswith('APAC'): return 'APAC'
    return 'Unassigned'

CLOSED_STAGES     = {'Closed Deferred', 'Closed Lost'}
CLOSED_WON_STAGES = {'6 - Closed/Pending', 'Closed Won', 'Stage 5 - Closed Won'}

def stage_bucket(raw_stage):
    """StageName-derived bucket — mirrors the Stage CASE in pull.py's SKU_SQL, applied here to
    Raw_Stage from the snapshot table. Do not use Stage_Pipe_Category: it's precomputed upstream
    and silently folds Closed Deferred into its 'Lost' value and drops '6 - Closed/Pending' entirely."""
    if raw_stage in CLOSED_WON_STAGES: return 'Closed Won'
    if raw_stage in CLOSED_STAGES:     return 'Closed'
    return 'Open'
