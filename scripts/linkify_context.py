"""One-shot, idempotent transform: turns bare backticked `path/to/doc.md` references in
gtm-context/gtm/context/**.md into markdown links, keeping the visible text as the literal
root-relative path (skill instructions and CLAUDE.md say "load tables/opportunity.md" -- that
text must stay readable) while pointing the link target at the correct relative path from each
referencing file's own directory.

Usage:
    python scripts/linkify_context.py           # rewrite files in place
    python scripts/linkify_context.py --check    # print files that would change, write nothing
"""
import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTEXT_ROOT = ROOT / 'gtm-context' / 'gtm' / 'context'

REF = re.compile(r'(?<!\]\()`([A-Za-z0-9_./-]+\.md)(#[-\w]+)?`(?!\])')
FENCE = re.compile(r'^```')


def _linkify_line(line, src_dir, context_root):
    out, pos = [], 0
    for m in REF.finditer(line):
        path_part, anchor = m.group(1), m.group(2) or ''
        target_file = context_root / path_part
        if not target_file.exists():
            continue
        rel_target = os.path.relpath(target_file, src_dir).replace(os.sep, '/')
        out.append(line[pos:m.start()])
        out.append(f'[`{path_part}{anchor}`]({rel_target}{anchor})')
        pos = m.end()
    out.append(line[pos:])
    return ''.join(out)


def linkify_text(text, src_dir, context_root):
    in_fence = False
    lines = []
    for line in text.splitlines(keepends=True):
        if FENCE.match(line.strip()):
            in_fence = not in_fence
            lines.append(line)
            continue
        lines.append(line if in_fence else _linkify_line(line, src_dir, context_root))
    return ''.join(lines)


def linkify_file(path, context_root):
    text = path.read_text(encoding='utf-8')
    new_text = linkify_text(text, path.parent, context_root)
    changed = new_text != text
    if changed:
        path.write_text(new_text, encoding='utf-8')
    return changed


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help="print changed files, don't write")
    args = ap.parse_args()

    changed = []
    for path in sorted(CONTEXT_ROOT.rglob('*.md')):
        if args.check:
            text = path.read_text(encoding='utf-8')
            new_text = linkify_text(text, path.parent, CONTEXT_ROOT)
            if new_text != text:
                changed.append(path)
        else:
            if linkify_file(path, CONTEXT_ROOT):
                changed.append(path)

    verb = 'Would change' if args.check else 'Changed'
    for p in changed:
        print(f'{verb}: {p.relative_to(ROOT)}')
    print(f'{verb.split()[0]} {len(changed)} file(s)')
    if args.check and changed:
        sys.exit(1)


if __name__ == '__main__':
    main()
