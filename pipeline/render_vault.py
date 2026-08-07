"""Emit the risk report's flagged deals as an Obsidian vault: one note per deal, accumulating
dated history across weekly runs, with a free-form section below the generated block preserved
byte-for-byte. Side output only -- skips cleanly if GTM_VAULT_PATH is unset or doesn't exist.
See docs/superpowers/specs and .claude/skills/gtm-risk-report/SKILL.md for the workflow this
plugs into; consumes render_risk_report.build_view_model()'s output directly.
"""
import json
import re
from pathlib import Path

from render_risk_report import _resolve_highlight_span
from config import VAULT_ROOT

BEGIN = '<!-- BEGIN GENERATED — do not edit above this block; write your notes below END -->'
END = '<!-- END GENERATED -->'

_SEVERITY_EMOJI = {'strong': '🔴', 'moderate': '🟠', 'weak': '🟡'}
_HISTORY_VISIBLE = 5


def merge(existing, generated):
    """existing: prior note text or None. generated: freshly rendered head (frontmatter through
    END marker). Returns the merged text, or None if `existing` can't be safely merged (missing
    or duplicated END marker) -- caller should skip writing and warn."""
    if existing is None:
        return generated + "\n\n## My notes\n\n"
    if existing.count(END) != 1:
        return None
    tail = existing[existing.index(END) + len(END):]
    return generated + tail


def write_if_changed(path, text):
    if path.exists() and path.read_text(encoding='utf-8') == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return True


def _safe_filename(s):
    return re.sub(r'[<>:"/\\|?*]', '_', s).strip()


def deal_note_path(vault_root, deal):
    name = f"{_safe_filename(deal['account_name'])} — {deal['opportunity_id'][-6:]}.md"
    return Path(vault_root) / 'GTM' / 'Deals' / name


def run_note_path(vault_root, date):
    return Path(vault_root) / 'GTM' / 'Risk Reports' / f"{date}.md"


def _state_path(vault_root):
    return Path(vault_root) / 'GTM' / '.gtm-state.json'


def _load_state(vault_root):
    p = _state_path(vault_root)
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding='utf-8'))


def _save_state(vault_root, state):
    _state_path(vault_root).write_text(json.dumps(state, indent=2), encoding='utf-8')


def _evidence_markdown(evidence):
    lines = []
    for e in evidence:
        text = e.get('context', '')
        spans = []
        for h in e.get('highlights') or []:
            resolved = _resolve_highlight_span(text, h)
            if resolved:
                spans.append(resolved[:2])
        spans.sort()
        out, pos = [], 0
        for s, e_ in spans:
            out.append(text[pos:s])
            out.append(f"**{text[s:e_]}**")
            pos = e_
        out.append(text[pos:])
        rendered = ''.join(out)
        source = e.get('call_time') or e.get('field') or e.get('date') or ''
        lines.append(f"- **{e['badge']}** · {e.get('source', '')} {source} — \"{rendered}\"")
    return lines


def _deal_headline(deal):
    parts = []
    for badge in ('slip', 'loss', 'competitive'):
        v = deal['verdicts'].get(badge, {})
        if v.get('flagged'):
            sev = v.get('severity')
            tag = f"{badge}({sev})" if sev else badge
            emoji = _SEVERITY_EMOJI.get(sev, '')
            parts.append(f"{emoji} {tag}".strip())
    return ' · '.join(parts)


def _render_history(history):
    recent = history[-_HISTORY_VISIBLE:]
    older = history[:-_HISTORY_VISIBLE]
    lines = ["### History"]
    for h in reversed(recent):
        lines.append(f"- **{h['date']}** — {h['headline']} — ${h['nacv']:,.0f} — \"{h['snippet']}\"")
    if older:
        lines.append(f"<details><summary>Older ({len(older)} runs)</summary>")
        for h in reversed(older):
            lines.append(f"- **{h['date']}** — {h['headline']} — ${h['nacv']:,.0f} — \"{h['snippet']}\"")
        lines.append("</details>")
    return '\n'.join(lines)


def _render_deal_head(deal, date, history):
    fm = [
        '---',
        f"opportunity_id: {deal['opportunity_id']}",
        f"geo: {deal['geo']}",
        f"account_executive: {deal.get('account_executive') or ''}",
        f"stage: {deal.get('stage') or ''}",
        f"close_date: {deal.get('close_date') or ''}",
        f"nacv: {deal['nacv']:.0f}",
        f"badges: [{', '.join(deal['badges'])}]",
        f"tags: [{', '.join(f'gtm/risk/{b}' for b in deal['badges'])}, gtm/geo/{deal['geo']}]",
        f"first_flagged: {history[0]['date'] if history else date}",
        f"last_flagged: {date}",
        '---',
        BEGIN,
        f"# {deal['account_name']}",
        '',
        f"**{date}** · {_deal_headline(deal)} · ${deal['nacv']:,.0f} · closes {deal.get('close_date') or '?'}",
        '',
    ]
    for badge in ('slip', 'loss', 'competitive'):
        v = deal['verdicts'].get(badge, {})
        if v.get('flagged') and v.get('why'):
            fm.append(f"> {v['why']}")
    fm.append('')
    fm.append('### Evidence (this run)')
    fm.extend(_evidence_markdown(deal['evidence']))
    fm.append('')
    fm.append('_History lists only the weeks this deal was flagged._')
    fm.append(_render_history(history))
    fm.append(END)
    return '\n'.join(fm)


def _snippet(deal):
    for e in deal.get('evidence', []):
        if e.get('context'):
            return e['context'][:120]
    return ''


def emit_vault(view_model, *, date, vault_root=None):
    root = vault_root or VAULT_ROOT
    if not root:
        return None
    root = Path(root)
    if not root.exists():
        print(f"Vault path {root} not found — skipping")
        return None

    state = _load_state(root)
    warnings = []

    for deal in view_model['deals']:
        oid = deal['opportunity_id']
        rec = state.setdefault(oid, {'filename': None, 'history': []})
        path = deal_note_path(root, deal)
        if rec['filename'] and rec['filename'] != path.name:
            old_path = Path(root) / 'GTM' / 'Deals' / rec['filename']
            if old_path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                old_path.rename(path)
        rec['filename'] = path.name

        history = rec['history']
        if not history or history[-1]['date'] != date:
            history.append({
                'date': date, 'headline': _deal_headline(deal),
                'nacv': deal['nacv'], 'snippet': _snippet(deal),
            })

        generated = _render_deal_head(deal, date, history)
        existing = path.read_text(encoding='utf-8') if path.exists() else None
        merged = merge(existing, generated)
        if merged is None:
            warnings.append(f"{oid}: END marker missing/duplicated in {path.name} — skipped")
            continue
        write_if_changed(path, merged)

    run_lines = [f"# Risk Report — {date}", '']
    for deal in view_model['deals']:
        run_lines.append(f"- [[{deal_note_path(root, deal).stem}]] — {_deal_headline(deal)} — ${deal['nacv']:,.0f}")
    write_if_changed(run_note_path(root, date), '\n'.join(run_lines) + '\n')

    _save_state(root, state)
    for w in warnings:
        print(f"WARNING: {w}")
    return {'root': root, 'warnings': warnings}
