Subject: Loss-Risk — 2 in-quarter deals ($188,118) at risk of Closed Lost (Q3 FY26)

Hi team,

Open deals dated to close in Q3 FY26 (Jul 1 – Sep 30, 2026) where the evidence says we may lose
the deal outright — not slip to later, lose it. Total NACV at risk: **$188,118**. Data as of
Aug 2, 2026 (freshly pulled).

## AMS — 1 deal, $180,000

### 1. Suncor Energy — 006Po00000yhEUzIAM · $180,000 · 🔴 Strong
- **AE:** B Rooke · **Stage:** 5 - Negotiation / Business Procurement · 258d · Expansion · Tier 1 · Partner Sourced
- **Signal:** competitor-commitment: "Bradley Rooke sought feedback from Terry Lays regarding
  Trisanus's recent **loss** in a vendor selection process. Terry appreciated Trisanus's
  professionalism but highlighted that their offering lacked an integrated observability feature
  and was not mature enough for their current needs. **The competitor, Monte Carlo, provided a
  consumption-based pricing model, which was more appealing** for their budget constraints." —
  call on Mar 6, 2026 ([call](https://copilot.clari.com/call/5c417c8e-2f0c-4236-b068-50433be25f58)).
- **Why it's loss risk, not just competitive:** This isn't a mention or an evaluation in progress —
  the customer directly told us **we already lost** this vendor selection to Monte Carlo. The
  opportunity is still carried open at Stage 5 with a Sep 28 close, but the CRM record hasn't
  caught up to what the customer already said. No newer call exists to contradict this.
- **Calls:** [Mar 6](https://copilot.clari.com/call/5c417c8e-2f0c-4236-b068-50433be25f58) · [Feb 26](https://copilot.clari.com/call/33e241be-68e1-4870-a6b3-84b52569fc03) · [Dec 9](https://copilot.clari.com/call/621a0646-b9f3-463d-95a4-04d4f96ec45f)

## EMEA — none
_No EMEA deal at loss risk this quarter._

## APAC — none
_No APAC deal at loss risk this quarter._

## Public Sector — none
_No Public Sector deal at loss risk this quarter._

## Unassigned (unmapped territory) — 1 flagged, $8,118

### 1. Western Midstream Operating, LP, — 006Po00000q1i2fIAA · $8,118 · 🔴 Strong
- **AE:** C Bowers · **Stage:** Stage 2 - In Discussion · Unassigned territory (deal_type/segment/source not mapped)
- **Signal:** explicit refusal (loss/technical-win-loss note): "**Moving to a manuel approach new
  leadership and budget cuts cross all product portfolio**" — `loss_notes`, populated. Corroborated
  by the AE's own next-step: "customer confirmed churn on CSM meeting - Management is moving away
  from Tricentis as part of a broader cost‑reduction effort, prioritizing low‑cost internal tools
  now that major transformation work is complete," and by the call itself.
- **Why it's loss risk, not just slip:** Three independent sources agree — the rep-logged
  `loss_notes` field, the AE's next-step log, and the call summary — all describing a company-wide
  cost-cutting mandate to drop Tricentis for cheaper/manual alternatives. This is a stated refusal
  to renew/buy, not a timing delay.
- **Calls:** [May 19](https://copilot.clari.com/call/f0a2fce8-3903-4ba8-8648-1ff0568f23d5)

_Small NACV, but flagged per the skill's "no cap" rule — a real, well-corroborated loss signal
regardless of deal size._

---

_Method: 158 in-quarter open opps with a reviewed call → 43 carried a competitor mention (reused
from competitive-risk's triage), 1 an explicit refusal phrase, 1 a populated `loss_notes` field,
21 a populated `technical_win_loss_comments` field → read against the loss-risk bar (customer has
**decided on** a rival, or an explicit, customer-sourced refusal) → 2 confirmed._

**A note on the triage's real-world behavior, for transparency:** `technical_win_loss_populated`
fired on 21 deals, but reading the actual text, nearly all of it documents **positive** technical
validation reps logged while a deal is progressing well ("CIO sold on technology," "successfully
completed the POC," "no further open questions") — not loss reasoning. The field's real usage in
this org tracks win-criteria being met, not why a deal is dying. None of the 21 were flagged on
that signal alone; each was read individually and none crossed the bar. Of the 43 competitor
mentions, the overwhelming majority were us **displacing** an incumbent (LoadRunner→NeoLoad,
UFT/Katalon/ALM→Tosca/qTest) — a win, not a loss — or an active, undecided comparison (Cisco vs
UiPath, Costco's 3-way SAP-automation eval, Wolverhampton matching a Leapwork trial). Only Suncor
crossed into an explicit, stated loss.
