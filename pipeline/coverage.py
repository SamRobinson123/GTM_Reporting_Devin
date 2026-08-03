import pandas as pd
from config import DATA, OUTPUT, QUARTERS, EXCLUDED_TEAMS, geo_bucket, stage_bucket

nn = lambda v: None if v is None or pd.isna(v) else v   # NaN -> None (pandas sum(min_count=1) leaves NaN, not None)

def _weekly_curve(weekly, geo, region=None, territory=None, target=None, by='QuarterWeek', key='week_of_quarter'):
    """One coverage row per `by`-group (a week, or a named timepoint like 'day1') for
    a single geo / region / territory slice.

    `target` is None wherever no team under this slice has a Target_Monthly.csv
    match (e.g. APAC Asia AGE/SEA) — handled the same as any other missing target.
    `by`/`key` let this same function emit both the weekly coverage curve (grouped
    on the source QuarterWeek column) and the timepoint comparison (grouped on a
    'timepoint' label) without duplicating the open_pipe/booked/coverage math.
    """
    rows = []
    for k, wk in weekly.groupby(by):
        open_pipe = wk.loc[wk.Stage == 'Open',       'Cal_IACV'].sum()
        booked    = wk.loc[wk.Stage == 'Closed Won', 'Cal_IACV'].sum()
        ltb       = (target - booked) if target is not None else None
        cov       = (open_pipe / ltb) if (ltb is not None and ltb > 0) else None
        # 'as_of' carries an explicit as-of date for timepoint rows (all rows in a
        # timepoint group share one label-level date, e.g. 'day1' -> quarter start);
        # weekly rows have no 'as_of' column, so they fall back to the original
        # per-group earliest-snapshot date.
        snap_date = wk['as_of'].iloc[0] if 'as_of' in wk.columns else wk.snapshot_date.min()
        rows.append({key: k, 'snapshot_date': snap_date,
                     'Geo': geo, 'Region': region, 'Territory': territory,
                     'open_pipe': open_pipe, 'booked': booked,
                     'target': target, 'LTB': ltb, 'coverage': cov})
    return rows

def _targets(bts, territory_targets):
    """Bottom-up targets: `territory_targets` (one quarter's slice of Target_Monthly.csv)
    rolled up through this bts mapping, so Territory -> Region -> Geo -> All reconcile
    exactly. Mutates bts['TerritoryTarget'] in place — call once per quarter, since
    each quarter in QUARTERS carries its own targets dict.
    """
    bts['TerritoryTarget'] = bts['Bookings_Team_Static'].map(territory_targets)
    territory_target = bts.set_index('Bookings_Team_Static')['TerritoryTarget'].to_dict()
    region_target = bts.groupby('BTS_Region')['TerritoryTarget'].sum(min_count=1).to_dict()
    geo_target = bts.groupby('Geo')['TerritoryTarget'].sum(min_count=1).to_dict()
    all_target = bts['TerritoryTarget'].sum(min_count=1)
    return territory_target, region_target, geo_target, all_target

def _all_grains(frame, tgt, by, key):
    """The four standard output grains (All / Geo / Geo x Region / Geo x Region x
    Territory), shared verbatim by the weekly coverage curve and the timepoint
    comparison — `frame` just needs Geo/BTS_Region/BTS_Territory/Stage/Cal_IACV
    columns and a `by` column to group on."""
    territory_target, region_target, geo_target, all_target = tgt
    rows = _weekly_curve(frame, 'All', target=nn(all_target), by=by, key=key)
    for geo, grp in frame.groupby('Geo'):                                  # per-geo curves
        rows += _weekly_curve(grp, geo, target=nn(geo_target.get(geo)), by=by, key=key)
    for (geo, region), grp in frame.groupby(['Geo', 'BTS_Region']):        # per-region drill-down
        rows += _weekly_curve(grp, geo, region=region, target=nn(region_target.get(region)), by=by, key=key)
    for (geo, region, territory), grp in frame.groupby(['Geo', 'BTS_Region', 'BTS_Territory']):  # per-territory
        rows += _weekly_curve(grp, geo, region=region, territory=territory,
                               target=nn(territory_target.get(territory)), by=by, key=key)
    return rows

def _standing_at(snap, as_of, qs, qe):
    """Standing pipe as of `as_of`, using the SAME rule as the verified current-week
    logic below: latest row per opp inside that day's own quarter-week window,
    CloseDate checked only AFTER picking the latest row. Reproduces the current-week
    frame exactly when as_of == the latest available snapshot date (verified against
    the Week 31 PBI-reconciled figures: $90.0320M open pipe at every grain). Falls
    back to the newest snapshot_date <= as_of so a skipped ETL day never blanks a
    timepoint column. Matched on QuarterStartDate as well as QuarterWeek so a
    lookback landing in the pre-quarter buffer can't collide with this quarter's
    own week numbering.
    """
    d   = snap.loc[snap['snapshot_date'] <= as_of, 'snapshot_date'].max()
    ref = snap.loc[snap['snapshot_date'] == d].iloc[0]
    win = snap[(snap['QuarterStartDate'] == ref['QuarterStartDate']) &
               (snap['QuarterWeek'] == ref['QuarterWeek']) &
               (snap['snapshot_date'] <= d)]
    out = win.groupby('Opp_Id').last().reset_index()
    out = out[(out['CloseDate'] >= qs) & (out['CloseDate'] <= qe)]
    return d, out

def _quarter_rows(snap, q, tgt):
    """Weekly + timepoint rows for one QUARTERS entry `q`. A quarter with no
    snapshots yet gets a single 'current standing' point instead of a weekly
    progression; everything else is the original, PBI-reconciled single-quarter
    logic, moved in verbatim.
    """
    q_start, q_end = pd.Timestamp(q['start']), pd.Timestamp(q['end'])
    mx = snap['snapshot_date'].max()

    if q_start > mx:
        # Future quarter: nothing has been snapshotted INSIDE it yet, so there's no
        # weekly progression — emit a single 'current' weekly row (QuarterWeek=1) so
        # the existing weekly table keeps working unmodified. But opps already
        # landing in this quarter (by CloseDate) exist in the snapshot feed today
        # AND up to a week ago, so "1 Week Ago"/"1 Day Ago" standing for this
        # quarter's eventual pipe IS answerable with data we already have — only
        # 'day1' (Pre-Q) genuinely can't exist yet, since there's no day 1 until the
        # quarter starts. Reuses the same _standing_at() rule as the in-flight
        # quarter's day_ago, just scoped to THIS quarter's CloseDate range.
        fut = snap[snap['snapshot_date'] == mx].groupby('Opp_Id').last().reset_index()
        fut = fut[(fut['CloseDate'] >= q_start) & (fut['CloseDate'] <= q_end)]
        fut_weekly = fut.assign(QuarterWeek=1, as_of=mx)

        d7, wk_ago  = _standing_at(snap, mx - pd.Timedelta(days=7), q_start, q_end)
        d1, day_ago = _standing_at(snap, mx - pd.Timedelta(days=1), q_start, q_end)
        fut_tp = pd.concat([
            wk_ago .assign(timepoint='wk_ago',  as_of=d7),
            day_ago.assign(timepoint='day_ago', as_of=d1),
            fut    .assign(timepoint='current', as_of=mx),
        ], ignore_index=True)
        return (_all_grains(fut_weekly, tgt, by='QuarterWeek', key='week_of_quarter'),
                _all_grains(fut_tp,     tgt, by='timepoint',   key='timepoint'))

    # A deal only belongs to THIS quarter's coverage if its CloseDate falls inside
    # it. The daily snapshot table keeps reporting every historically-Won (and
    # future-dated open) opp every day regardless of quarter — some Won rows here
    # have CloseDates back to 2013 and open rows out to 2099. Without this filter,
    # open_pipe/booked silently pull in billions from deals closing in other
    # quarters entirely.
    in_q = snap[(snap['snapshot_date'] >= q_start) & (snap['snapshot_date'] <= q_end)]
    current_week = in_q['QuarterWeek'].max()
    in_q_valid = in_q[(in_q['CloseDate'] >= q_start) & (in_q['CloseDate'] <= q_end)]

    # Weeks 2..N-1: filter to CloseDate-in-quarter first (what was true AS OF that
    # historical week), then take the EARLIEST snapshot per opp in that week — its
    # start-of-week balance. Skips week 1 (handled separately below) and the current
    # in-flight week (handled further below).
    past = in_q_valid[(in_q_valid['QuarterWeek'] != 1) & (in_q_valid['QuarterWeek'] != current_week)]
    past = past.groupby(['Opp_Id','QuarterWeek']).first().reset_index()

    # Week 1: each opp's LATEST snapshot AT OR BEFORE the quarter boundary — usually
    # exactly QUARTER_START, falling back a day or two only if that exact date has no
    # snapshot (e.g. a weekend/holiday quarter start). Deliberately NO fallback to a
    # later in-quarter date for opps missing at the boundary: some opps first appear
    # in the feed 1-4 days into the quarter (created right at the boundary but not
    # captured until the ETL's next run, or genuinely new pipe added that week), and
    # PBI's own "Pre-Q Day 1" figure does not count them either — including them via
    # a later-date fallback was the actual bug (verified against the Week 31 PBI
    # deck: with the fallback, every region matched to within $0.03M or exactly;
    # without it, the same 31 opps reappeared as ~$1.9M of week-1 overstatement).
    # Also restricted to opps tracked somewhere in-quarter, since 28 opps exist only
    # in the pre-quarter buffer and never appear again (closed/reassigned right at
    # the boundary) — without this they'd resurrect as phantom week-1 pipe too.
    # Skipped entirely if week 1 IS the current in-flight week (quarter just
    # started) — the current-week logic below already does the right thing then.
    if current_week == 1:
        week1 = in_q_valid.iloc[0:0]   # empty — current-week branch handles it instead
    else:
        in_q_opp_ids = set(in_q['Opp_Id'])
        week1 = snap[snap['snapshot_date'] <= q_start].groupby('Opp_Id').last().reset_index()
        week1 = week1[week1['Opp_Id'].isin(in_q_opp_ids)]
        week1 = week1[(week1['CloseDate'] >= q_start) & (week1['CloseDate'] <= q_end)]
        week1['QuarterWeek'] = 1

    # Current in-flight week: take each opp's LATEST snapshot within the current
    # week's own date range FIRST, THEN check CloseDate. Filtering CloseDate before
    # grouping (like `past` does) is wrong here — an opp that slipped out of the
    # quarter mid-week has its post-slip rows dropped by the filter, so `.last()`
    # would resurrect its last PRE-slip row (still "Open") as if it were current.
    # Checking CloseDate only after picking the true latest row correctly drops
    # deals that have actually slipped by today, instead of resurrecting a stale
    # pre-slip snapshot as "current" open pipe. The snapshot_date guard keeps this
    # from ever matching a pre-quarter buffer row that coincidentally shares the
    # same week number from a prior quarter's own numbering.
    current = in_q[in_q['QuarterWeek'] == current_week].groupby('Opp_Id').last().reset_index()
    current = current[(current['CloseDate'] >= q_start) & (current['CloseDate'] <= q_end)]

    weekly = pd.concat([week1, past, current], ignore_index=True)
    weekly_rows = _all_grains(weekly, tgt, by='QuarterWeek', key='week_of_quarter')

    # Timepoint frame for slides 2/3. Per explicit user decision, "1 Week Ago" is the
    # prior week's own pinned start-of-week snapshot (already computed above as part
    # of `weekly`), NOT a day-relative today-minus-7 — so only "1 Day Ago" needs the
    # new _standing_at() helper; the other three timepoints reuse existing frames.
    mx_q = in_q['snapshot_date'].max()
    wk_ago = weekly[weekly['QuarterWeek'] == current_week - 1] if current_week > 1 else weekly.iloc[0:0]
    wk_ago_asof = wk_ago['snapshot_date'].min() if len(wk_ago) else None
    d1, day_ago = _standing_at(snap, mx_q - pd.Timedelta(days=1), q_start, q_end)

    tp = pd.concat([
        week1  .assign(timepoint='day1',    as_of=q_start),
        wk_ago .assign(timepoint='wk_ago',  as_of=wk_ago_asof),
        day_ago.assign(timepoint='day_ago', as_of=d1),
        current.assign(timepoint='current', as_of=mx_q),
    ], ignore_index=True)
    timepoint_rows = _all_grains(tp, tgt, by='timepoint', key='timepoint')

    return weekly_rows, timepoint_rows

def coverage():
    snap = pd.read_parquet(DATA / 'snapshot.parquet')
    bts  = pd.read_parquet(DATA / 'bts.parquet')           # geo/region/territory come from the mapping table
    # pull.py's SQL excludes EXCLUDED_TEAMS from snap/sku going forward, but a
    # cached snapshot.parquet pulled before a team was added to that list (e.g.
    # AMS Sealights) still has its rows — filter here too so a re-run doesn't
    # require a fresh Synapse pull. BTS_SQL has no such filter at all (only
    # ActiveTeam='Active'), so bts needs the same filter or an excluded team with
    # its own self-mapped BTS_Region/BTS_Territory still shows up as an empty row.
    snap = snap[~snap['Bookings_Team_static'].isin(EXCLUDED_TEAMS)]
    bts  = bts[~bts['Bookings_Team_Static'].isin(EXCLUDED_TEAMS)]
    bts['Geo'] = bts['BTS_RegionFamily'].apply(geo_bucket)
    snap['Stage'] = snap['Raw_Stage'].apply(stage_bucket)  # derive from Raw_Stage — Stage_Pipe_Category is unreliable

    # Case/whitespace-insensitive join key — some historical snapshot rows carry a
    # team name that differs from the live mapping only in casing (e.g. snapshot's
    # 'EMEA Core Benelux' vs bts's 'EMEA Core BeNeLux'). An exact-match merge drops
    # those into 'Unassigned' instead of their real region, understating it (this is
    # what caused EMEA North to read ~$2.75M low against the Week 31 PBI deck).
    snap['_team_key'] = snap['Bookings_Team_static'].str.strip().str.lower()
    bts['_team_key']  = bts['Bookings_Team_Static'].str.strip().str.lower()
    snap = snap.merge(bts[['_team_key','Geo','BTS_Region','BTS_Territory']], on='_team_key', how='left')
    snap['Geo']          = snap['Geo'].fillna('Unassigned')
    snap['BTS_Region']    = snap['BTS_Region'].fillna('Unassigned')
    snap['BTS_Territory'] = snap['BTS_Territory'].fillna('Unassigned')

    snap['CloseDate']        = pd.to_datetime(snap['CloseDate'])
    snap['snapshot_date']    = pd.to_datetime(snap['snapshot_date'])
    snap['QuarterStartDate'] = pd.to_datetime(snap['QuarterStartDate'])
    snap = snap.sort_values('snapshot_date')

    # One pass per quarter in config.QUARTERS (today: the in-flight quarter + the
    # next one). Each quarter gets its own bottom-up targets (_targets mutates
    # bts['TerritoryTarget'], so it's recomputed every iteration) and is stamped
    # with metadata so the dashboard can select/filter by quarter.
    weekly_rows, tp_rows = [], []
    mx = snap['snapshot_date'].max()
    for q in QUARTERS:
        tgt = _targets(bts, q['targets'])
        w, t = _quarter_rows(snap, q, tgt)
        meta = {'quarter': q['label'], 'quarter_start': q['start'], 'cov_benchmark': q['benchmark'],
                'is_current': pd.Timestamp(q['start']) <= mx <= pd.Timestamp(q['end']),
                'is_future':  pd.Timestamp(q['start']) > mx}
        weekly_rows += [dict(r, **meta) for r in w]
        tp_rows     += [dict(r, **meta) for r in t]

    df = pd.DataFrame(weekly_rows).sort_values(['quarter', 'Geo', 'Region', 'Territory', 'week_of_quarter'])
    # Quarter-aware WoW: without grouping on `quarter` too, Q4's single standing row
    # would diff against Q3's last week instead of showing no WoW at all.
    df['coverage_wow'] = df.groupby(['quarter', 'Geo', 'Region', 'Territory'], dropna=False)['coverage'].diff()

    tp = pd.DataFrame(tp_rows).sort_values(['quarter', 'Geo', 'Region', 'Territory', 'timepoint'])

    OUTPUT.mkdir(exist_ok=True)
    df.to_parquet(OUTPUT / 'gtm_coverage.parquet', index=False)
    df.to_json(OUTPUT / 'gtm_coverage.json', orient='records', date_format='iso')   # iso dates -> dashboard/index.html reads this
    tp.to_parquet(OUTPUT / 'gtm_timepoints.parquet', index=False)
    tp.to_json(OUTPUT / 'gtm_timepoints.json', orient='records', date_format='iso')

    for q in QUARTERS:
        qdf = df[df['quarter'] == q['label']]
        print(f"{q['label']}: {qdf.week_of_quarter.nunique()} week(s) across {qdf.Geo.nunique()} geos"
              f"{' (standing only, quarter not started)' if qdf['is_future'].any() else ''}")

if __name__ == '__main__':
    coverage()
