Subject: Competitive Risk — 8 in-quarter deals ($1.0M) leaning on a rival or build-vs-buy (Q3 FY26)

Hi team,

Eight open Q3 deals (close Jul 1 – Sep 30, 2026) where the calls show the customer weighing a
**competitor** — **$1,003,252** NACV exposed, all competitor threats, **zero** build-in-house.
Ranked for triage below; full evidence in the cards. Data freshly pulled 2026-07-30.

| # | Account | Geo | NACV | Rival → our product at risk | Severity |
|---|---------|-----|-----:|------------------------------|----------|
| 1 | Home Depot | AMS | $455,500 | k6 → **NeoLoad** | 🟠 Moderate · *stale* |
| 2 | Suncor Energy | AMS | $180,000 | Monte Carlo → **Data Integrity** | 🔴 **Strong** |
| 3 | Cisco | AMS | $81,600 | UiPath → **Tosca** | 🟡 Weak · *we lead* |
| 4 | Costco | AMS | $69,600 | Worksoft / UFT → **Tosca** | 🟠 Moderate |
| 5 | Covista | AMS | $49,500 | UiPath → **Tosca** | 🟡 Weak · *we lead* |
| 6 | Xcel Energy | AMS | $10,800 | Xray → **qTest** | 🟡 Weak |
| 7 | DWS Beteiligungs | EMEA | $123,940 | TestComplete → **Tosca / TTA** | 🟡 Weak · *inferred* |
| 8 | Univ. of Wolverhampton | EMEA | $32,312 | Leapwork → **Tosca** | 🟠 Moderate |

_Severity = strength of the customer's stance today, not deal size. 🔴 explicit preference / loss ·
🟠 active evaluation · 🟡 mentioned or we're already ahead._

---

## AMS — 6 deals, $847,000

### 1. Home Depot Store Support · $455,500 · 🟠 Moderate
AMS · closes Sep 18, 2026 · Stage 4 · 103d · Expansion · Tier 1 · AE M Fullenwider
**Rival:** k6 → **NeoLoad**
> "…the challenges faced by developers due to missing features, leading to a potential shift towards
> alternative tools like **K6**." — [call · Dec 19, 2025](https://copilot.clari.com/call/7ab206a0-618a-4e30-a315-3845d608ae15)

- **Why it matters:** Churn on a NeoLoad expansion driven by a *feature gap* (debugging, multi-zone),
  not price — so it's a product fix, not a pitch. k6 is the fastest-rising perf rival; both NeoLoad and
  LoadRunner are ceding share to it.
- **Watch:** One call, ~7 months old — our largest single exposure rests on the thinnest, stalest
  evidence. Confirm with the account team before acting.

### 2. Suncor Energy · $180,000 · 🔴 Strong
AMS · closes Sep 28, 2026 · Stage 5 · 255d · Expansion · Tier 1 · AE B Rooke
**Rival:** Monte Carlo → **Data Integrity**
> "…our offering lacked an integrated observability feature and was not mature enough… the competitor,
> **Monte Carlo**, provided a consumption-based pricing model, which was more appealing." — [call · Mar 6, 2026](https://copilot.clari.com/call/5c417c8e-2f0c-4236-b068-50433be25f58)

- **Why it matters:** We **lost the selection** — the customer chose Monte Carlo on maturity + flexible
  pricing and named an observability gap we don't fill (we do data *testing*, they do *monitoring*).
- **Do:** Treat as damage-control / re-open, not a live cycle; don't fight monitoring head-on — win back
  on pipeline validation.

### 3. Cisco Systems · $81,600 · 🟡 Weak (we lead)
AMS · closes Sep 23, 2026 · Stage 3 · 232d · New Customer · Tier 1 · AE G Campbell
**Rival:** UiPath → **Tosca**
> "…the ongoing POC for **UiPath** Cloud and its comparison with Tricentis products… Tricentis scored
> higher in some areas." — [call · Jan 9, 2026](https://copilot.clari.com/call/c72a59fe-e036-4bed-98ba-f870e5a46966)

- **Why it matters:** UiPath is their in-house RPA and the pitch is "consolidate testing into what we
  already own" — but we scored higher in the bake-off, and newer calls (Mar–Jun) are qTest support, not
  a reopened contest. Counter with testing depth vs RPA.

### 4. Costco Wholesale · $69,600 · 🟠 Moderate
AMS · closes Sep 21, 2026 · Stage 1 · 288d · Expansion · Tier 1 · AE J Frankel
**Rival:** Worksoft / UFT → **Tosca**
> "…current use of Renorex and interest in evaluating Tosca, **Worksoft**, and **UFT** for test
> automation." — [call · Jan 6, 2026](https://copilot.clari.com/call/269ec3ca-2f0f-41d8-80f4-8a9724ca35b9)

- **Why it matters:** A live 3-way SAP-automation eval; Worksoft is the classic SI/procurement-pushed
  rival. Still in Discovery, so get ahead of the SI preference now with the unified-platform + Cloud ALM
  story.

### 5. Covista · $49,500 · 🟡 Weak (we lead)
AMS · closes Sep 30, 2026 · Stage 5 · 58d · New Customer · Tier 3 · AE B Ross
**Rival:** UiPath → **Tosca**
> "…need for competitive pricing to compare against **UiPath** and requested updated quotes with
> potential multi-year discounts." — [call · Apr 29, 2026](https://copilot.clari.com/call/102dd8f8-0787-42df-bec2-51c6ad5d4a80)

- **Why it matters:** Customer benchmarked Tosca vs UiPath and used it as a pricing lever, but by June
  moved to a Tosca pilot + MSA ([Jun 16](https://copilot.clari.com/call/80c24a0d-916c-4b81-bc84-a68f9f1fa782))
  — we're winning; the live risk is the **budget pause**, not UiPath. Hold on TCO, don't race to the bottom.

### 6. Xcel Energy · $10,800 · 🟡 Weak
AMS · closes Sep 25, 2026 · Stage 3 · 113d · Expansion · Tier 1 · AE B Ross
**Rival:** Xray → **qTest**
> "…raised questions about Qtest's value compared to **X-ray**, particularly in terms of reporting and
> test management." — [call · Mar 23, 2026](https://copilot.clari.com/call/ae47e35a-e1b9-4357-828c-60d1bb003ac2)

- **Why it matters:** Xray is the standard qTest objection (Jira-native, cheaper) and nothing newer
  resolves it — but small NACV and low urgency. Counter on enterprise governance / single source of truth.

## EMEA — 2 deals, $156,252

### 7. DWS Beteiligungs · $123,940 · 🟡 Weak (inferred)
EMEA · closes Sep 25, 2026 · Stage 5 · 35d · Expansion · Tier 1 · AE A Rahbar-Nia
**Rival:** TestComplete → **Tosca / TTA**
> "…retain a client (Fraport) by offering an integrated SAP test automation solution (TTA) instead of
> third-party alternatives like Sapphire or **TestComplete**." — [call · Mar 31, 2026](https://copilot.clari.com/call/76124d90-5dd6-4d64-aff2-5d402bca1a3b)

- **Why it matters:** The deal's own strategy frames the risk as the client choosing TestComplete/Sapphire
  over the SAP-integrated path. Keep them in the SAP ecosystem with TTA now.
- **Watch:** Single *internal* strategy call — the customer's preference is inferred, not quoted. Flagged
  because it's the largest EMEA deal and names real rivals in play.

### 8. University of Wolverhampton · $32,312 · 🟠 Moderate
EMEA · closes Sep 29, 2026 · Stage 2 · 251d · New Customer · Tier 3 · AE J Farmer
**Rival:** Leapwork → **Tosca**
> "…evaluating Tosca… drawing comparisons with a previous vendor, **Leapwork**… providing Leapwork
> documentation to Tosca." — [call · May 14, 2026](https://copilot.clari.com/call/1f9379fb-9a9a-40e0-8bc2-a6631ee9539c)

- **Why it matters:** Customer ran a deep Leapwork trial and wants us to match it — Leapwork wins
  non-technical testers on no-code ease. We already have the pricing edge; lean on scale + agentic AI.

## APAC — none
_No in-quarter APAC deal (6 candidates) carried a competitor or build-vs-buy signal._

## Public Sector — none
_The one candidate (CalOptima) names LoadRunner and Selenium — but as a NeoLoad displacement and an
integration target. Its real risk is a BAA/PHI security roadblock (a slip issue, not competitive)._

## Unassigned — none
_43 candidates; all hits resolved to incumbent displacement (we win), integration mentions, or
off-topic (e.g. Copilot for email summaries)._

---

## Watch list — large deals we couldn't assess
Most-recent call has a blank summary → no governing evidence. Not counted above.

| Account | Geo | NACV | Latest call |
|---------|-----|-----:|-------------|
| T-Mobile USA | Unassigned | $235,989 | Jul 28, 2026 (blank) |
| Optum | AMS | $182,500 | Jul 22, 2026 (blank) |
| BMO Bank of Montreal | AMS | $182,500 | Jul 22, 2026 (blank) |
| SC Johnson & Son | AMS | $103,741 | Jul 22, 2026 (blank) |

---

_Method: 161 in-quarter open opps with a reviewed call → triage flagged 45 for a competitor/DIY
keyword → 37 excluded on reading the calls (mostly deals where we're **displacing** an incumbent —
UFT→Tosca, LoadRunner→NeoLoad, ALM→qTest — which is a win, not a risk) → 8 confirmed._
