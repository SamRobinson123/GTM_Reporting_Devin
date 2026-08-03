---
name: gtm-loss-risk-report
description: >-
  Generate a "loss-risk" report for the Tricentis GTM pipeline: find OPEN opportunities closing
  this quarter that are at risk of going CLOSED LOST -- not just slipping to a later quarter, but
  dying outright -- because the customer has committed to a competitor or explicitly refused to
  buy for any reason. Use this whenever the user asks which deals we're going to lose, which deals
  are dying, "will we win this," deals with a stated refusal/cancellation/budget-cut, or "which
  deals are we about to lose to a competitor" -- even if they don't say "report" or "loss." This
  is distinct from gtm-slip-risk-report (deals merely delayed, not lost) and gtm-competitive-risk-report
  (any competitor mention, regardless of whether the deal is actually at risk of dying).
---

# GTM loss-risk report

A slipping deal still closes eventually. A losing deal never does. This skill finds the open,
in-quarter deals where the evidence says the customer will not buy from us at all -- either
because they've committed to a rival, or because they've stated a refusal for any other reason
(budget cut, project cancelled, no longer a priority). It is the narrowest and highest-stakes of
the three risk reports: a deal only belongs here when the evidence goes past "the customer
mentioned a competitor" or "this deal feels slow" into "we are going to lose this."

**Load the competitive reference first:** `gtm-context/gtm/context/reference/tricentis-competitive.md`
(same reference `gtm-competitive-risk-report` uses) -- it names our products, the competitor
landscape, and the transcript-spelling gotchas. Your judgment on the competitor signal should rest
on it, not on guesswork.

## Data this reads

`output/data/loss/loss_candidates.json`, from this skill's `select_loss_candidates.py` -- built on
the same shared candidate pull as the other two risk skills (`pipeline/gtm_shared_candidates.py`),
scoped to **open opps closing in the CURRENT quarter with >=1 reviewed call**, sorted by Geo then
NACV desc (no cap). Each candidate carries:

| Field | Meaning |
|-------|---------|
| `opportunity_id` · `geo` · `nacv` | ID, Geo bucket, opp-grain USD NACV (safe to rank on) |
| `account_name` · `account_executive` / `ae_email` | Real SFDC account name; the employee working the deal |
| `stage` / `stage_age_days` · `deal_type` / `segment` / `source` · `close_date` / `created_date` | Enrichment |
| `competitors_named` / `competitor_hits` / `diy_hits` | **Reused from competitive-risk's triage** -- rival/build-in-house mentions across all calls (triage, not verdict; a mere mention is NOT enough here -- see the judging bar below) |
| `refusal_hits` | Sentences/notes stating the customer will not buy, any reason -- each `{source: 'call'|'note', call_time or field, date?, snippet}` (**triage, not verdict**) |
| `loss_notes_populated` / `technical_win_loss_populated` | `true` when the rep has already logged something in SFDC's `Loss_Notes__c` or `Technical_Win_Loss_Comments__c` fields -- a strong signal even on a still-open deal; read the actual note text via `opp_notes.loss_notes` / `opp_notes.technical_win_loss_comments` |
| `opp_notes` | Full AE/SFDC note set (same shape as the other two skills), including `loss_notes` and `technical_win_loss_comments` |
| `calls` | All calls, newest first -- each `{call_time, clari_url, summary}` |

## Workflow

### 1. Authenticate (Synapse needs a live `az login`)

Check `az account show` (read-only). If it errors, **stop and ask the user** to type `! az login`
and re-invoke -- never fabricate a token. (If slip-risk or competitive-risk already ran this
session, the shared candidate pull may already be cached and fresh -- see step 2.)

### 2. Build the candidate set (deterministic)

```
python .claude/skills/gtm-loss-risk-report/scripts/select_loss_candidates.py
```

Reuses the shared candidate pull (`gtm_shared_candidates.get_base_candidates`) -- if slip-risk or
competitive-risk already pulled fresh data this run (within the last 30 minutes), this reuses it
without a second DB round-trip. Writes `output/data/loss/loss_candidates.json` and prints the
quarter, freshness, per-Geo counts, and how many candidates carry each triage hit. On pull failure
it falls back to the cached JSON -- say so in the report; never present cached data as live.

### 3. Judge the loss risk -- read the calls and notes (the point of the skill)

Walk each Geo's candidates (largest NACV first). Use `competitor_hits`, `refusal_hits`,
`loss_notes_populated`, and `technical_win_loss_populated` to prioritize, but **confirm against the
actual call or note before flagging** -- the triage over-fires, same as the other two skills.

**A deal only belongs in this report if the evidence crosses one of these two bars:**

1. **Committed-to-a-competitor** (narrower than competitive-risk's bar). Competitive-risk flags
   any customer mention, evaluation, or preference of a rival -- that includes deals we can still
   win. Loss-risk flags only the subset where the customer has **decided on, selected, or is
   finalizing** a rival: "we've selected Katalon," "going with Worksoft," "lost the bake-off to
   UiPath." A deal merely "evaluating" or "leaning toward" a rival stays competitive-risk-only --
   don't pull it into loss-risk on a soft mention.
2. **Explicit refusal to buy, for any stated reason** -- not just competitive. "Project was
   cancelled," "budget got cut," "decided not to move forward," "no longer a priority," "walking
   away." The reason doesn't have to be competitive; any customer-stated refusal counts.
   `loss_notes_populated` / `technical_win_loss_populated` are a strong version of this signal --
   a rep pre-logging loss reasoning on a still-open deal is rarely wrong.

**Two shared rules, same as the other risk skills:**
- **Customer's stance, not the seller's or an internal guess.** An AE saying "I'm worried we'll
  lose this" without a customer-sourced reason is `gtm-at-risk-report` territory (general risk),
  not loss-risk -- this report needs the customer's own words or a rep's *logged reason*
  (`loss_notes`/`technical_win_loss_comments`), not a hunch.
- **Most-recent evidence governs.** Read the newest call/note first; if a newer one walks back an
  older refusal or competitive-loss signal ("actually, we're back in the mix"), don't flag it.

**Severity-tag every flagged deal**, same style as competitive-risk:
- 🔴 **Strong** -- an explicit refusal, a stated competitor decision, or a populated
  `loss_notes`/`technical_win_loss_comments` field.
- 🟠 **Moderate** -- a strong implicit signal (e.g. the deal has gone quiet after a competitive
  loss elsewhere in the account, or a refusal-adjacent phrase without full confirmation).
- 🟡 **Weak** -- thin or ambiguous evidence that still clears the bar but isn't conclusive.
Quote or tightly paraphrase the exact line, name the field/date or call date, and let the wording
carry the severity.

### 4. Assemble the report → `output/reports/loss/latest/loss.md` (via the dashboard renderer, no PDF)

Order Geos **AMS → EMEA → APAC → Public Sector**, then **Unassigned**. Within a Geo, NACV desc,
severity as a visible tag per card. List every flagged deal (no cap). Template:

```markdown
Subject: Loss-Risk — <N> in-quarter deals ($<total NACV>) at risk of Closed Lost (<quarter>)

Hi team,

Open deals dated to close in <quarter> where the evidence says we may lose the deal outright --
not slip to later, lose it. Total NACV at risk: **$<total>**. Data as of <YYYY-MM-DD>
(<freshly pulled | cached, ~Nh old | reused from this run's earlier pull>).

## AMS — <n> deals, $<geo NACV>

### 1. <account_name> — <opportunity_id> · $<nacv> · <severity emoji + word>
- **AE:** <account_executive> · **Stage:** <stage> · <stage_age_days>d · <deal_type> · <segment> · <source>
- **Signal:** <competitor-commitment | explicit refusal | loss/technical-win-loss note>: "<quoted line>"
  — <call on Mon DD, YYYY ([call](url)) | field, Mon DD, YYYY>.
- **Why it's loss risk, not just slip or competitive:** <one line distinguishing this from a mere
  mention or a timing delay>
- **Calls:** <Mon DD> ([call](url)) · <Mon DD> ([call](url))

### 2. ...

## EMEA — ...

_APAC and Public Sector: no in-quarter deals at loss risk._

## Unassigned (unmapped territory) — <n> flagged
_Same test; opps with no active territory mapping. If none, one line._
```

Hand the assembled markdown to `pipeline/render_dashboard.py`:

```
import sys; sys.path.insert(0, "pipeline")
from render_dashboard import render_dashboard
render_dashboard({"loss": loss_markdown, ...other reports if already assembled this run...})
```

This writes `output/reports/dashboard/loss.html` (and re-writes `index.html` and any other included
pages). If slip-risk or competitive-risk haven't been assembled yet this run, pass just
`{"loss": loss_markdown}` -- call `render_dashboard` again later with the fuller set once they are;
it's safe to call multiple times, each call rewrites the pages it's given. There is no PDF and no
Slack delivery for this report.

### 5. Report back

Give the headline (`<N> deals, $<total> at risk of loss`), per-Geo counts, the
competitor-commitment vs. explicit-refusal split, data freshness, and any empty Geo.

## Notes & gotchas

- **This is narrower than competitive-risk on purpose.** Every loss-risk deal with a competitor
  signal could also appear in competitive-risk, but not every competitive-risk deal belongs here --
  most competitive mentions are deals we can still win. Don't flag on a soft mention.
- **This is not slip-risk.** A deal that will close *later* is slip-risk's job. A deal that will
  never close is this skill's job. A deal can appear in both reports only if there's evidence it
  will BOTH slip in timing on some parts AND is separately at risk of dying on others -- rare; when
  in doubt, put it in the report that matches the strongest evidence.
- **`loss_notes_populated`/`technical_win_loss_populated` are a strong, underused signal** -- reps
  sometimes log these fields before the opportunity is formally marked Closed Lost. Always read the
  actual text (`opp_notes.loss_notes`, `opp_notes.technical_win_loss_comments`), don't just report
  the boolean.
- **NACV is already opp-grain** -- rank on `nacv` directly.
- **Current quarter comes from `pipeline/config.py`.**
- **Freshness honesty** -- say whether data was freshly pulled, cached, or reused from an earlier
  pull this run (`meta['data']` will say which).
