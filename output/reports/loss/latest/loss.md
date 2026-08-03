Subject: Loss-Risk — 3 in-quarter deals ($274,518) at risk of Closed Lost (Q3 FY26)

Hi team,

Open deals dated to close in Q3 FY26 where the evidence says we may lose the deal outright --
not slip to later, lose it. Total NACV at risk: **$274,518**. Data as of 2026-08-03
(reused from this run's earlier Synapse pull this session -- fresh, not cached).

Screened 158 open, in-quarter, >=1-reviewed-call candidates across AMS/EMEA/APAC/Public
Sector/Unassigned; 63 carried a triage hit (competitor mention, refusal phrase, or a populated
loss/technical-win-loss note). After reading the actual calls and notes against the loss-risk bar
(competitor **already selected/committed to**, or an **explicit refusal to buy** for any reason),
only 3 clear it -- the rest were live evaluations, POC progress, or deals we're winning (several
`technical_win_loss_comments` were positive proof points, not losses).

## AMS — 2 deals, $266,400

### 1. Suncor Energy — 006Po00000yhEUzIAM · $180,000 · 🔴 Strong
- **AE:** B Rooke · **Stage:** 5 - Negotiation / Business Procurement · 259d · Expansion · Tier 1 · Partner Sourced
- **Signal:** Competitor-commitment (Data Integrity vs. Monte Carlo): "Terry appreciated
  Trisanus's professionalism but highlighted that their offering lacked an integrated
  observability feature... The competitor, Monte Carlo, provided a consumption-based pricing
  model, which was more appealing for their budget constraints... Lauren Mulrooney added that
  Trisanus scored higher in vendor presentations, indicating strong performance despite the loss."
  — call on Mar 6, 2026 ([call](https://copilot.clari.com/call/5c417c8e-2f0c-4236-b068-50433be25f58)).
- **Why it's loss risk, not just slip or competitive:** The customer states the vendor selection
  is already decided against us ("despite the loss") for the Data Integrity/observability need --
  this is a completed competitor decision, not a mention or an evaluation still in play. The opp
  is still open at Negotiation stage with unrelated NeoLoad/DEX activity continuing on the account,
  so flagging the DI line specifically, not the whole relationship.
- **Calls:** Mar 6, 2026 ([call](https://copilot.clari.com/call/5c417c8e-2f0c-4236-b068-50433be25f58)) · Feb 26, 2026 ([call](https://copilot.clari.com/call/33e241be-68e1-4870-a6b3-84b52569fc03)) · Dec 9, 2025 ([call](https://copilot.clari.com/call/621a0646-b9f3-463d-95a4-04d4f96ec45f))

### 2. Original Composites Company — 006Po00001MKQ1BIAX · $86,400 · 🟡 Weak
- **AE:** R Richards · **Stage:** 3 - Executive Presentation · 37d · New Customer · Tier 3 · Sales Sourced
- **Signal:** Refusal-adjacent, logged by the rep: "This is a spin off. The customer wants to
  continue using the tooling they have." — `technical_win_loss_comments`, no date on the field.
- **Why it's loss risk, not just slip or competitive:** A rep-logged reason for not buying
  (staying on existing tooling as a spun-off entity) rather than a timing delay. Flagged as
  **Weak**: the note doesn't specify whether "the tooling they have" is a rival product or an
  inherited Tricentis license, and the active call thread (SAP/Qtest/Tosca pricing via SAP BOM,
  targeted for a July 31 close) looks like a live deal, not a dying one -- worth an AE check before
  treating as a firm loss.
- **Calls:** Jul 7, 2026 ([call](https://copilot.clari.com/call/f0de0cd6-ceb8-4ec6-b281-26e2b3a2cfe6))

_EMEA, APAC, and Public Sector: no in-quarter deals at loss risk._ Several EMEA/APAC deals carry
competitor mentions (TestComplete, Leapwork, Worksoft) but every one reads as an active,
still-winnable evaluation -- none crosses into a stated competitor commitment or refusal.

## Unassigned (unmapped territory) — 1 flagged, $8,118

### 1. Western Midstream Operating, LP — 006Po00000q1i2fIAA · $8,118 · 🔴 Strong
- **AE:** C Bowers · **Stage:** Stage 2 - In Discussion · New Customer (no active territory mapping)
- **Signal:** Explicit refusal, `loss_notes`: "Moving to a manuel [manual] approach new leadership
  and budget cuts cross all product portfolio." Confirmed on the call: "Manuel expressed his
  long-standing support for Tricentis products but transparently shared that the company is
  undergoing significant changes, leading to a high probability of not renewing the Qtest
  contract, which expires in August... a company-wide mandate to find cheaper alternatives for all
  applications... pushing them towards simpler solutions like SharePoint or spreadsheets." — call
  on May 19, 2026 ([call](https://copilot.clari.com/call/f0a2fce8-3903-4ba8-8648-1ff0568f23d5)).
- **Why it's loss risk, not just slip or competitive:** Customer-stated refusal to renew/buy, for a
  non-competitive reason (budget cuts, new leadership, moving to manual process) -- textbook bar-2
  loss risk, and the rep has already logged it in `loss_notes`.
- **Calls:** May 19, 2026 ([call](https://copilot.clari.com/call/f0a2fce8-3903-4ba8-8648-1ff0568f23d5))

