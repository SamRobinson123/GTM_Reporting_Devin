# GTM Loss-Risk Report + Combined HTML Dashboard — Design

## Context

Two GTM risk skills exist today: `gtm-slip-risk-report` (deals dated to close this quarter but
whose calls/notes say the customer will close *later*) and `gtm-competitive-risk-report` (deals
where the customer is leaning on a rival or build-in-house, regardless of outcome). Neither
answers a distinct, sharper question sales leadership cares about: **which of these deals are we
going to lose outright** — go Closed Lost — as opposed to slip to next quarter and still land?
A deal can be competitively threatened and still win; slip-risk and competitive-risk don't say
which. This design adds that missing judgment (`gtm-loss-risk-report`) and consolidates all three
reports into one browsable HTML dashboard, replacing the current per-report Markdown/PDF + Slack
delivery (dropped per explicit decision — see Non-goals).

Both existing skills also run near-identical SQL against the same two data pools (calls;
opportunity/notes). Building a third skill on a third copy of that SQL is the moment to stop
duplicating it — this design extracts one shared data-pull module first, then builds Loss-Risk and
the dashboard on top of it.

## Goals

- One shared candidate-data pull, used by all three skills — one DB round-trip, one snapshot.
- A new `gtm-loss-risk-report` skill: severity-tagged deals at risk of Closed Lost, from two
  signal families — **committed-to-a-competitor** (narrower than competitive-risk's "mentioned")
  and **explicit refusal to buy** (any stated reason) — plus two underused SFDC fields
  (`Loss_Notes__c`, `Technical_Win_Loss_Comments__c`).
- A generated static HTML dashboard (`output/reports/dashboard/`) with an overview page and one
  page per report (Slip, Loss, Competitive), cross-linked, no server required.

## Non-goals

- No more per-report Markdown/PDF generation or Slack DM delivery — dropped by explicit choice;
  the HTML dashboard is the only output going forward. `publish_report`'s PDF path becomes unused
  by the skills (left in place/importable, not deleted, since it's small and harmless — no reason
  to rip it out this round).
- No changes to slip-risk's or competitive-risk's *judgment* criteria — only where their input
  data comes from (shared pull) and how their output is rendered (HTML page instead of MD/PDF).
- No live/interactive dashboard (search, filter, sort in-browser) in this round — static, generated
  pages only. Could be a follow-up.

## 1. Shared data layer — `pipeline/gtm_shared_candidates.py`

One module, two responsibilities kept separate:

```
build_base_candidates() -> dict
    # Runs the two-pool pull (calls; opportunity_live + snapshot + sku_nacv_fact + territory +
    # ALL opp_notes fields, now including Loss_Notes__c and Technical_Win_Loss_Comments__c).
    # Scope: open opps closing in the CURRENT quarter with >=1 reviewed call (same scope all
    # three skills already use). Writes output/data/shared/gtm_candidates.json and returns it.
    # This is the ONLY function that touches Synapse/the serverless pool.

load_base_candidates() -> dict
    # Reads the cached shared JSON (for triage scripts that don't want to force a live pull
    # themselves — mirrors today's "falls back to cached JSON" behavior per skill).
```

`select_slip_candidates.py`, `select_competitive_candidates.py`, and the new
`select_loss_candidates.py` all become thin wrappers: call `build_base_candidates()` (with the
existing live-pull-with-cache-fallback behavior preserved, just centralized here instead of
duplicated three times), then compute their own triage fields on top (`slip_timing_hits` /
`notes_timing_hits`; `competitor_hits` / `diy_hits`; the new loss-risk hits below) and write their
own `output/data/<report>/*_candidates.json` as today. **No triage-field logic moves** — each
skill keeps owning its own regex/judgment aids; only the DB access consolidates.

Running the combined dashboard therefore triggers exactly one live pull (whichever of the three
scripts runs first populates the shared cache; the other two reuse it in the same run).

## 2. `gtm-loss-risk-report` skill

New skill directory `.claude/skills/gtm-loss-risk-report/` (SKILL.md + `scripts/select_loss_candidates.py`),
following the same shape as the other two.

**Scope:** same as slip/competitive — open opps closing this quarter with ≥1 reviewed call.

**Two signal families, both triaged in the script and judged (like every other skill here) by
reading the actual calls/notes, never flagged off a keyword alone:**

1. **Committed-to-a-competitor** — reuses competitive-risk's `competitor_hits`/`diy_hits` as an
   input, but the loss-risk bar is narrower: the customer has *decided on* or is *finalizing* a
   rival ("we've selected Katalon," "going with Worksoft," "lost the bake-off to UiPath"), not
   merely evaluating or mentioning one (that stays competitive-risk-only). A deal can appear in
   both reports with different framing — competitive-risk shows the mention, loss-risk shows only
   the subset where the mention has hardened into a decision.
2. **Explicit refusal to buy** — a new triage regex (`_REFUSAL` in the script, same pattern as
   slip's `_TIMING`) for phrases like "not moving forward," "project cancelled," "budget cut," "no
   longer a priority," "decided not to purchase," "going a different direction" — for *any* stated
   reason, not just competitive ones. Also surfaces `opp_notes.loss_notes` and
   `opp_notes.technical_win_loss_comments` (new fields, `Loss_Notes__c` / `Technical_Win_Loss_Comments__c`)
   whenever populated — these are reps' own pre-emptive loss reasoning, a strong signal when present
   on a still-open deal.

**Judged, severity-tagged like competitive-risk** (🔴 Strong / 🟠 Moderate / 🟡 Weak) — this report
answers "how convinced are we this deal dies," which is a severity question, not a confidence-tier
question like slip's strict/broad. One report, one file, ranked by severity then NACV.

**Explicitly excluded:** slip-only signals (customer says "later, not never") — that's slip-risk's
job. A deal that's merely delayed doesn't belong here even if it also appears in slip-risk.

## 3. HTML dashboard — `pipeline/render_dashboard.py`

Static multi-page site, generated after all three skills produce their markdown, no server needed
to view it:

```
output/reports/dashboard/
  index.html        # overview: headline numbers (deal counts + $ per report), links to each page
  slip.html
  loss.html
  competitive.html
```

- One shared stylesheet/nav partial so all four pages look like one product (nav bar: Overview |
  Slip | Loss | Competitive).
- Each report page renders that skill's already-assembled markdown into HTML (reuse the
  `markdown` library + tables/fenced_code extensions already used in `publish_report._md_to_pdf`,
  minus the PDF step — same conversion, HTML output instead of a browser-rendered PDF).
- **Cross-links:** if an opportunity_id appears in more than one report, each of its cards gets a
  small "also flagged in: Loss-Risk / Slip-Risk" link to the other page's anchor for that deal
  (anchors are `#<opportunity_id>`).
- `render_dashboard.py` takes the three finished markdown strings (or reads them from wherever the
  skills leave them in-memory/temp) and writes the four HTML files — it does not re-run any
  judgment, purely a rendering step.

## Files to change

- **New:** `pipeline/gtm_shared_candidates.py`, `pipeline/render_dashboard.py`,
  `.claude/skills/gtm-loss-risk-report/SKILL.md`,
  `.claude/skills/gtm-loss-risk-report/scripts/select_loss_candidates.py`.
- **Edit:** `select_slip_candidates.py`, `select_competitive_candidates.py` — replace their
  duplicated SQL/pull with a call to `build_base_candidates()`; keep their triage-field and
  candidate-shaping logic.
- **Edit:** both existing `SKILL.md` files — Step 4 changes from `publish_report(...)` to handing
  the assembled markdown to the dashboard renderer; the Slack "Step 5b" section is removed from
  both (per the decision to drop Slack delivery).
- **No change:** `pipeline/publish_report.py` stays as-is, unused by the skills going forward but
  left importable (small, harmless, not worth ripping out this round).

## Verification

1. `build_base_candidates()` run standalone → `output/data/shared/gtm_candidates.json` exists with
   calls + all `opp_notes` fields (including the two new loss fields) for every in-quarter open opp
   with ≥1 call.
2. Run all three `select_*_candidates.py` in sequence → only the first triggers a live pull (check
   for a "reused cached base" log line on the second/third); each still writes its own
   `output/data/<report>/*_candidates.json` with its own triage fields intact.
3. Judge loss-risk on the pulled data by hand for a few known accounts (e.g. Suncor, which lost a
   vendor selection to Monte Carlo per an earlier competitive-risk run) — confirm it surfaces as
   loss-risk, not just competitive-risk.
4. `render_dashboard.py` on sample markdown from all three reports → `dashboard/index.html` +
   3 pages open correctly in a browser, nav works, and a deal present in two reports cross-links
   between them.
5. Confirm neither `SKILL.md` references Slack or `publish_report` PDF generation anymore.
