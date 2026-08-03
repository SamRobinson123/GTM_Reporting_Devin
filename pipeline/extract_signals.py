"""
Turn data/call_summaries.csv (pulled live from Synapse by pull_call_summaries.py,
one row per call, free-text `summary`) into the per-opp binary signal CSV the
model/dashboard docs expect (call-signals.md). Simple keyword match per call,
then any-call-fires-it rollup to one row per opp_id.
"""
import pandas as pd
from config import CALL_SUMMARIES_CSV, SIGNALS_CSV, SIGNAL_COLS

TRANSCRIPTS_CSV = CALL_SUMMARIES_CSV

# One regex per signal — case-insensitive substring/pattern match on `summary`.
# NOTE: dashboard/index.html mirrors these in SIGNAL_PATTERNS to highlight the matching
# phrase inside each call summary — keep the two copies in sync if you edit a pattern.
PATTERNS = {
    'risk_building_own_tool':    r'build(?:ing)? (?:their|its|our|an?) own tool|in-house tool|home-?grown|internal tool|custom(?:-| )built tool',
    'risk_competitor_present':   r'competitor|competing (?:product|vendor|solution|tool)',
    'risk_needs_business_case':  r'business case|roi justification|budget approval|cost justification',
    'win_urgency_signal':        r'urgen(?:t|cy)|deadline|asap|time-sensitive',
    'win_renewal_language':      r'renew(?:al|ing|s)?',
    'win_active_negotiation':    r'negotiat',
    'win_champion_present':      r'champion',
    'win_planning_rollout':      r'roll-?out|rollout|implementation plan|go-?live|deployment plan',
    'win_stakeholder_aligned':   r'stakeholder',
    'win_explicit_commitment':   r'commit(?:ted|ment|s)?|agreed to (?:move forward|proceed|purchase|sign)',
}

def extract_signals():
    df = pd.read_csv(TRANSCRIPTS_CSV)
    summary = df['summary'].fillna('')

    for col in SIGNAL_COLS:
        df[col] = summary.str.contains(PATTERNS[col], case=False, regex=True).astype(int)

    signals = df.groupby('opp_id')[SIGNAL_COLS].max().reset_index()   # any call fires it -> opp-level 1
    signals.to_csv(SIGNALS_CSV, index=False)
    print(f"Extracted signals for {len(signals)} opps from {len(df)} calls")
    return signals

if __name__ == '__main__':
    extract_signals()
