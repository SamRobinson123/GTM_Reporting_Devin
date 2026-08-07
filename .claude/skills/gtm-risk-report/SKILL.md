---
name: gtm-risk-report
description: >-
  Generate ONE combined risk report for the Tricentis GTM pipeline covering every open
  opportunity closing this quarter, flagged for any of three risks in a single pass: SLIP
  (call summaries show the customer won't close this quarter — commit-integrity / forecast risk),
  LOSS (the customer has committed to a competitor or explicitly refused to buy — going Closed
  Lost outright, not just later), and COMPETITIVE (the customer is leaning on a rival testing
  tool like Selenium, Katalon, UFT/OpenText, Worksoft, Panaya, JMeter, BrowserStack, Leapwork… or
  planning to build their own testing in-house instead of buying). Use this whenever the user
  asks which in-quarter deals are going to slip, push, or miss the quarter; which "commit"/
  forecast deals are really closing later; which deals we're going to lose or which are dying;
  "will we win this"; deals with a stated refusal/cancellation/budget-cut; who we're losing to;
  deals where the customer mentions a rival tool or an alternative vendor; "build vs buy";
  customers talking about doing testing in-house / open-source / home-grown frameworks;
  competitive-threat, displacement, or forecast-vs-reality risk by geo/region — even if they
  don't say "report," "slip," "loss," or "competitor." One deal can carry more than one badge; a
  leader gets one row per deal with every risk and its evidence in one place, not three documents
  to cross-reference by hand. (Generic keyword risk signals that don't meet one of the three
  specific bars below are out of scope for this report.)
---

# GTM risk report (slip · loss · competitive)

Three things can go wrong with an in-quarter deal: it **slips** to a later quarter, it dies
outright and we **lose** it, or a **competitor** — a rival tool or the customer's own build-in-
house plan — is the reason either of those might happen. All three live in the same call
transcripts and the same SFDC notes. Reading those three times to write three separate documents
is wasted work and gives a leader three things to cross-reference by hand. This skill reads each
deal's calls and notes **once**, classifies it against all three rubrics in the same pass, and
renders **one** self-contained HTML report: `output/reports/risk/latest/risk_report.html`.

**The merge changes how many times the calls get read, not what counts as risky.** Every judging
bar and severity phrase below is preserved from the three reports this replaces
(`gtm-slip-risk-report`, `gtm-loss-risk-report`, `gtm-competitive-risk-report`). A deal can carry
zero, one, two, or all three badges.

**Load the competitive reference first:** `gtm-context/gtm/context/reference/tricentis-competitive.md`.
It lists our products, the competitor landscape by segment, build-vs-buy signals, the per-
competitor threat profiles, and transcript-spelling gotchas (`Catalon`=Katalon, `Renorex`=Ranorex,
`Trisentis`=us). Your competitive and loss judgment should rest on it, not on guesswork about who
competes with whom.

## Data this reads

`output/data/risk/risk_candidates.json`, produced by this skill's `select_risk_candidates.py`. It
is the same shared two-pool call-context pull the three predecessor skills used
(`pipeline/gtm_shared_candidates.py`, see `gtm-context/gtm/context/tables/transcripts-lookup.md`),
scoped to **open opps closing in the CURRENT quarter with ≥1 reviewed call**, deduped to opp
grain, sorted by Geo then NACV descending, **no top-N cap**. Each candidate carries:

| Field | Meaning |
|-------|---------|
| `opportunity_id` · `geo` · `nacv` | ID, Geo bucket, opp-grain USD NACV (SKU-summed, already deduped — safe to rank on) |
| `account_name` | **Real** SFDC account name (not the anonymized transcript placeholder) |
| `account_executive` / `ae_email` | The employee working the deal |
| `stage` / `stage_age_days` · `deal_type` / `segment` / `source` · `close_date` / `created_date` | Enrichment |
| `calls` | **All** the deal's calls, **newest first** — each `{call_time, clari_url, summary}`. Index 0 is most recent. |
| `opp_notes` | **AE / SFDC opportunity notes** — all of `{next_step, next_steps_history, next_steps_last_updated, sa_next_steps, manager_notes, ae_notes, competitive_environment_notes, description, loss_notes, technical_win_loss_comments}` (each `null` when blank), plus **`next_steps_log`**: `next_steps_history` parsed into a **newest-first list of `{date, author, text}`**. Read **every** field, not just `next_step` or the booleans — the governing signal often lives in `sa_next_steps`, `manager_notes`, or an older log entry. |
| `opp_notes.<field>_history` | Up to 5 most recent changes to that note field, newest first, each `{date, changed_by, old_value, new_value}`. `changed_by` is a raw SFDC user ID, not a name — never resolve or invent one. Use to judge a note's freshness and whether it's been superseded — not new evidence itself. |
| `slip_timing_hits` / `notes_timing_hits` | **Triage aid** — later-than-quarter phrasing in calls / notes (each `{call_time or field, date?, snippet}`). Non-empty = read closely; empty ≠ cleared, still confirm. **Not the verdict.** |
| `competitors_named` / `competitor_hits` / `diy_hits` | **Triage aid** — rival tools and build-in-house language across calls. **Triage over-fires by design** (open-source names, "Monte Carlo" the vendor vs the method) — confirm in the call before flagging. |
| `refusal_hits` | **Triage aid** — sentences/notes stating the customer will not buy, any reason — each `{source: 'call'|'note', call_time or field, date?, snippet}`. |
| `loss_notes_populated` / `technical_win_loss_populated` | `true` when the rep has already logged something in `Loss_Notes__c` or `Technical_Win_Loss_Comments__c` on a still-open deal — a strong signal. Read the actual text (`opp_notes.loss_notes` / `opp_notes.technical_win_loss_comments`), don't just report the boolean. |
| `triaged` | `true` if **any** of the seven triage fields above fired. Deals with `triaged: false` still get a full (lightweight) verdict — see step 3. |

## Workflow

### 1. Authenticate (Synapse needs a live `az login`)

The pull reaches Synapse with `AzureCliCredential`, which reads whatever `az login` cached. Check
first (read-only, non-interactive):

```
az account show
```

`az` is often not on PATH on this machine even though it's installed — if "command not found",
use the full path: `"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd" account show`.
Success (expected `user.name` = `s.robinson@tricentis.com`) means you're authenticated. If it
errors ("Please run 'az login'"), **stop and ask the user** to type `! az login` in the prompt
(it's interactive — browser/device-code — and can't be driven from a tool call), then re-invoke.
**Never fabricate a token or work around the login.**

### 2. Build the candidate set (deterministic)

```
python .claude/skills/gtm-risk-report/scripts/select_risk_candidates.py
```

Runs the targeted two-pool pull (~1–2 min; no win-probability notebook) and writes
`output/data/risk/risk_candidates.json`. Prints the quarter, whether the data was freshly pulled
or cached, and the candidate/triage counts per Geo. **If the live pull fails** (VPN down, driver
error), it says so and falls back to the cached JSON — surface that plainly in the report; never
present cached data as live.

### 3. Judge every candidate once — read each deal's calls and notes ONE time

**Do not make three passes over the candidate set.** You are not producing three reports; you are
producing one row per deal. Read a deal's calls newest-first and its notes once, and **before you
move to the next deal, answer all three rubrics for it.** Write the deal's judgment object as soon
as you finish it — don't accumulate three separate lists and merge them at the end; that's what
turns into three sequential passes under time pressure.

Per deal:

1. Read `calls[0]` (newest) fully, then the rest newest-first, then every field of `opp_notes`
   — including the `loss_notes` / `technical_win_loss_comments` *text*, not just the boolean.
2. While reading, hold all three questions below **at once** — they're grouped together
   deliberately so you don't have to context-switch between three separate rubric sections.
3. Write the deal's full judgment object (all three `verdicts` keys, `evidence`, `read_log`)
   before opening the next deal.

**Triage to stay tractable across the full set** (can be a few hundred opps). A deal with any
non-empty triage field is worth reading in full first. For a `triaged: false` deal, a quick scan
of the newest call plus `opp_notes.next_step` / the top of `next_steps_log` is enough to confirm
no later-timeframe, competitive, refusal, or DIY language — still give the larger ones a closer
look for an implicit slip gate. Never flag anything off a triage snippet alone — always confirm
against the actual call or note; the snippet can be an old line, or about implementation timing
rather than the purchase, or a seller's pitch rather than the customer's stance.

**Two rules shared across all three rubrics:**
- **Customer's intent/stance, not ours.** "We'll follow up next quarter" from the AE is a next
  step, not a customer slip. "I'm worried we'll lose this" without a customer-sourced reason is
  a generic risk vibe, not a flag for this report. Look for who is talking.
- **Most-recent evidence governs.** Read `calls[0]` first, then scan the rest to confirm a
  **newer** call or note hasn't retracted or resolved the signal. If the newest evidence walks it
  back, don't flag it, whatever older evidence said. If nothing newer contradicts an older
  signal, it still stands — but always cite the most recent evidence that supports the verdict.
- **Check a note's lineage before leaning on it.** When a note field is meaningful evidence for
  any of the three rubrics, look at its `<field>_history` before citing it. If the history shows
  the field was edited *after* the wording you're relying on, read the newer `new_value` — it may
  have already resolved or changed the picture. If the current value has sat unedited for many
  months (compare `next_steps_last_updated` / the top history entry's `date` against the deal's
  other recent activity) while newer calls show the deal has moved on, treat the note as stale
  supporting color rather than fresh evidence — cite the newer call instead, or note in `why` that
  the note is stale. Lineage is a credibility check on a note already in evidence, not a new
  source of flags on its own.

---

#### Rubric 1 — SLIP (kind: `explicit` | `implicit`)

A deal dated to close this quarter that the calls or notes say will actually close later.

- **`explicit`** — the customer *explicitly* states, or unambiguously conveys, they will **not**
  close this quarter — ideally naming a later timeframe ("targeting Q1", "after our fiscal year
  starts in Feb", "signing in 2027 or later"). General friction ("still evaluating", "waiting on
  legal") is **not** enough. When in doubt, leave it out.
- **`implicit`** — everything in `explicit`, **plus** a specific, current condition that makes an
  in-quarter close implausible even without an explicit statement: next-fiscal-year / next-
  budget-cycle funding stated as the gate, a hard gate that can't clear in the weeks left
  (POC/pilot not yet started while in a late stage, procurement/legal/security not yet begun,
  architecture/cyber approval pending), or a stated implementation/go-live far enough out that an
  in-quarter *signature* is implausible. Exclude generic churn risk and product complaints — that's
  not slippage. Looser, **not** limitless — there must be a concrete, recent reason, not just a
  slow-feeling deal.

**Notes weighing (slip-specific):** the AE notes often state timing more plainly than any call.
Read **all** note fields, not just `next_step` — the signal frequently sits in `sa_next_steps`
(POC/PoV timing) or `manager_notes`, not the one-line `next_step`. Use the **most recent
timestamped** note (`next_steps_log` is newest-first with a `date` on every entry); if an older
entry carries the signal and a newer one supersedes it, say so (e.g. a **Feb** "push into Q2?" log
line is stale if the **Jul 14** entry says "NDA signed, POC, plans to close in Q3"). A note is
`explicit`-eligible only when it clearly **records the customer** stating a later close; an AE's
own plan or musing is `implicit` at most (author is internal — that rule applies with extra
force).

`evidence_source`: `calls` | `notes` | `both`, tagging where the slip signal comes from.

#### Rubric 2 — LOSS (bar: `committed-to-competitor` | `explicit-refusal`)

Narrowest, highest-stakes bar: not "slipping later," but "we are going to lose this outright."

1. **Committed-to-a-competitor** (narrower than the competitive bar below). Competitive flags any
   mention, evaluation, or preference — deals we can still win. Loss flags only the subset where
   the customer has **decided on, selected, or is finalizing** a rival: "we've selected Katalon,"
   "going with Worksoft," "lost the bake-off to UiPath." A deal merely "evaluating" or "leaning
   toward" a rival stays competitive-only — don't pull it into loss on a soft mention.
2. **Explicit refusal to buy, for any stated reason** — not just competitive. "Project was
   cancelled," "budget got cut," "decided not to move forward," "no longer a priority," "walking
   away." The reason doesn't have to be competitive. `loss_notes_populated` /
   `technical_win_loss_populated` are a strong version of this signal — a rep pre-logging loss
   reasoning on a still-open deal is rarely wrong.

**Severity** (loss-specific semantics, differ from competitive's below):
- 🔴 **Strong** — an explicit refusal, a stated competitor decision, or a populated
  `loss_notes`/`technical_win_loss_comments` field.
- 🟠 **Moderate** — a strong implicit signal (deal gone quiet after a competitive loss elsewhere in
  the account, or a refusal-adjacent phrase without full confirmation).
- 🟡 **Weak** — thin or ambiguous evidence that still clears the bar but isn't conclusive.

A deal can appear in both slip and loss only if there's evidence it will BOTH slip in timing on
some parts AND separately is at risk of dying — rare; when in doubt, use whichever bar the
strongest evidence supports.

#### Rubric 3 — COMPETITIVE (kind: `competitor` | `build-in-house` | `both`)

**A deal is a competitive/DIY risk only if ALL of these hold:**

1. **It's the CUSTOMER's stance, not the seller's.** "Unlike Selenium, Tosca is codeless" from an
   AE is a pitch. Flag only when the *buyer* is evaluating, preferring, already using a rival, or
   signalling they'll build their own.
2. **It's a RIVAL or a build-your-own intent — not us, and not an incumbent we're displacing.**
   Our own products (Tosca, qTest, NeoLoad, LiveCompare, Testim, SeaLights, Vera, Data Integrity)
   get named constantly — that's the deal, not a threat. **"We're replacing UFT/Worksoft with
   Tricentis" is a win** (we beat the incumbent) — don't flag it.
   - `competitor` = the customer is weighing/preferring a commercial or open-source rival as an
     alternative to buying our tool.
   - `build-in-house` = the customer intends to build and maintain their own framework/harness or
     lean on their internal QE/SDET team instead of buying.
   - Open-source names (Selenium/Playwright/Cypress/JMeter/k6) sit on both sides — decide by
     intent (evaluating it as a product = `competitor`; building/owning it themselves =
     `build-in-house`). A deal can be `both`.
3. **The most recent call still supports it.** If the newest call closes the threat out, don't
   flag it; if an older call raised it and nothing newer resolves it, it stands.

Once a deal qualifies, pull its per-competitor
[threat profile](../../../gtm-context/gtm/context/reference/tricentis-competitive.md#competitor-threat-profiles--the-color-behind-each-name)
(why the customer would pick that rival, the price signal, our counter) so the write-up carries
judgment, not just a tool name.

**Severity** (competitive-specific semantics, judged on the customer's stance *today*, not deal
size):
- 🔴 **Strong** = explicit preference or a loss.
- 🟠 **Moderate** = active evaluation / bake-off.
- 🟡 **Weak** = merely mentioned, inferred, stale, or we're already ahead.

---

**Untriaged deals** (`triaged: false`) still get a full judgment object — `badges: []`, all three
`verdicts` as `{"flagged": false, "why_not": ...}`, `read_log.calls_read` still complete (you did
read them, just lightly). Don't skip writing these; `unjudged` must end up empty.

### 4. Write the judgment artifact

Write `output/data/risk/risk_judgments.json` with the Write tool. Schema:

```jsonc
{
  "meta": {
    "generated_at": "<iso timestamp>", "quarter": "<from risk_candidates.json meta>",
    "quarter_start": "...", "quarter_end": "...", "data": "<freshly pulled | cached, ~Nh old>",
    "candidates_total": <int>, "triaged_total": <int>, "judged_total": <int>,
    "flagged_total": <int>, "competitive_reference_read": true
  },
  "deals": [{
    "opportunity_id": "006AK0000012Xy",
    "read_log": {
      "calls_read": ["<every call_time for this deal, exactly>"],
      "note_fields_read": ["next_step", "sa_next_steps", "loss_notes", "..."],
      "single_pass": true
    },
    "badges": ["loss", "competitive"],           // subset of ["slip","loss","competitive"]
    "verdicts": {
      "slip": { "flagged": false, "why_not": "<one line>" },
      // when flagged: "kind": "explicit"|"implicit", "evidence_source": "calls"|"notes"|"both",
      //               "verdict": "<one-line summary>", "why": "<1-3 sentences>"
      "loss": {
        "flagged": true, "severity": "strong",         // strong|moderate|weak -> 🔴|🟠|🟡
        "bar": "committed-to-competitor",              // |explicit-refusal
        "verdict": "Customer committed to a competitor", "why": "<1-3 sentences>"
      },
      "competitive": {
        "flagged": true, "severity": "strong",
        "kind": "competitor",                          // |build-in-house|both
        "competitors": ["Katalon", "Worksoft"],
        "verdict": "Rival named in 3 calls this quarter", "why": "<1-3 sentences, grounded in the reference>"
      }
    },
    "evidence": [{
      "badge": "loss",
      "source": "call",                    // "call" | "note"
      "call_time": "2026-07-29 14:02:00",  // calls only
      "clari_url": "https://...",          // calls only
      "field": "loss_notes",               // notes only — the opp_notes KEY (renderer maps to a display label)
      "speaker": "Sarah Kim", "role": "Procurement Lead",   // OMIT when unknown — never invent
      "author": "J. Alvarez",              // notes only, when known
      "date": "2026-07-29",                // null for undated flat note fields
      "context": "<2-4 VERBATIM sentences copied from the call summary or note field, real surrounding context — never the bare trigger phrase>",
      "highlights": [{ "text": "we've selected Katalon", "nth": 1 }]
    }]
  }],
  "watch_list": [{ "opportunity_id": "...", "reason": "most-recent call summary blank" }],
  "unjudged": []                           // must be empty
}
```

Field rules:
- **`context` must be copied verbatim** from `calls[i].summary` or the `opp_notes` field, trimmed
  at sentence boundaries — 2-4 sentences, real surrounding context, not the bare trigger phrase.
  This is what the report's evidence blocks show.
- **`highlights[].text` must be a literal substring of that same evidence item's `context`.** Your
  job is "copy a block, then copy a shorter run of words out of the block you just copied" — a
  local, one-screen operation. Don't invent phrasing or fix typos; copy exactly. `nth` (default 1)
  disambiguates a phrase that appears twice in one context.
- **`field` is the `opp_notes` key** (`loss_notes`, `sa_next_steps`, `next_steps_history`, …), not
  the SFDC API name — the renderer maps it to a display label.
- **Never invent `speaker`/`role`.** Omit them when the call summary doesn't attribute.
- **The same call may appear as evidence under two badges** with different `context`/`highlights`
  — that's one read, two classifications, not two reads. (E.g. one excerpt of a call frames the
  loss decision, a different excerpt of the *same* call names the rival for the competitive badge.)
- Severity is lowercase in JSON (`strong`/`moderate`/`weak`); the renderer maps to 🔴/🟠/🟡. Slip
  carries **no** severity/emoji — it keeps `kind` + `evidence_source` instead.

### 5. Validate

```
python .claude/skills/gtm-risk-report/scripts/validate_judgments.py
```

Read-only; exits non-zero and lists every problem if the judgment file doesn't hold up: missing
deals, a triaged deal missing a rubric verdict, `calls_read` not matching the candidate's actual
calls (the mechanical proof that a deal wasn't shortcut), unresolvable highlights, or inconsistent
badges/severities. Fix the judgments file and re-run until it's clean — this is what proves "one
read of every deal's calls, judged against all three rubrics," not just a claim.

### 6. Render

```
python -c "import sys; sys.path.insert(0, 'pipeline'); from render_risk_report import render_risk_report; print(render_risk_report())"
```

Joins the judgments onto the candidates and the Regional Pipe Balance data
(`output/gtm_timepoints.json`, produced by `pipeline/coverage.py`), inlines everything (JSON data,
the Tricentis logo, CSS, JS) into one file, and writes
`output/reports/risk/latest/risk_report.html` plus a dated archive copy. Refuses to render (raises)
if validation fails — fix the judgments file, don't bypass it. No PDF, no Slack delivery, no
separate per-report pages. If `GTM_VAULT_PATH` is set (see `pipeline/render_vault.py`), the same
render step also emits/updates an Obsidian vault note per flagged deal — skipped silently if unset.

### 7. Report back

Give the file path, the headline (`<N> deals flagged, $<total NACV>`), the per-badge counts
(loss/slip/competitive), the multi-risk deal count, data freshness, and any validation warnings.
It reads as something a leader opens directly — the skill does not send mail or Slack. If a vault
path was configured, mention the vault root written to as well.

## Notes & gotchas

- **One read, three classifications — that's the whole point of this skill.** If you catch
  yourself re-opening a deal's calls for a second rubric, stop; the rubric card above exists so
  all three bars are on screen at once.
- **Triage over-fires by design** across all three rubrics — `slip_timing_hits`,
  `competitor_hits`/`diy_hits`, `refusal_hits` are recall-first shortlists. Confirm in the actual
  call or note before flagging; never flag off a snippet alone.
- **Us ≠ a competitor; a displaced incumbent = a win.** The two most common competitive/loss false
  positives: flagging a deal because our own product is named, and flagging a deal where the
  customer is *switching to us* from UFT/Worksoft.
- **Loss is narrower than competitive on purpose.** Every loss deal with a competitor signal could
  also appear as competitive, but not every competitive deal belongs in loss.
- **Slip is a different axis from loss.** A deal that closes *later* is slip. A deal that never
  closes is loss. A deal can carry both badges only when there's real evidence for both.
- **NACV is already opp-grain** — rank on `nacv` directly; never sum on the call frame.
- **Current quarter comes from `pipeline/config.py`.** Scope follows when the team rolls it forward.
- **Freshness honesty.** Always say whether data was freshly pulled, cached, or reused from an
  earlier pull this run (`meta['data']` says which).
- **Empty rubrics are expected and informative.** A deal, or an entire Geo, with zero flags is a
  clean finding — state it, don't invent entries.
