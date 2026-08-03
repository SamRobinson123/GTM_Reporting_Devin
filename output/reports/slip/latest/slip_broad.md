Subject: Slip-Risk (BROAD) — 19 in-quarter deals ($1,922,827) the calls say won't close this quarter (Q3 FY26)

Hi team,

Every open deal dated to close in Q3 FY26 (Jul 1 – Sep 30, 2026) whose calls say the customer will close later. Also includes strong implicit slips (next-FY budget, an unclearable gate) — each labeled below. No deal this run met the strict (explicit-customer-statement) bar, so this broad list is entirely `implicit` — see `slip_risk_report_strict_2026-08-03.md`.

Total NACV at risk of slipping out of the quarter: **$1,922,827**.

Data as of 2026-08-03 — freshly pulled this session: `python pipeline/weekly.py prep` ran the Synapse pull, and `select_slip_candidates.py` reused that same run's data (158 open in-quarter candidates with ≥1 reviewed call: 93 AMS, 17 EMEA, 5 APAC, 1 Public Sector, 42 Unassigned; 25 had a call timing hit, 21 had a notes timing hit).

## AMS — 13 deals, $1,292,801

### 1. Canadian Imperial Bank of Commerce — 006Po00000cNB1iIAG · $227,000 · dated to close Sep 30, 2026
- **AE:** T Durnford · **Stage:** 1 - Discovery · 489d · New Customer · Tier 1 · —
- **Call rationale:** _none_ — the deal's only reviewed call is from Apr 8, 2025, over a year stale, with no later-timeframe language ([call](https://copilot.clari.com/call/695a39c0-6bc4-46b6-9c47-56b3dca22ee6)).
- **Notes rationale:** "12.31.2026 TD - Slow moving opportunity. Working to replace Quality Centre with qTest." — **next_step**, Dec 31, 2026 (label date as entered).
- **Verdict (implicit) · from notes:** 489 days in Discovery stage, no `manager_notes` on file, `sa_next_steps` never updated past its placeholder — a Discovery-stage opp explicitly described by the AE as "slow moving" with no active plan to close in the next eight weeks.
- **Calls:** Apr 8, 2025 ([call](https://copilot.clari.com/call/695a39c0-6bc4-46b6-9c47-56b3dca22ee6))

### 2. Ecolab Inc. — 006Po000011Hwg1IAC · $183,495 · dated to close Sep 18, 2026
- **AE:** T Ameri · **Stage:** 4 - Technical Evaluation · 115d · Expansion · Tier 2
- **Call rationale:** _none_ — most recent call (Jan 16, 2026) covers S/4 strategic planning and Live Compare positioning, no close-timing discussion ([call](https://copilot.clari.com/call/6e021d6c-9659-4a6a-94ac-f918cb54da32)).
- **Notes rationale:** "qTest slipping to Q4 due to ALM renewal" — **manager_notes**, Jul 8, 2026.
- **Verdict (implicit) · from notes:** an internal manager note names Q4 (next quarter) as the qTest component's expected timing, tied to an ALM renewal dependency; the newer Jul 31 `next_step` (Tricentis-vs-UiPath deck, scheduling a review) doesn't retract this and is about a separate expansion thread.
- **Calls:** Jan 16, 2026 ([call](https://copilot.clari.com/call/6e021d6c-9659-4a6a-94ac-f918cb54da32)) · Jan 15, 2026 ([call](https://copilot.clari.com/call/8d5ceba9-c5bc-4e31-ac8c-7cf88be51515))

### 3. Schlumberger Technology Corporation — 006Po00001D9NAHIA3 · $198,400 · dated to close Sep 25, 2026
- **AE:** M Priddy · **Stage:** 4 - Technical Evaluation · 80d
- **Call rationale:** Most recent call (Jul 6, 2026) is about Qtest usage and an SLB-acquisition-driven renewal-strategy discussion, not this deal's close timing ([call](https://copilot.clari.com/call/5238d81e-951b-4bb5-8750-69697e41f018)).
- **Notes rationale:** "Waiting to hear back from SLB on Security Audit/Review before we can proceed forward. This step is hold up POC." — **next_step**, Jul 24, 2026. "Data Architecture diagram being sent to them. Once in hands and ok'd, POC can begin" — **manager_notes**, Jul 28, 2026.
- **Verdict (implicit) · from notes:** the POC hasn't started — it's gated behind a security audit/review and an architecture diagram sign-off — with only about two months left in the quarter and no confirmed POC start date.
- **Calls:** Jul 6, 2026 ([call](https://copilot.clari.com/call/5238d81e-951b-4bb5-8750-69697e41f018)) · Jun 25, 2026 ([call](https://copilot.clari.com/call/80a1f28d-c17b-4c10-92b7-d1e5eec9b7fe)) · Jun 18, 2026 ([call](https://copilot.clari.com/call/765701a7-c724-4eff-9004-f9c39e820752))

### 4. BMO Bank of Montreal — 006Po00001FIVFVIA5 · $182,500 · dated to close Sep 30, 2026
- **AE:** T Durnford · **Stage:** 4 - Technical Evaluation · 95d · Expansion · Tier 1
- **Call rationale:** The Jul 31, 2026 call covers a C-Lights POC blocker (can't connect test runs to the dashboard) that has "persisted for weeks, pushing the POC completion date from the end of the current week to mid-September, and potentially impacting the FY27 budget allocation" ([call](https://copilot.clari.com/call/731e5831-0467-4968-85b9-d1fbdc48eba3)).
- **Notes rationale:** "POC in process" — **next_step**, Jul 29, 2026. _(no note explicitly names a later fiscal year, but none override the call's FY27-budget-risk framing.)_
- **Verdict (implicit) · from calls:** POC completion has already slipped once (this week → mid-Sept), leaving only ~2 weeks post-POC for negotiation and signature before Sep 30, with the call itself flagging FY27-budget risk if that timeline slips again.
- **Calls:** Jul 31, 2026 ([call](https://copilot.clari.com/call/731e5831-0467-4968-85b9-d1fbdc48eba3)) · Jul 22, 2026 ([call](https://copilot.clari.com/call/498bd5d8-3a91-43cb-994a-868d3b9edfa0)) · Jul 14, 2026 ([call](https://copilot.clari.com/call/611d208c-fdb8-4533-848d-bb393aefa310))

### 5. Diamondback Energy, Inc. — 006Po000014vSsoIAE · $152,000 · dated to close Sep 21, 2026
- **AE:** J Scheidemantel · **Stage:** 4 - Technical Evaluation · 116d · New Customer · Tier 2
- **Call rationale:** _none_ — most recent call (May 7, 2026) covers SAP/Live Compare security and support details, no close-timing discussion ([call](https://copilot.clari.com/call/d45a148f-8ef4-4873-b3e8-e788bcc24ff0)).
- **Notes rationale:** "POC delayed. Infrastructure team behind on VM build. Was initially slated to start 7/20." — **manager_notes**, Jul 28, 2026. "Infra team at DBack currently working to stand up a server for the POC." — **sa_next_steps**, Jul 28, 2026.
- **Verdict (implicit) · from notes:** the POC hasn't even started as of Jul 28 (already a week past its planned start), and negotiation ("Nash to push POC execution and begin contract negotiations") hasn't begun — implausible to run POC + negotiate + sign by Sep 21.
- **Calls:** May 7, 2026 ([call](https://copilot.clari.com/call/d45a148f-8ef4-4873-b3e8-e788bcc24ff0)) · Apr 23, 2026 ([call](https://copilot.clari.com/call/23e1f5d6-4f7a-4885-8be2-a1c05614c257)) · Mar 31, 2026 ([call](https://copilot.clari.com/call/83d2abf3-aed8-48bf-a936-e611ba18837a))

### 6. Bridgebio — 006Po00000idDfBIAU · $78,946 · dated to close Sep 11, 2026
- **AE:** G Campbell · **Stage:** 5 - Negotiation / Business Procurement · 46d · New Customer · Tier 3
- **Call rationale:** Most recent call (Mar 4, 2026) covers pilot/pricing-through-SAP planning; no close-date discussion ([call](https://copilot.clari.com/call/0a028029-267d-4c24-b9df-445417bd5eee)).
- **Notes rationale:** "order now on hold - per Ezra EB ... concerned on sap legal as tricentis msa agreed to 4x lol and sap only goes to 1x ACV" — **manager_notes**, Jun 22, 2026 (unresolved MSA/legal mismatch). "Tri internal security team working on audit results remediation. Regroup end of July" — **sa_next_steps**, Jul 14, 2026. "our response to audit will be sent by Monday the 3rd" — **next_step**, Jul 29, 2026.
- **Verdict (implicit) · from notes:** the order was placed on hold in June over an unresolved MSA/legal pricing mismatch, and a security-audit remediation is still open as of Jul 29 with no confirmed resolution date.
- **Calls:** Mar 4, 2026 ([call](https://copilot.clari.com/call/0a028029-267d-4c24-b9df-445417bd5eee)) · Sep 11, 2025 ([call](https://copilot.clari.com/call/9b3e5265-0471-4b53-b80f-01611ba507c5)) · Sep 5, 2025 ([call](https://copilot.clari.com/call/ccce09ab-dfee-4bf8-9e26-507acb247bd6))

### 7. The Boeing Company (Advisory Services) — 006Po00001EE5s7IAD · $73,500 · dated to close Aug 7, 2026
- **AE:** M Beauvais · **Stage:** 5 - Negotiation / Business Procurement · 107d · Professional Services · Tier 1
- **Call rationale:** _none_ — the Jul 15, 2026 call covers service-offering structure and architecture/security follow-ups, not close timing ([call](https://copilot.clari.com/call/2b14a60b-c1c5-491d-b34b-10ec21e44e87)).
- **Notes rationale:** "(Advisory Services) No Technical next steps. Mark spoke with Joe, this is coming in next quarter." — **sa_next_steps**, Jun 30, 2026.
- **Verdict (implicit) · from notes:** the SA's most recent note directly states this services line is expected next quarter, not Q3; the Jul 22 `manager_notes` ("funding approved going through procurement") shows movement but doesn't retract the next-quarter framing, and this deal is explicitly coupled to (follows) the separate SAP software deal.
- **Calls:** Jul 15, 2026 ([call](https://copilot.clari.com/call/2b14a60b-c1c5-491d-b34b-10ec21e44e87))

### 8. Zscaler, Inc. — 006Po00001JAtJ7IAL · $66,800 · dated to close Sep 18, 2026
- **AE:** G Campbell · **Stage:** 3 - Executive Presentation · 45d · Upsell · Tier 2
- **Call rationale:** _none_ — most recent call (Jun 18, 2026) covers AI credit estimation and technical Q&A, no close-timing discussion ([call](https://copilot.clari.com/call/15551653-c258-46fc-bb22-048705174d22)).
- **Notes rationale:** "reconnect in mid-august - new fiscal for zscaler" — **next_step**, Jul 29, 2026. "waiting on budget" — **manager_notes**, Jun 24, 2026 and Jul 10, 2026.
- **Verdict (implicit) · from notes:** the deal is explicitly gated on Zscaler's new fiscal-year budget cycle, with the AE's own plan being to "reconnect" only in mid-August, leaving little runway before the Sep 18 close date to actually negotiate and sign.
- **Calls:** Jun 18, 2026 ([call](https://copilot.clari.com/call/15551653-c258-46fc-bb22-048705174d22)) · May 26, 2026 (x2, [call](https://copilot.clari.com/call/1b514fea-59a4-4c45-ad34-dbad3c9249a1), [call](https://copilot.clari.com/call/8cd3e4ab-a31b-42e9-b781-e29e8ace65e5))

### 9. Mutual of Omaha Insurance Company — 006Po00000y8Fq3IAE · $50,400 · dated to close Sep 25, 2026
- **AE:** J Tobin · **Stage:** 3 - Executive Presentation · 152d · Expansion · Tier 2
- **Call rationale:** The Jun 4, 2026 call frames the whole engagement as "a year-long proof of value/concept using three Tosca licenses to assess demand" before a broader purchase decision ([call](https://copilot.clari.com/call/0bd17780-997d-4a3f-a19e-fca13deee62b)).
- **Notes rationale:** "Still working to get discussion w/ Scott Hoppe." — **next_step**, Jul 27, 2026. "New team with a reorg. Need to VC value of lost revenue." — **manager_notes**, Jul 20, 2026.
- **Verdict (implicit) · from calls:** the customer's own program is structured as a year-long PoV that only started around June 2026 — a full purchase decision inside this quarter is structurally implausible, and a recent reorg has added friction on top.
- **Calls:** Jun 4, 2026 ([call](https://copilot.clari.com/call/0bd17780-997d-4a3f-a19e-fca13deee62b)) · May 21, 2026 ([call](https://copilot.clari.com/call/25cca13d-c215-489c-8033-45a363fde0fb)) · Mar 20, 2026 ([call](https://copilot.clari.com/call/9cc26442-e0c0-4e70-98f9-a2c408d6ddee))

### 10. Standard Process Inc. — 006Po00000mg6DSIAY · $39,960 · dated to close Sep 9, 2026
- **AE:** W Lewis · **Stage:** 4 - Technical Evaluation · 208d · New Customer · Tier 3
- **Call rationale:** _none_ — most recent call (Mar 11, 2026) is a Tosca onboarding/training session, no close-timing discussion ([call](https://copilot.clari.com/call/b3ef80f5-c159-47f1-9220-273e6b7aed3b)).
- **Notes rationale:** "Website Delay pushed out of Q1" — **next_steps_log**, Apr 1 and Apr 8, 2026. "project delay has delayed tool selection" — **next_steps_log**, Apr 21, Apr 28, and May 4, 2026. "Nothing new waiting on feedback from website rebuild" — **manager_notes**, Jul 8, 2026 (repeated Jul 21, 2026: "Ditto").
- **Verdict (implicit) · from notes:** tool selection itself has been blocked since Q1 by an unrelated website-rebuild project, and as of the most recent manager update (Jul 21) nothing has changed — the blocking dependency is still open with a month left in the quarter.
- **Calls:** Mar 11, 2026 ([call](https://copilot.clari.com/call/b3ef80f5-c159-47f1-9220-273e6b7aed3b)) · Feb 27, 2026 ([call](https://copilot.clari.com/call/b680fea5-070a-4268-bdff-48d0e0a77a27)) · Jan 23, 2026 ([call](https://copilot.clari.com/call/1e8dd7f4-026a-426d-b14c-aaa3d5f60eb5))

### 11. Columbia Sportswear Company (ECT expansion) — 006Po00000zGt73IAC · $39,800 · dated to close Sep 11, 2026
- **AE:** S Dimitrov · **Stage:** 3 - Executive Presentation · 230d · Upsell · Tier 2
- **Call rationale:** _none_ — most recent call (Feb 11, 2026) is a general account/strategy update (new CTO, Shopify migration), unrelated to this deal's timing ([call](https://copilot.clari.com/call/b477f2dd-daf8-497a-ab6a-e22a9e876265)).
- **Notes rationale:** "Customer pushed to 'late spring' due to reorg." — **next_steps_log**, Feb 17, Feb 26, and Apr 7, 2026. "no urgency- want to see if Testim is needed" — **manager_notes**, Apr 2, 2026. "Need SAP alignment and qualification." — **sa_next_steps**, Jul 13, 2026.
- **Verdict (implicit) · from notes:** a reorg pushed this deal past its original "late spring" target and, as of the July SA note, it's still only at the qualification/alignment stage — no active plan exists to reach a signature by Sep 11.
- **Calls:** Feb 11, 2026 ([call](https://copilot.clari.com/call/b477f2dd-daf8-497a-ab6a-e22a9e876265)) · Jan 14, 2026 ([call](https://copilot.clari.com/call/0cc85ce8-3f85-4710-972e-13de412e004e)) · Dec 4, 2025 ([call](https://copilot.clari.com/call/0047c909-dbc2-43f8-95ff-70b94820a506))

### 12. Signet — 006Po00001EDnIYIA1 · $0 (Professional Services, NeoLoad install) · dated to close Sep 16, 2026
- **AE:** R Richards · **Stage:** 4 - Technical Evaluation · 104d
- **Call rationale:** _none_ — most recent call (Apr 6, 2026) is a licensing/installation planning call, no timing statement ([call](https://copilot.clari.com/call/a3b07f53-470f-4192-9123-37b56c5918d1)).
- **Notes rationale:** "Confirming new approver this week, or deal will push to 2027." — **next_steps_log**, Jun 15, 2026. "Sandeep out of office, sent message to VP to see when execution will take place." — **next_step**, Jul 29, 2026. "Met with new VP has they will be needing in. Possible July deal." — **manager_notes**, Jul 8, 2026.
- **Verdict (implicit) · from notes:** June's conditional slip-to-2027 warning hasn't been resolved — the approver question is still open as of the Jul 29 note (VP unreachable), so the approval gate that triggered the June warning remains unconfirmed with the quarter almost over.
- **Calls:** Apr 6, 2026 ([call](https://copilot.clari.com/call/a3b07f53-470f-4192-9123-37b56c5918d1)) · Mar 6, 2026 ([call](https://copilot.clari.com/call/c1025db6-53f4-43a3-b3d4-7ab0b12c7339)) · Mar 4, 2026 ([call](https://copilot.clari.com/call/c8ba2334-17fd-4d19-957c-ac210cb26535))

### 13. Toronto Transit Commission — 006Po00000oZoDGIA0 · $0 (NeoLoad add-on) · dated to close Sep 30, 2026
- **AE:** M Farrelly · **Stage:** 5 - Negotiation / Business Procurement · 276d
- **Call rationale:** _none_ — the only reviewed call (May 5, 2026) is a NeoLoad Web licensing/config walkthrough, no close-timing statement ([call](https://copilot.clari.com/call/9534261a-21c5-4849-9833-b7613d5a7023)).
- **Notes rationale:** "RISK - paper process undetermined" — **next_step**, Jul 21, 2026. "Deloitte committing to Feb deal as they are running the overall test and test automation transformation." — **manager_notes** (undated in log, most recent entry on file).
- **Verdict (implicit) · from notes:** the AE's own note flags the paper/procurement process as undetermined risk, and the manager's read ties this deal's real commitment to Deloitte's broader transformation program landing in February — outside this quarter.
- **Calls:** May 5, 2026 ([call](https://copilot.clari.com/call/9534261a-21c5-4849-9833-b7613d5a7023))

## EMEA — 4 deals, $270,772

### 1. DWS Beteiligungs GmbH — 006Po00001El5rhIAB · $123,940 · dated to close Sep 25, 2026
- **AE:** A Rahbar-Nia · **Stage:** 5 - Negotiation / Business Procurement · 39d · Expansion · Tier 1
- **Call rationale:** _none_ — the only reviewed call (Mar 31, 2026) is not close-timing related ([call](https://copilot.clari.com/call/76124d90-5dd6-4d64-aff2-5d402bca1a3b)).
- **Notes rationale:** "SAP demand valid but possibly duplicate, know about direct contract terms. likely not via SolEx" — **manager_notes**, Jul 3, 2026. `next_step` field is blank.
- **Verdict (implicit) · from notes:** the deal's own status note questions whether the SAP-sourced demand behind this opp is even a duplicate of another deal, and there's no `next_step` on file at all — no active path to a Sep 25 signature is documented.
- **Calls:** Mar 31, 2026 ([call](https://copilot.clari.com/call/76124d90-5dd6-4d64-aff2-5d402bca1a3b))

### 2. Hachette (UK) — 006Po000019l71xIAA · $82,208 · dated to close Aug 21, 2026
- **AE:** J Mclatchie · **Stage:** 5 - Negotiation / Business Procurement · 37d · Upsell · Tier 1
- **Call rationale:** The Jun 3, 2026 call discusses the POC/commercial path and a shorter-than-expected completion, without objection ([call](https://copilot.clari.com/call/3a3be311-30c0-4141-806f-47947c04c0e9)).
- **Notes rationale:** "10/7 Tricentis push back on demo - why are we doing this? 17/7 WIPRO meeting up with business user blocker and champion to understand deeper concerns 20/7 WIPRO Tricentis sync" — **next_step** and **next_steps_log**, Jul 14, 2026 (most recent entry). "CTO told the IAE that he thinks June is possible - worst case July" — **manager_notes** (undated, references June/July as still-future, so predates the July entries above).
- **Verdict (implicit) · from notes:** the manager's own "worst case July" target has already passed, and the most recent (Jul 14) update shows an active business-user blocker pushing back on the demo itself ("why are we doing this?") — the opposite of momentum toward an Aug 21 close.
- **Calls:** Jun 3, 2026 ([call](https://copilot.clari.com/call/3a3be311-30c0-4141-806f-47947c04c0e9)) · May 5, 2026 ([call](https://copilot.clari.com/call/de1e60fa-b66d-4adc-9488-2916f386551c)) · Apr 16, 2026 ([call](https://copilot.clari.com/call/937dfe11-24ae-41e9-82c2-422e58ad70fe))

### 3. University of Wolverhampton — 006Po00000vUxeXIAS · $32,312 · dated to close Sep 29, 2026
- **AE:** J Farmer · **Stage:** 2 - Qualification Status · 255d · New Customer · Tier 3
- **Call rationale:** The May 14, 2026 call describes the plan as a demo for a new team member "followed by a two-week trial," i.e., evaluation hadn't started yet as of mid-May ([call](https://copilot.clari.com/call/1f9379fb-9a9a-40e0-8bc2-a6631ee9539c)).
- **Notes rationale:** "Leadership meeting postponed" — **next_step** and **next_steps_log**, Jul 28, 2026 (most recent entry).
- **Verdict (implicit) · from notes:** as of the most recent update the decision-making leadership meeting was postponed with no new date, while the deal is still only at Qualification stage and the trial referenced in May may not even be complete — implausible to reach signature by Sep 29.
- **Calls:** May 14, 2026 ([call](https://copilot.clari.com/call/1f9379fb-9a9a-40e0-8bc2-a6631ee9539c)) · Jan 26, 2026 ([call](https://copilot.clari.com/call/4a579ecd-b0fd-4b91-bcd1-1ed71493e6b9)) · Nov 18, 2025 ([call](https://copilot.clari.com/call/99ae6ada-e40e-41ab-b628-e19dcdd447b6))

### 4. Orbit Group Ltd — 006Po00001IXh05IAD · $32,312 · dated to close Sep 30, 2026
- **AE:** J Farmer · **Stage:** 5 - Negotiation / Business Procurement · 39d · New Customer · Tier 3
- **Call rationale:** The Jul 9, 2026 call notes budget approval is "targeted for July 17th" but "uncertain, and depends on internal discussions... potentially linked to a wider Microsoft upgrade program" ([call](https://copilot.clari.com/call/7c635f20-fe63-475c-a95e-4296a1dce028)).
- **Notes rationale:** "AE to get budget confirmation from EB on 17th" — **sa_next_steps**, Jul 9, 2026. No later note confirms the outcome of that Jul 17 checkpoint.
- **Verdict (implicit) · from notes:** budget approval is explicitly uncertain and possibly tied to a separate, larger Microsoft upgrade program rather than a standalone decision — and there's no record the Jul 17 budget checkpoint was actually resolved.
- **Calls:** Jul 9, 2026 ([call](https://copilot.clari.com/call/7c635f20-fe63-475c-a95e-4296a1dce028)) · Jun 23, 2026 (x2, [call](https://copilot.clari.com/call/afb4230d-577f-4995-8385-50c630623ce3), [call](https://copilot.clari.com/call/eaffdb5a-fe60-4a07-afc2-e16185bc5f81))

## APAC — 1 deal, $123,265

### 1. ASB Auckland Savings Bank (ASB) (NZ) — 006Po00001MHmRFIA1 · $123,265 · dated to close Aug 31, 2026
- **AE:** N Simitci · **Stage:** 1 - Discovery · 48d · Expansion · Tier 2
- **Call rationale:** The Jul 16, 2026 call is about DEX's 2027 end-of-support and a future migration to team/cloud agents — described as "a significant undertaking that requires careful planning and approval processes," with a roadmap requested for the next 1–2 years ([call](https://copilot.clari.com/call/17723d17-aa1e-4262-9b1f-6d139da870fc)).
- **Notes rationale:** _none_ — `next_step`, `sa_next_steps`, and `manager_notes` are all blank/placeholder.
- **Verdict (implicit) · from calls:** this is still a Discovery-stage deal (only 48 days old) whose most recent call is about a multi-year migration-planning conversation, not a near-term purchase decision — implausible to reach signature within six weeks of the Aug 31 close date, and no notes describe any active path to close.
- **Calls:** Jul 16, 2026 ([call](https://copilot.clari.com/call/17723d17-aa1e-4262-9b1f-6d139da870fc))

## Public Sector — 0 deals, $0
_No in-quarter deals flagged at this scrutiny level. CalOptima ($86,542) was reviewed — its most recent call and notes show an active POV with scheduled office hours and progressing well; no slip signal._

## Unassigned (unmapped territory) — 1 deal, $235,989

### 1. T-Mobile USA Inc. — 006Po00000kYPsjIAG · $235,989 · dated to close Sep 30, 2026
- **AE:** M Fullenwider · **Stage:** Stage 2 - In Discussion
- **Call rationale:** _none_ — most recent call (Jul 28, 2026) had no substantive summary captured in the pull.
- **Notes rationale:** "benefits analysis sent to TMO leadership, all projects on hold while we wait for their review - follow up this week with TMO leadership to align on next steps" — **next_step** and **next_steps_log**, Aug 3, 2026 (today's date, the most recent entry on file).
- **Verdict (implicit) · from notes:** as of today, all projects at the account — including this one — are explicitly on hold pending a leadership review with no confirmed resolution date, two months before the Sep 30 close date.
- **Calls:** Jul 28, 2026 ([call](https://copilot.clari.com/call/1693afb2-b826-407d-879c-28ff71f7c67e)) · Jun 23, 2026 ([call](https://copilot.clari.com/call/1858168c-a7f8-49b2-9e73-f749dd613efb)) · Jun 16, 2026 ([call](https://copilot.clari.com/call/5d05d431-4c04-40e9-abb6-9d9f00d1147b))

## Watch list — large in-quarter deals that could not be assessed
_None this run. Every candidate reviewed had enough call and/or note content to support a judgment call._

---
*Reviewed all 158 open in-quarter candidates (all with ≥1 reviewed call) across every Geo plus Unassigned; no top-N cap applied. 25 carried a call timing hit, 21 a notes timing hit, used as triage only — every flagged deal above was confirmed against the actual call/note text, and the largest 0-hit deals per Geo were also spot-checked for implicit gates (none warranted flagging beyond what's listed).*
