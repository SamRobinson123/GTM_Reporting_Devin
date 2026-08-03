---
name: gtm-slip-risk-report
description: >-
  Generate "commit-integrity / slip-risk" reports for the Tricentis GTM pipeline: find EVERY
  OPEN opportunity whose CloseDate falls in the CURRENT fiscal quarter but whose call summaries
  show the customer won't close this quarter, and write them per Geo to output/ as markdown — at
  TWO scrutiny levels: a strict report (customer explicitly states a later close) and a broad
  report (also strong implicit slips like next-FY budget or an unclearable gate).
  Use this whenever the user asks which in-quarter deals are going to slip, push, or miss the
  quarter; which "commit"/forecast deals are really closing later; deals where the call says
  they'll close next quarter/next year despite an in-quarter close date; sandbagged or
  slipping-commit analysis; "what won't actually close this quarter"; forecast-vs-reality or
  commit-risk checks by geo/region — even if they don't say the word "report" or "slip". This
  is the right tool anytime the ask is "these deals are dated to close now but the calls say
  otherwise." (Distinct from gtm-at-risk-report, which flags keyword risk signals regardless
  of close timing; this skill is specifically about close-date slippage evidenced in calls.)
---

# GTM slip-risk (commit-integrity) report

A deal dated to close this quarter is a deal the forecast is counting on. But the call notes
often tell a different story: the customer says they're targeting next quarter, budget doesn't
free up until next fiscal year, the rollout is planned for Q1. Those deals inflate the current
quarter's commit and then slip. This skill surfaces them — **every open opportunity per Geo
whose CloseDate is in the current quarter but whose calls say the customer won't close until
later** — and writes **two** markdown reports for sales leadership, saved to `output/`:

- **Strict** (`slip_risk_report_strict_<date>.md`) — high scrutiny. Only deals where the customer
  *explicitly* states a later close. Few, high-confidence; safe to act on directly.
- **Broad** (`slip_risk_report_broad_<date>.md`) — looser guardrails. The strict deals **plus**
  strong *implicit* slips: next-fiscal-year budget, a gate that can't clear in the weeks left
  (pre-POC in a late stage, procurement/legal/security not started), or a stated later
  *implementation* that makes an in-quarter signature implausible. More deals, some softer.

Both list **all** flagged deals per Geo (no top-N cap), ranked by NACV. The value you add is
**judgment on the call text**: a keyword can't tell "we'll circle back next quarter" (real slip)
from "we closed the technical eval last quarter" (not a slip). The script hands you clean,
triaged candidates; you decide which slip, at which scrutiny level, and why.

## Data this reads

`output/slip_candidates.json`, produced by this skill's `select_slip_candidates.py`. It is the
two-pool call-context pull (see `gtm-context/gtm/context/tables/transcripts-lookup.md`),
already scoped to **open opps closing in the current quarter that have ≥1 reviewed call**,
de-duplicated to opp grain, sorted **by Geo then NACV descending**. **There is no per-Geo cap —
it emits every such opp** (the `meta` block reports `candidates_total`, `candidates_per_geo`,
`candidates_with_timing_hit`, and `candidates_with_notes_timing_hit`). Each candidate carries
everything the reports need:

| Field | Meaning |
|-------|---------|
| `opportunity_id` | SFDC 18-char opp ID |
| `geo` | AMS · EMEA · APAC · Public Sector (from `BTS_RegionFamily`) |
| `nacv` | Opp-grain NACV in USD (summed from SKU rows — **already deduped, safe to rank on**) |
| `account_name` | **Real** SFDC account name (not the anonymized transcript placeholder) |
| `account_executive` / `ae_email` | The employee working the deal |
| `stage` / `stage_age_days` | Current `StageName` and days in stage (latest snapshot) |
| `deal_type` / `segment` / `source` | Model vocabulary from `sku_nacv_fact` |
| `close_date` / `created_date` | Current expected close and pipeline entry |
| `slip_timing_hits` | **Triage aid** — sentences from any of the deal's calls that name a timeframe *past this quarter* (each `{call_time, snippet}`). A **non-empty** list flags a likely slip to read closely; an **empty** list means no explicit later-timeframe language anywhere. It is a shortlist, **not** the verdict — you still read and judge. |
| `opp_notes` | **AE / SFDC opportunity notes** for extra context — **all** of `{next_step, next_steps_history, next_steps_last_updated, sa_next_steps, manager_notes, ae_notes, competitive_environment_notes, description}` (each `null` when blank), plus **`next_steps_log`**: `next_steps_history` parsed into a **newest-first list of `{date, author, text}`** so you can cite the *most recent* timestamped note. Read **every** field, not just `next_step` — the slip signal often lives in `sa_next_steps` (POC/PoV timing), `manager_notes` (deal status), or an older `next_steps_log` entry. **Author = internal** (AE/SA/manager) — see the judging rules for how to weigh it vs a customer statement. |
| `notes_timing_hits` | **Triage aid** — later-than-quarter phrasing found across **all** the note fields (each `{field, date, snippet}`; `date` is the entry's own timestamp when known), the notes-side twin of `slip_timing_hits`. Same rule: a shortlist to read closely, **not** the verdict; use `date` (and `next_steps_last_updated`) so recency governs — a hit can be an *old* log line the deal has since moved past. |
| `calls` | **All** the deal's calls, **newest first** — each `{call_time, clari_url, summary}`. Index 0 is the most recent. |
| `most_recent_call_time` | Convenience copy of `calls[0].call_time` |

## Workflow

### 1. Authenticate (Synapse needs a live `az login`)

The pull reaches Synapse with `AzureCliCredential`, which reads whatever `az login` cached.
Check first (read-only, non-interactive):

```
az account show
```

`az` is often not on PATH on this machine even though it's installed — if "command not found",
use the full path: `"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd" account show`.
Success (expected `user.name` = `s.robinson@tricentis.com`) means you're authenticated. If it
errors ("Please run 'az login'"), **stop and ask the user** to type `! az login` in the prompt
(it's interactive — browser/device-code — and can't be driven from a tool call), then re-invoke.
Never fabricate a token or work around the login.

### 2. Build the candidate set (deterministic)

```
python .claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py
```

This runs the targeted two-pool pull (~1–2 min; no win-probability notebook — this report
doesn't use it) and writes `output/slip_candidates.json`. It prints the quarter, whether the
data was freshly pulled or cached, and the candidate count per Geo. **If the live pull fails**
(VPN down, driver error), it says so and falls back to the cached JSON — surface that plainly
in the report; never present cached data as live.

### 3. Judge which candidates slip — read the calls (the point of the skill)

You are producing **two** lists from the same candidate set — a **strict** one and a **broad**
one. Walk each Geo's candidates in the given order (largest NACV first) and classify every deal
as `strict` (goes in both reports), `broad-only` (goes in the broad report only), or `neither`.
**There is no top-N cap — evaluate them all** and list everything that qualifies.

**Triage to stay tractable across the full set.** The set can be a few hundred opps. Use
`slip_timing_hits` **and** `notes_timing_hits` to prioritize: deals with a non-empty list on
either side are the likely explicit slips — read those calls, and the `opp_notes`, in full first.
For deals with **both** lists empty, a quick scan of the most-recent call plus `opp_notes.next_step`
/ the top of `opp_notes.next_steps_history` is enough to confirm there's no later-timeframe
language (so they can't be `strict`); still give the larger ones a look for a `broad`-level
implicit gate. Never flag `strict` off a triage snippet alone — always confirm against the actual
call or note, because the snippet can be an old line or one about *implementation* timing rather
than the *purchase*.

**Read the `opp_notes` as a second evidence source — but weigh them right.** The AE notes often
state slip timing more plainly than any call summary, and can catch slips the calls miss (and
vice-versa). Three things govern how you use them:
- **Read ALL the note fields, not just `next_step`.** Scan `next_step`, the full **`next_steps_log`**
  (the parsed dated history), `sa_next_steps`, `manager_notes`, `ae_notes`, and
  `competitive_environment_notes`. The governing signal frequently sits in `sa_next_steps` (POC/PoV
  timing — "PoC timeline not confirmed yet") or `manager_notes` ("qTest slipping to Q4"), not in the
  one-line `next_step`.
- **Use the most recent timestamped note.** `next_steps_log` is newest-first with a `date` on every
  entry — cite the *latest* entry that carries the signal, and check `next_steps_last_updated` for the
  next-step's own date. If a slip line is from an **older** entry, say so and confirm nothing newer
  overrides it (recency governs, exactly as for calls): e.g. HTB's "push into Q2?" is a **Feb** log
  entry, while the **Jul 14** entry is "NDA signed, POC, plans to close in Q3" — so the Feb line is
  stale and the current read comes from the July entries.
- **Author is internal.** A note is the AE/SA/manager writing, so it is *their* read, not the
  customer's — the "customer's intent, not ours" rule applies with extra force. A note supports the
  **strict** bar only when it clearly **records the customer** stating a later close ("Surbjit
  confirmed they'll sign after their Feb fiscal-year start"). An AE's own plan ("Josh to follow up
  next quarter") or a musing ("do we need to push into Q2?") is `broad`/implicit at most.
When a note carries the signal, cite it like a call: quote the line and **name the field and the
entry's date** (e.g. *"…" — `sa_next_steps`, Jul 17, 2026* or *"…" — `next_steps_log` entry, Jun 24, 2026*).

**Two shared rules (apply to both bars):**
- **Customer's intent, not ours.** "We'll follow up next quarter" from the AE is a next-step, not
  a customer slip. Look for the *buyer's* stated timing.
- **Most-recent call governs.** Read `calls[0]` (newest) first, then scan the rest to be sure a
  **newer** call hasn't retracted the slip — e.g. an August call says "Q1 at the earliest" but
  the September call says "procurement is moving, we'll sign this month." If the newest call walks
  it back, the deal is **not** flagged, whatever older calls said. If an older call carries the
  signal and nothing newer contradicts it, that's still valid — but cite the most recent call
  that supports it.

**STRICT bar (`slip_risk_report_strict`) — explicit only.** Flag only when the customer
*explicitly* states, or unambiguously conveys, they will **not** close this quarter — ideally
naming a later timeframe ("targeting Q1", "after our fiscal year starts in Feb", "signing in 2027
or later"). General friction ("still evaluating", "waiting on legal") is **not** enough. When in
doubt, leave it out — this report must be trustworthy at a glance.

**BROAD bar (`slip_risk_report_broad`) — explicit + strong implicit.** Everything in strict,
**plus** deals where a specific, current condition makes an in-quarter close implausible even
without an explicit customer statement:
- next-fiscal-year / next-budget-cycle funding stated as the gating factor,
- a hard gate that realistically can't clear in the weeks left — POC/pilot **not yet started**
  while in a late stage, procurement/legal/security review **not yet begun**, architecture/cyber
  approval pending before work can even start,
- a stated **implementation/go-live** far enough out that an in-quarter *signature* is implausible.
Exclude generic churn/non-renewal risk and pure product complaints — those are `gtm-at-risk-report`
territory, not slippage. Broad is looser, **not** limitless: there must be a concrete, recent
reason in the calls, not just a slow-feeling deal.

For every flagged deal, **keep the call evidence and the notes evidence on separate lines** — a
**Call rationale** line and a **Notes rationale** line — so the reader can see exactly where the
slip signal is coming from; write "_none_" on whichever side has no slip signal. Then a **Verdict**
line labeled **explicit** or **implicit** (broad report) **and tagged with its source** — `from
calls`, `from notes`, or `from both` — so the origin of the slip logic is unambiguous. (This split
matters because the AE notes now catch slips the call summaries miss, and vice-versa — the reader
should know which.) Both sides carry more detail than a single clipped sentence:

- **Notes rationale — cite every note entry that supports the verdict, not just one.** When a
  single entry carries the signal, still give its full context: the field it came from
  (`next_step`, `sa_next_steps`, `manager_notes`, `ae_notes`, `competitive_environment_notes`, or a
  dated `next_steps_log` entry) **and its exact date**, formatted `"<quoted line>" — <field>,
  <Mon DD, YYYY>`. When **more than one** entry matters (e.g. an older log line plus the newer one
  that confirms or overrides it), list each on its own sub-line, oldest or newest first as the
  narrative needs, each still tagged with its own field + date — don't compress them into one
  merged sentence. This is what lets a reader trace the claim back to the exact record without
  opening the JSON.
- **Call rationale — quote enough of the call to carry its context, not one bare clipped line.**
  Give 1–3 sentences (tightly paraphrased or quoted) that include *who* said it and *what the
  surrounding discussion was*, not just the trigger phrase — e.g. not just "pushed to mid-2027" but
  "the AE and the customer's IT lead discussed the SAP program timeline, which was pushed to
  mid-2027 pending budget sign-off." Always give the call's date and its `clari_url` link inline.
  If **more than one call** corroborates the read (not just the single flagging call), give each
  its own dated, linked rationale line instead of pushing the rest into the bare "Calls:" trail —
  that trail is still included below for the calls that *don't* carry direct evidence, so a rep can
  still verify the full history.

### 4. Assemble BOTH reports → hand off to the combined HTML dashboard

Write each finished report as markdown (same template as before), then pass **both** strings to
the dashboard renderer alongside whatever competitive-risk and loss-risk markdown is available
this run:

    import sys; sys.path.insert(0, "pipeline")
    from render_dashboard import render_dashboard
    render_dashboard({"slip": broad_markdown, ...other reports if already assembled this run...})

This writes `output/reports/dashboard/slip.html` (and re-writes `index.html` and any other
included pages). If competitive-risk or loss-risk haven't been assembled yet this run, pass just
`{"slip": broad_markdown}` — call `render_dashboard` again later with the fuller set once they are;
it's safe to call multiple times, each call rewrites the pages it's given. There is no PDF and no
Slack delivery for this report.

Write **two** files with the same structure and the same date. Order Geos **AMS → EMEA → APAC →
Public Sector**, then an **Unassigned** section, then a **watch list** for un-assessable large
deals. Within a Geo keep NACV-descending order and **list every flagged deal** (no cap). Each
should read like something a person forwards with light edits.

```markdown
Subject: Slip-Risk (<STRICT | BROAD>) — <N> in-quarter deals ($<total NACV>) the calls say won't close this quarter (<quarter>)

Hi team,

Every open deal dated to close in <quarter> whose calls say the customer will close later.
<STRICT: high scrutiny — only deals where the customer explicitly stated a later close.>
<BROAD: also strong implicit slips (next-FY budget, an unclearable gate) — each labeled below.>
Total NACV at risk of slipping out of the quarter: **$<total>**.
Data as of <YYYY-MM-DD> (<freshly pulled | cached, ~Nh old>).

## AMS — <n> deals, $<geo NACV>

### 1. <account_name> — <opportunity_id> · $<nacv> · dated to close <Mon DD, YYYY>
- **AE:** <account_executive> · **Stage:** <stage> · <stage_age_days>d · <deal_type> · <segment> · <source>
- **Call rationale:** <1–3 sentences of context, who said it + what the discussion was, not just the
  trigger phrase> — call on <Mon DD, YYYY> ([call](<clari_url>)).
  _(if a second call corroborates, add another dated+linked line the same way; if none, write
  "_none_ — no later-timeframe language in any call (newest <Mon DD>)." )_
- **Notes rationale:** "<quoted line>" — **<field>**, <Mon DD, YYYY>.
  _(if a second note entry matters — an older line plus the newer one that confirms/overrides it —
  add it as its own tagged sub-line: "<quoted line>" — **<field>**, <Mon DD, YYYY>. If none, write
  "_none_ — no slip signal in any note field.")_
- **Verdict** <(explicit) or (implicit)> **· from <calls | notes | both>:** <the later timeframe / gate
  in one line, and why an in-quarter close is implausible; note any stale line the recency test overrides>
- **Calls:** <Mon DD> ([call](url)) · <Mon DD> ([call](url))  _(all calls, newest first, for verification —
  includes calls already cited above so the full history is still one place to check)_

### 2. ...

## EMEA — ...

_APAC and Public Sector: no in-quarter deals flagged at this scrutiny level._

## Unassigned (unmapped territory) — <n> flagged
_Same flag test; these opps have no active territory mapping so they don't roll into a Geo.
Apply the flag test and list any that slip, so large in-quarter deals aren't dropped just because
their team is unmapped. If none flag, state that in one line._

## Watch list — large in-quarter deals that could not be assessed
_Deals whose most-recent call has an empty/blank summary (no governing evidence), listed with
NACV + close date so a big deal is never silently dropped. Not counted in the totals above._
```

`slip_candidates.json` frequently carries a sizeable `Unassigned` bucket (opps whose booking
team has no active territory row). Don't ignore it — a $200k deal slipping is worth flagging
whether or not its team maps to a Geo. Scan it just like the four Geos.

Notes on the fields:
- **AE, call time, and Clari sub-links come straight from the JSON** — every call cited in a Call
  rationale line gets its own `clari_url` link inline; the "Calls" trail at the bottom still lists
  every call (newest first, linked) so a rep can check the ones that weren't quoted directly.
- **Every note citation names its field and its exact date** — never just "the notes say…". Pull
  the field name straight from `opp_notes` (`next_step`, `sa_next_steps`, `manager_notes`,
  `ae_notes`, `competitive_environment_notes`) or, for `next_steps_history`, the specific dated
  entry from `next_steps_log`. A reader should be able to find the exact line in SFDC from the
  citation alone.
- Format NACV as `$1,234,567`, dates as `Sep 18, 2026`.
- For a Geo with **no** flagged deals, write the single italic line instead of an empty section.
- The **broad** report contains every deal the **strict** report does (label those `explicit`),
  plus the `implicit` ones — so strict is always a subset of broad.

### 5. Report back

Give the user **both** file paths and a two-line headline: strict (`<N> deals, $<total>`) and
broad (`<M> deals, $<total>`, of which <M−N> implicit). Add the per-Geo counts, whether data was
fresh or cached (with age), any Geo with zero flags, and the watch-list count. The markdown reads
as a forwardable email — the skill does not send mail.

## Notes & gotchas

- **Two reports, strict ⊆ broad.** Strict is the trustworthy-at-a-glance list (explicit customer
  statements only); broad adds implicit slips (next-FY budget, unclearable gates) each labeled
  `implicit`. Every strict deal also appears in broad as `explicit`. Produce both from one pull.
- **Most-recent call governs.** The single most common mistake is flagging a deal off an old
  "we'll close next quarter" line that a later call already retracted. Always reconcile against
  the newest call before flagging — for both bars. That recency check is why the script ships
  *every* call, not just one.
- **`slip_timing_hits` is triage, not truth.** Use it to find the deals worth reading closely and
  to fast-exclude deals with no later-timeframe language from the *strict* bar — but always
  confirm against the actual call before flagging, and still weigh the empty-hit deals for a
  *broad* implicit gate.
- **Use ALL the `opp_notes`, cite the most recent, and remember they're internal.** Read every note
  field (`next_step`, the dated `next_steps_log`, `sa_next_steps`, `manager_notes`, `ae_notes`,
  `competitive_environment_notes`) — the clearest slip signal is often in the SA or manager notes, not
  `next_step`. Cite the **most recent timestamped** note that carries it (name the field + its date),
  and apply the most-recent-governs recency test so a stale `next_steps_log` line doesn't outvote a
  newer one. Notes are the *AE's* words, so they support **strict** only when they plainly record the
  *customer* naming a later close; an AE plan or musing is `broad`/implicit at most. (`notes_timing_hits`,
  now carrying a per-hit `date`, is the triage twin.)
- **This is not the at-risk report.** Competitor pressure, missing business case, product
  complaints, or churn are `gtm-at-risk-report` territory. Here the bar is close-date slippage —
  a stated or structurally-forced close *later than this quarter*. Keeping the two distinct is
  what makes each useful.
- **NACV is already opp-grain.** The script sums SKU NACV to the opp and de-dupes — rank on
  `nacv` directly. (If you ever join calls back in yourself, remember the frame is one row per
  *call*; summing NACV there inflates it ~3× — see the transcripts-lookup Proofs section.)
- **Live close dates matter.** The pull reads `opportunity_live` live, so a deal already re-dated
  out of the quarter (CloseDate moved to next quarter) correctly won't appear — it already
  slipped. That's a feature, not a gap; see the transcripts-lookup Proofs section (GE Healthcare).
- **Current quarter comes from `pipeline/config.py` (`QUARTER_START`/`QUARTER_END`).** When the
  team rolls the quarter forward there, both reports follow automatically.
- **Empty Geos are expected and informative.** A Geo with no flags at a given scrutiny level is a
  clean finding — state it, don't invent entries.
- **Freshness honesty.** Always say whether the data was freshly pulled or cached and how old.
```
