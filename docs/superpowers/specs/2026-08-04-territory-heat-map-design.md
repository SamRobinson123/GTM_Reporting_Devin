# Territory Heat Map — Design

## Purpose
Replicate the "Territory Heat Map - Territory" pivot table from `Funnel Summary and Territory (1).pbix` in the GTM dashboard, using this pipeline's own data sources instead of the pbix's live Power BI Service dataset (whose DAX/target definitions are not recoverable from the file — it's a `PbiServiceLive` connection with no embedded data model).

## Source of truth for the original visual
- pbix section: `Territory Heat Map - Territory`, a `pivotTable` visual.
- Rows: `Map_Booking_Team_Static.BTS_Geo` → `BTS_Territory` (collapsed by default).
- 15 measure columns; 10 are "VarToTar%" (variance-to-target) with conditional cell coloring:
  - `>= 1.0` (100%+ of target) → green `#9fd5a3`
  - `>= 0.0 and < 0.8` (under 80%) → pink `#f1b4c9`
  - `0.8–0.99` → no fill (default)
- Remaining 5 columns are plain $ amounts (CQ Bookings, CQ Target, Remaining to Target, Open Pipe, Pipe Coverage) with no conditional formatting.

## Scope for this implementation (v1)
Grain and columns are reduced to what real data in this repo supports:

- **Grain: `BTS_Geo` → `BTS_Region`** (not finest-grain `BTS_Territory`). `Target_Monthly.csv`'s `GeoTerritory` column only carries ~26 distinct region-level values (e.g. `AMS East`, `EMEA DevOps`) that align with `BTS_Region`, not the finer territory column. Using finest grain would require allocating region-level targets down arbitrarily — out of scope.
- **Columns** (all with %-to-target conditional coloring, same thresholds/colors as the pbix):
  1. Bookings $ vs. target
  2. Pipe Create $ vs. target
  3. Opp Count vs. target
  4. ASP vs. target (ASP = Pipe Create $ ÷ Opp Count on both actual and target side)
  5. QLs vs. target (marketing-sourced qualified leads)
- No Marketing/Sales/Partner-sourced split, no Pipe Coverage, no Remaining-to-Target column in v1 — can be added later once actuals for those are confirmed available.

## Data sources
- **Actuals**: Synapse, via the existing territory-mapping join pattern (`gtm-context/gtm/context/tables/territory-mapping.md`):
  ```sql
  FROM [sfdc_trf].[opportunity_live] o
  LEFT JOIN [sharepoint].[Map_Booking_Team_Static_live] bts
      ON o.Bookings_Team_static__c = bts.Bookings_Team_Static
      AND bts.ActiveTeam = 'Active'
  ```
  - Bookings $ = sum `NACV__c` (primary booking metric per `tables/opportunity.md`) for won opps closed in the current quarter, grouped by `BTS_Geo`, `BTS_Region`.
  - Pipe Create $ = sum `Total_ARR__c` (primary pipeline metric) for opps created in the current quarter, grouped by `BTS_Geo`, `BTS_Region`.
  - Opp Count = count of opps created in the current quarter, same grouping.
  - QLs: marketing-qualified-lead actuals — table/column TBD at implementation time if not already in an existing pipeline query; if unavailable, drop this column for v1 rather than guess.
- **Targets**: `Target_Monthly.csv`, row-filtered by `Target_Type` (`Bookings`, `Pipeline`, `Opportunities`, `QLs`), joined on `Geo` + `GeoTerritory` ↔ `BTS_Geo` + `BTS_Region`. Current-quarter target = sum of the three `M2026MM` columns for the current fiscal quarter's calendar months (fiscal quarter = calendar quarter, confirmed by user — no FY offset).

## Output & rendering
- New pipeline step: `pipeline/territory_actuals.py`, invoked from `pipeline/weekly.py prep` alongside other data-refresh steps.
- Writes a JSON feed (e.g. `output/data/territory_heat_map.json`) with one row per `BTS_Geo`/`BTS_Region`, each metric as `{actual, target, pct}`.
- New collapsible Geo→Region table section added to `dashboard/index.html`, styled consistently with the existing dashboard (Fraunces/IBM Plex fonts, existing severity-tag conventions), applying the same three-color threshold rule client-side from `pct`.

## Out of scope
- Finest-grain `BTS_Territory` rows.
- Marketing/Sales/Partner pipe-create source split, Pipe Coverage, Remaining-to-Target columns.
- Any change to the pbix file itself.
- Slack/PDF delivery of this section (dashboard-only, per existing dashboard conventions).
