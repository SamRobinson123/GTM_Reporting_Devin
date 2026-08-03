---
name: gtm-competitive-risk-report
description: >-
  Generate a "competitive / build-vs-buy risk" report for the Tricentis GTM pipeline: find the
  OPEN opportunities closing this quarter whose call summaries show the customer leaning on a
  COMPETITOR (a rival testing tool like Selenium, Katalon, UFT/OpenText, Worksoft, Panaya,
  JMeter, BrowserStack, Leapwork…) OR planning to BUILD THEIR OWN testing in-house instead of
  buying, and write them per Geo to output/ as markdown. Use this whenever the user asks which
  deals are threatened by a competitor, who we're losing to / losing deals to, deals where the
  customer mentions a rival tool or an alternative vendor, "build vs buy", customers talking
  about doing testing in-house / with their own team / open-source / Selenium / Playwright /
  home-grown frameworks, competitive-threat or displacement risk, or "which deals might not
  close because of competition" — even if they don't say the word "report" or "competitor".
  This is the right tool anytime the ask is "which in-quarter deals are at risk from a rival
  tool or from the customer doing it themselves." (Distinct from gtm-slip-risk-report, which is
  about close-date slippage, and gtm-at-risk-report, which is generic keyword risk signals.)
---

# GTM competitive / build-vs-buy risk report

Tricentis sells testing **software**, so a deal dies two ways that show up on calls: the customer
picks a **rival tool**, or the customer decides to **build and maintain their own** testing
instead of buying. This skill surfaces the open, in-quarter deals where the calls show either
threat — per Geo, ranked by NACV, each flagged **(competitor: X)** and/or **(build-in-house)** —
as a short markdown read for sales leadership, saved to `output/`.

The value you add is **judgment on the call text**: a keyword can't tell "the customer prefers
Katalon because it's cheaper" (real threat) from "unlike Selenium, our Tosca…" (an AE pitch), or
from "we're replacing UFT with Tosca" (a *win*, we're the chosen tool). That reading — grounded in
who Tricentis competes with — is the whole point.

**Load the competitive reference first:** `gtm-context/gtm/context/reference/tricentis-competitive.md`.
It lists our products, the competitor landscape by segment, the build-vs-buy signals, and the
transcript-spelling gotchas (e.g. `Catalon`=Katalon, `Renorex`=Ranorex, `Trisentis`=us). Your
judgment should rest on it, not on guesswork about who competes with whom.

## Data this reads

`output/competitive_candidates.json`, from this skill's `select_competitive_candidates.py` — the
same two-pool call-context pull as the slip skill (see `tables/transcripts-lookup.md`), scoped to
**open opps closing in the CURRENT quarter with ≥1 reviewed call**, deduped to opp grain, sorted
by Geo then NACV desc (no cap). Each candidate carries:

| Field | Meaning |
|-------|---------|
| `opportunity_id` · `geo` · `nacv` | ID, Geo bucket, opp-grain USD NACV (safe to rank on) |
| `account_name` | **Real** SFDC account name |
| `account_executive` / `ae_email` | The employee working the deal |
| `stage` / `stage_age_days` · `deal_type` / `segment` / `source` · `close_date` / `created_date` | Enrichment |
| `competitors_named` | De-duped list of rival tools matched across all the deal's calls (triage) |
| `competitor_hits` | Sentences naming a rival — each `{call_time, competitors, snippet}` (**triage, not verdict**) |
| `diy_hits` | Sentences suggesting build-in-house — each `{call_time, snippet}` (**triage, not verdict**) |
| `calls` | **All** calls, **newest first** — each `{call_time, clari_url, summary}`; index 0 is most recent |

## Workflow

### 1. Authenticate (Synapse needs a live `az login`)

Check `az account show` (read-only). If `az` isn't on PATH, use
`"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd" account show`. Expected `user.name` =
`s.robinson@tricentis.com`. If it errors, **stop and ask the user** to type `! az login` and
re-invoke — never fabricate a token.

### 2. Build the candidate set (deterministic)

```
python .claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py
```

Targeted two-pool pull (~1–2 min; no notebook). Writes `output/competitive_candidates.json` and
prints the quarter, freshness, per-Geo counts, and how many candidates carry a competitor / DIY
hit. On pull failure it falls back to the cached JSON — say so in the report; never present cached
data as live.

### 3. Judge the threat — read the calls (the point of the skill)

Read `reference/tricentis-competitive.md`, then walk each Geo's candidates (largest NACV first).
Use `competitor_hits` / `diy_hits` to prioritize — read those calls in full first — but **confirm
against the actual call before flagging**; the triage over-fires. Classify each deal as
**competitor**, **build-in-house**, **both**, or **neither**, then list all that qualify (no cap).

Once a deal qualifies, pull its **[Competitor threat profiles](../../../gtm-context/gtm/context/reference/tricentis-competitive.md#competitor-threat-profiles--the-color-behind-each-name)**
entry (the reference's per-competitor section) to add color to the flag — *why* the customer would
pick that rival, the price signal, and our counter — so each write-up reads as judgment, not just a
tool name. Match the rival to the product it threatens (the profiles are organized by segment).

**A deal is a competitive/DIY risk only if ALL of these hold:**

1. **It's the CUSTOMER's stance, not the seller's.** "Unlike Selenium, Tosca is codeless" from an
   AE is a pitch. Flag only when the *buyer* is evaluating, preferring, already using a rival, or
   signalling they'll build their own. Look for who is talking.
2. **It's a RIVAL or a build-your-own intent — not us, and not an incumbent we're displacing.**
   Our own products (Tosca, qTest, NeoLoad, LiveCompare, Testim, SeaLights, Vera, Data Integrity)
   get named constantly — that's the deal, not a threat. And "we're **replacing** UFT/Worksoft
   with Tricentis" is a **win** (we beat the incumbent), not a risk — don't flag it.
   - **competitor** = the customer is weighing/preferring a *commercial or open-source rival* as an
     alternative to buying our tool (Katalon came in cheaper; procurement prefers Worksoft; they're
     trialing Leapwork; SAP's own Cloud ALM is "free").
   - **build-in-house** = the customer intends to *build and maintain their own* framework/harness
     or lean on their internal QE/SDET team instead of buying (they'll roll their own Playwright
     suite; "our platform team will handle it"; "why pay when Selenium is free"; stay manual).
   - Open-source names (Selenium/Playwright/Cypress/JMeter/k6) sit on both sides — decide by intent
     (evaluating it as a product = competitor; building/owning it themselves = build-in-house). A
     deal can be **both**; label what the calls actually say.
3. **The most recent call still supports it.** Read `calls[0]` first, then scan the rest so a
   **newer** call hasn't resolved it — e.g. a June call weighs Katalon but the August call says
   "they've standardized on us." If the newest call closes the threat out, don't flag it; if an
   older call raised it and nothing newer resolves it, it stands — cite the most recent call that
   carries the signal.

Quote or tightly paraphrase the exact customer line, name the rival (or the DIY plan), note the
`call_time`, and let the wording convey severity ("glanced at Katalon" is weak; "procurement
prefers Katalon at 30% less" is strong). Thin/ambiguous evidence → exclude rather than stretch.

### 4. Assemble the report → hand off to the combined HTML dashboard

Write the finished report as markdown (same template as before), then pass it to the dashboard
renderer alongside whatever slip-risk and loss-risk markdown is available this run:

    import sys; sys.path.insert(0, "pipeline")
    from render_dashboard import render_dashboard
    render_dashboard({"competitive": markdown_text, ...other reports if already assembled this run...})

This writes `output/reports/dashboard/competitive.html` (and re-writes `index.html` and any other
included pages). If slip-risk or loss-risk haven't been assembled yet this run, pass just
`{"competitive": markdown_text}` — call `render_dashboard` again later with the fuller set once
they are; it's safe to call multiple times, each call rewrites the pages it's given. There is no
PDF and no Slack delivery for this report.

**Design goal: a leader can triage it in 20 seconds and drill in only where they care.** The
dashboard renderer's overview page already gives the scan layer (a top-risk-deals ledger across
all three reports); this report's job is the detail layer — one rich card per deal. Order Geos
**AMS → EMEA → APAC → Public Sector**, then **Unassigned**; within a Geo, NACV desc. Number deals
**1..N** within each Geo, restarting at 1 per Geo (matches `gtm-loss-risk-report`).

Readability rules that make or break this report — **use the same card shape as
`gtm-loss-risk-report`** (Signal / Why it's a risk / Calls) so all three risk reports read
identically in the combined dashboard:

- **Card heading carries the opportunity_id** — `### N. <account_name> — <opportunity_id> ·
  $<nacv> · <severity emoji + word>` — this is what lets the dashboard cross-link the same deal
  across reports (e.g. a deal that's both competitive-risk and loss-risk). Never drop the OID.
- **Every deal gets a severity**, judged on the *customer's stance today* (not deal size):
  **🔴 Strong** = explicit preference or a loss · **🟠 Moderate** = active evaluation / bake-off ·
  **🟡 Weak** = merely mentioned, inferred, stale, or we're already ahead. Add a one-word
  parenthetical reason when Weak/Moderate (`(we lead)`, `(stale)`, `(inferred)`).
- **`- **Signal:**` line quotes 2-4 sentences of real surrounding context**, not a single clipped
  line — enough that a reader can judge the threat without opening Clari. Name the rival (or the
  DIY plan) inline, then cite the call date + link.
- **`- **Why it's competitive risk:**` line** carries the judgment: the threat + our counter,
  grounded in the reference's threat profiles, in 1-3 sentences. Add a second bullet
  (`**Watch:**` or `**Do:**`) only when there's a real caveat or action beyond the analysis.
- **`- **Calls:**` line lists every call**, newest first, as links — not just the flagging one —
  so a rep can see the deal's full call history at a glance; truncate long lists with `_(+N more)_`.
- **Trim the metadata** to one dotted line: `- **AE:** <name> · **Stage:** <stage> · <age>d ·
  <deal_type> · <tier> · <source>`.
- **Push methodology to a footer**, not the intro — the opening is 2–3 sentences (total, split,
  freshness) so it forwards clean.

Template:

```markdown
Subject: Competitive-Risk — <N> in-quarter deals ($<total, e.g. 1.0M>) leaning on a rival (<quarter>)

Hi team,

Open deals dated to close in <quarter> (<range>) where the calls show the customer weighing a
**competitor** or planning to **build in-house**. Total NACV exposed: **$<total>**
(<competitor-vs-build-in-house split>). Data as of <YYYY-MM-DD> (<freshly pulled | cached, ~Nh old>).

## AMS — <n> deals, $<geo NACV>

### 1. <account_name> — <opportunity_id> · $<nacv> · <severity emoji + word>
- **AE:** <account_executive> · **Stage:** <stage> · <stage_age_days>d · <deal_type> · <tier> · <source>
- **Signal:** <rival product gap | competitor selection | in-house comparison | ...> (<Rival> →
  **<our product at risk>**): "<2-4 sentences of real quoted/paraphrased context>" — call on
  <Mon DD, YYYY> ([call](<clari_url>)).
- **Why it's competitive risk:** <the threat + our counter, in 1-3 sentences, grounded in the
  threat profiles reference>.
- **Watch:** <caveat — staleness, inferred, single call>   _(omit if not needed)_
- **Calls:** <Mon DD, YYYY> ([call](url)) · <Mon DD, YYYY> ([call](url)) _(+N more)_

### 2. ...

## EMEA — ...

## APAC — none
_No in-quarter APAC deal carried a competitor or build-vs-buy signal._

## Public Sector — none
_<one line, or the deals if any>._

## Unassigned — none
_<one line; if any flagged, list them as cards>._

---

## Watch list — large deals we couldn't assess
Most-recent call has a blank summary → no governing evidence. Not counted above.

| Account | Geo | NACV | Latest call |
|---------|-----|-----:|-------------|
| <account> | <geo> | $<nacv> | <Mon DD, YYYY> (blank) |

---

_Method: <N_candidates> in-quarter open opps with a reviewed call → triage flagged <N_flagged> → <N_excluded>
excluded on reading the calls (mostly incumbent **displacements** — UFT→Tosca, LoadRunner→NeoLoad,
ALM→qTest — which are wins) → <N> confirmed._
```

Format NACV `$1,234,567` (headline may round to `$1.0M`), dates `Sep 18, 2026`. Empty Geo → one italic
line, not a blank section. Right-align the NACV columns (`-----:`).

### 5. Report back

Give the file path, the headline (`<N> deals, $<total> exposed`), a competitor-vs-build-in-house
split, per-Geo counts, data freshness, any empty Geo, and the watch-list count. It reads as a
forwardable email — the skill does not send mail.


## Notes & gotchas

- **Read the reference — it's the source of truth for who competes with what** and for the mangled
  transcript spellings. Don't infer the competitive landscape from memory.
- **Us ≠ a competitor; a displaced incumbent = a win.** The two most common false positives are
  flagging a deal because our own product is named, and flagging a deal where the customer is
  *switching to us* from UFT/Worksoft. Neither is a threat.
- **Seller pitches don't count.** Only the customer raising / preferring / already-using a rival, or
  signalling build-in-house, is a real risk.
- **Most-recent call governs**, same as the slip skill — a newer call may have closed the threat out.
- **Triage over-fires by design.** `competitor_hits`/`diy_hits` are a recall-first shortlist (open-
  source names, "Monte Carlo" the vendor vs the method, etc.). Confirm in the call before flagging.
- **NACV is opp-grain** (SKU-summed, deduped) — rank on `nacv` directly; never sum on the call frame.
- **Current quarter comes from `pipeline/config.py`.** Scope follows when the team rolls it forward.
- **Freshness honesty.** Always say whether data was freshly pulled or cached and how old.
```
