# Note-field change history for the GTM risk report

## Problem

The `gtm-risk-report` skill judges slip/loss/competitive risk partly from AE/SFDC note fields
(`next_step`, `sa_next_steps`, `manager_notes`, `loss_notes`, etc.). Today it only sees the
*current* value of each field — no sense of when that value was written, who wrote it, or what it
said before. A note that's been sitting unedited for eight months while the deal moved on reads
the same as one updated yesterday, which weakens the "most-recent evidence governs" judging rule
the skill already relies on for calls.

`[sfdc_trf].[opportunity_field_history_live]` is an SFDC field-history change log
(`Field`, `OldValue`, `NewValue`, `CreatedDate`, `CreatedById`, `OpportunityId`) that gives every
tracked field a dated change lineage. This lets the skill check a note's freshness and prior
wording, the same way it already checks a call's recency.

## Scope

Three changes, in this order (each depends on the last):

1. A new GTM context table doc for `opportunity_field_history_live`.
2. A pipeline change to `pipeline/gtm_shared_candidates.py` that pulls capped per-field history
   and attaches it to each candidate's `opp_notes`.
3. A `gtm-risk-report` `SKILL.md` update teaching the skill to use that history as a staleness/
   credibility check on notes it already reads — not a new rubric, not new triage logic.

Out of scope: resolving `CreatedById` to a human name (no user-name table is currently wired into
this pipeline); a new "note staleness" badge or rubric; backfilling history for fields not already
in `NOTE_FIELDS`.

## 1. Context doc — `gtm-context/gtm/context/tables/opportunity-field-history.md`

Follows the existing table-doc format (see `tables/opportunity.md` for the pattern: When to load /
Source / Primary key / Row grain / Related, then column tables).

- **Source**: `[sfdc_trf].[opportunity_field_history_live]`, same dedicated pool as
  `opportunity_live` (`SYNAPSE_CONN_STR`), no join key differences to work around.
- **Grain**: one row per field-change event. No natural single-column key; the practical key is
  `(OpportunityId, Field, CreatedDate)`.
- **Columns**:

  | Column | Semantic | Notes |
  |---|---|---|
  | `OpportunityId` | FK → `opportunity_live.Id` | 18-char SFDC ID, same join key the rest of the pipeline uses |
  | `Field` | API field name that changed | e.g. `SA_Next_Steps__c`, `NextStep` — **note: no `__c` on `NextStep`, it does have `__c` on the custom fields** |
  | `OldValue` / `NewValue` | Field value before/after the change | Free text, can be null (field previously empty) |
  | `CreatedDate` | When the change was made | The real timestamp to sort/filter on |
  | `CreatedById` | SFDC User ID of who made the change | **Not resolved to a name** — no `user_live`-equivalent table exists in this schema (confirmed: `sfdc_trf.user_live` does not exist). Treat as an opaque ID. |
  | `snaplogic_extract_date`, `snap_source_hash`, `dif_load_date` | ETL infrastructure | Never use in business queries, per the repo-wide rule in `README.md` |

- **Caveat carried over from the sample pull**: some fields (`SA_Next_Steps__c` observed) already
  contain a manually-typed running log *inside the field's own text* (e.g. `18/11/25 - SK ...`
  lines prefixed to the value on every edit). This means `CreatedDate` on this table and the dates
  embedded in `next_steps_history`'s parsed log (`_parse_history` in `gtm_shared_candidates.py`)
  can overlap or duplicate each other. The skill should treat them as two views of similar
  information, not double-count them as separate evidence.
- **Field-name mapping table**: reproduce the `NOTE_FIELDS` mapping from
  `gtm_shared_candidates.py` (opp_notes key → SFDC API `Field` value) so a reader doesn't have to
  cross-reference the pipeline code to know `sa_next_steps` ↔ `SA_Next_Steps__c`.

`README.md` gets one new row in the task→file map: "Note change lineage / staleness check on an
AE note" → `tables/opportunity-field-history.md`.

## 2. Pipeline — `pipeline/gtm_shared_candidates.py`

Add one query, run once per pull alongside the existing calls/opps queries (not per-deal):

```sql
SELECT OpportunityId, Field, OldValue, NewValue, CreatedDate, CreatedById
FROM [sfdc_trf].[opportunity_field_history_live]
WHERE OpportunityId IN ({ids})
  AND Field IN ('NextStep','Next_Steps_History__c','SA_Next_Steps__c','Manager_Notes__c',
                'Account_Executive_notes__c','Competitive_Environment_Notes__c','Description',
                'Loss_Notes__c','Technical_Win_Loss_Comments__c')
ORDER BY OpportunityId, Field, CreatedDate DESC
```

In pandas: group by `(OpportunityId, Field)`, take the top **5** rows per group (already sorted
newest-first by the query), map `Field` back to the `opp_notes` key via the existing `NOTE_FIELDS`
table, and attach as a new sibling key per note field: `<key>_history`, e.g. `sa_next_steps_history`.
Shape, mirroring the existing `calls[]` newest-first convention:

```jsonc
"opp_notes": {
  "sa_next_steps": "19/11/25 - SK New request regarding OnPrem installation\n...",
  "sa_next_steps_history": [
    { "date": "2025-11-19", "changed_by": "0058c00000DXvR3AAL",
      "old_value": "18/11/25 - SK the architectural was not successful...",
      "new_value": "19/11/25 - SK New request regarding OnPrem installation\n18/11/25 - ..." },
    { "date": "2025-11-11", "changed_by": "0058c00000DXvR3AAL",
      "old_value": null,
      "new_value": "11/11/25 - SK Received feedback. The project is undergoing..." }
  ],
  ...
}
```

- One `<key>_history` array per existing `NOTE_FIELDS` entry (9 total), each capped at 5 entries,
  `[]` when a field has no history rows.
- `changed_by` carries the raw `CreatedById` (opaque, per the context-doc caveat above) — do not
  attempt to resolve or fabricate a name.
- If the live pull for this new query fails, follow the same pattern as the rest of
  `gtm_shared_candidates.py`: fall back to cached JSON and surface it in `meta`, never fail the
  whole candidate pull over history alone (history is supplementary context, not required data).
- No new triage fields, no staleness computation in Python — the query pull and the group/cap
  is the only pipeline logic. Judgment stays in the skill.

## 3. Skill — `.claude/skills/gtm-risk-report/SKILL.md`

Two small additions, no new rubric:

**a) "Data this reads" candidate-fields table** — add a row:

| Field | Meaning |
|---|---|
| `opp_notes.<field>_history` | Up to 5 most recent changes to that note field, newest first, each `{date, changed_by, old_value, new_value}`. `changed_by` is a raw SFDC user ID, not a name. Use to judge a note's freshness and whether it's been superseded — not new evidence itself. |

**b) Judging workflow, step 3** — one new paragraph directly after the existing "Most-recent
evidence governs" rule (since it's the same category of guidance: which evidence to trust):

> **Check a note's lineage before leaning on it.** When a note field is meaningful evidence for
> any of the three rubrics, look at its `<field>_history` before citing it. If the history shows
> the field was edited *after* the wording you're relying on — read the newer `new_value`, it may
> have already resolved or changed the picture. If the current value has sat unedited for many
> months (compare its `next_steps_last_updated` / the top history entry's `date` against the
> deal's other recent activity) while newer calls show the deal has moved on, treat the note as
> stale supporting color rather than fresh evidence — cite the newer call instead, or note in
> `why` that the note is stale. Lineage is a credibility check on a note already in evidence, not
> a new source of flags on its own.

No change to the `verdicts` schema, `evidence` schema, or validation script — this only changes
what the skill reads while judging, not what it writes.

## Testing

- Existing `tests/test_select_risk_candidates.py` / shared-candidates tests get a new case: a
  fixture with a couple of history rows for one opp, asserting the grouped/capped/mapped shape
  attaches correctly and the 5-entry cap is enforced.
- No change needed to `validate_judgments.py` or its tests — the judgments schema is unchanged.

## Open questions I resolved during brainstorming (recorded, not re-litigated)

- Raw history + LLM judgment, not precomputed staleness flags (matches the skill's existing
  "triage aids over-fire, LLM confirms" philosophy).
- All 9 note fields get history, not just slip-relevant ones — loss/competitive notes benefit
  from lineage too.
- Capped at 5 most recent changes per field per opp, to keep candidate JSON size and per-deal
  reading load bounded, consistent with how `calls[]` isn't unbounded either.
