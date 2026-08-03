# Task 6 brief — SKILL.md updates: publish via publish_report + Slack delivery

Doc-only task (no code, no tests). Update BOTH skill instruction files so they (a) write reports
through the shared `publish_report` helper instead of hand-writing flat output paths, and (b) DM the
owner a summary + PDF via the Slack connector.

## Files
- Modify: `.claude/skills/gtm-competitive-risk-report/SKILL.md`
- Modify: `.claude/skills/gtm-slip-risk-report/SKILL.md`

Use Read to see exact current lines before each Edit (line numbers below are approximate).

## Edit A — competitive SKILL (`gtm-competitive-risk-report/SKILL.md`)

**A1.** Replace the Step 4 header (≈ line 115):
```
### 4. Assemble the report → `output/competitive_risk_report_<YYYY-MM-DD>.md`
```
with:
```
### 4. Assemble the report → publish via `publish_report` (`output/reports/competitive/latest/competitive_risk.md` + `.pdf`)
```

**A2.** Immediately UNDER that header (before the existing body/template), insert this block:
```
**Write the finished report through the shared publisher — do not hand-write output paths.** After
you assemble the markdown, publish it:

    import sys; sys.path.insert(0, "pipeline")
    from publish_report import publish_report
    publish_report("competitive", "competitive_risk", markdown_text)

It writes `output/reports/competitive/latest/competitive_risk.md` + `.pdf`, a dated archive copy under
`output/reports/competitive/archive/<date>/`, and returns their paths (`pdf_latest` is the PDF to send
in step 5b). The old flat `output/competitive_risk_report_<date>.md` path is gone.
```

**A3.** After the whole of Step 5 (the "### 5. Report back" section, which ends before "## Notes & gotchas"), insert the Step 5b block from **Edit C** below (using report `competitive`).

## Edit B — slip SKILL (`gtm-slip-risk-report/SKILL.md`)

**B1.** Replace the Step 4 header (≈ line 171):
```
### 4. Assemble BOTH reports → `output/slip_risk_report_strict_<YYYY-MM-DD>.md` and `…_broad_<YYYY-MM-DD>.md`
```
with:
```
### 4. Assemble BOTH reports → publish via `publish_report` (`output/reports/slip/latest/slip_strict.md` + `slip_broad.md`, each with `.pdf`)
```

**B2.** Immediately UNDER that header (before the existing body/template), insert:
```
**Write each finished report through the shared publisher — do not hand-write output paths.** After
you assemble each markdown report, publish it:

    import sys; sys.path.insert(0, "pipeline")
    from publish_report import publish_report
    publish_report("slip", "slip_strict", strict_markdown)
    publish_report("slip", "slip_broad",  broad_markdown)

Each call writes `output/reports/slip/latest/<stem>.md` + `.pdf`, a dated archive copy under
`output/reports/slip/archive/<date>/`, and returns their paths (`pdf_latest` is the PDF to send in
step 5b). The old flat `output/slip_risk_report_<variant>_<date>.md` paths are gone.
```

**B3.** After the whole of Step 5 (the "### 5. Report back" section), insert the Step 5b block from **Edit C** (using report `slip`, and note there are TWO PDFs — send both, or the broad one as primary; state that in the summary).

## Edit C — the Step 5b block to insert in BOTH files

Insert this new section (adjust the `<report>` and PDF wording per skill as noted above). Place it
AFTER Step 5 and BEFORE "## Notes & gotchas":
```
### 5b. Deliver to Slack (owner's DM)

After `publish_report` returns, DM the report owner a summary + the PDF via the **claude.ai Slack
connector** (a connection to Slack). This is agent-driven — you call the connector; the Python
scripts can't.

- **First run only:** call `mcp__claude_ai_Slack__authenticate`, hand the user the OAuth URL, then
  finish with `mcp__claude_ai_Slack__complete_authentication`. Once connected, check whether the
  connector exposes a file-upload tool and record the result here for future runs.
- **Each run:** post to the owner's own DM — a short summary (headline: N deals · $ exposed · per-Geo
  counts · data freshness) and attach the report PDF (`pdf_latest` from `publish_report`).
- **If the connector is message-only** (no file upload): post the summary plus the `pdf_latest` path
  instead; the PDF still lives in `output/reports/<report>/latest/`.
- A Slack DM leaves this machine (external boundary): run it as an explicit final step, never
  silently, and only to the owner's own DM.
```
For the slip skill, the "attach the report PDF" line should read: "attach both PDFs (`slip_strict.pdf`
and `slip_broad.pdf`), or the broad one as primary — say which in the summary."

## Do NOT
- Do not rewrite the step-4 report templates, the Subject-line format, or other prose that mentions
  the old report filenames in a content sense — only the write-path instruction, the header, and the
  new 5b section change.

## Verify
```bash
grep -n "publish_report(" .claude/skills/gtm-competitive-risk-report/SKILL.md .claude/skills/gtm-slip-risk-report/SKILL.md
grep -n "### 5b. Deliver to Slack" .claude/skills/gtm-competitive-risk-report/SKILL.md .claude/skills/gtm-slip-risk-report/SKILL.md
```
Expected: each file shows its `publish_report(...)` call(s) and one `### 5b.` header.

## Commit
```bash
git add ".claude/skills/gtm-competitive-risk-report/SKILL.md" ".claude/skills/gtm-slip-risk-report/SKILL.md"
git commit -m "docs(skills): publish reports via publish_report + add Slack DM delivery step"
```

## Report contract
Write full report to `.superpowers/sdd/2026-08-01-gtm-output-organization-and-slack-delivery/task-6-report.md`. Return ONLY: status, commit hash, one-line verify summary, concerns.
