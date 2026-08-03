# Task 4 brief — gitignore output/data/, keep output/reports/

Windows, Git Bash. Tiny task: ignore machine artifacts, keep reports tracked.

## File
- Modify: `.gitignore` (the PROJECT one at the repo-relative project root — the same folder as `CLAUDE.md`. It already exists, 77 bytes. APPEND; do not rewrite existing lines.)

## Step 1 — append the rule
Append these two lines to the existing `.gitignore` (keep a trailing newline; do not disturb existing content):
```
# Machine artifacts from the GTM skills (reports/ stays tracked)
output/data/
```

## Step 2 — verify
Run (Git Bash):
```bash
git check-ignore output/data/slip/slip_candidates.json ; echo "exit=$?"
```
Expected: the command echoes the path `output/data/slip/slip_candidates.json` (meaning it IS ignored) and `exit=0`. If it prints nothing / `exit=1`, the rule didn't take — fix it.

Also confirm reports are NOT ignored:
```bash
git check-ignore output/reports/slip/latest/slip_broad.md ; echo "exit=$?"
```
Expected: prints nothing and `exit=1` (NOT ignored — good). (The file need not exist for check-ignore to answer.)

## Step 3 — commit
```bash
git add .gitignore
git commit -m "chore: gitignore output/data (machine artifacts)"
```

## Report contract
Write full report to `.superpowers/sdd/2026-08-01-gtm-output-organization-and-slack-delivery/task-4-report.md`. Return ONLY: status, commit hash, the two check-ignore results, concerns.
