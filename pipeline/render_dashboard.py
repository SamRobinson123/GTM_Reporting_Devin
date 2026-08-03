"""
Static multi-page HTML dashboard combining the GTM risk reports (slip, loss, competitive). Purely
a rendering step -- it does NOT re-run any judgment, it converts each skill's ALREADY-ASSEMBLED
markdown report into a styled HTML page ("The Risk Brief": a masthead + click-through ledger),
with a shared nav bar and cross-links between reports that flag the same opportunity_id. No
server or JS required -- open output/reports/dashboard/index.html directly in a browser (or email
the file -- native <details> works offline).
"""
import re
import datetime as dt
from pathlib import Path
import markdown
from config import OUTPUT

_PAGES = {'slip': 'slip.html', 'loss': 'loss.html', 'competitive': 'competitive.html'}
_TITLES = {'slip': 'Slip-Risk', 'loss': 'Loss-Risk', 'competitive': 'Competitive-Risk'}
_TAGLINES = {
    'slip': 'Dated to close this quarter — but the calls and notes say later.',
    'loss': 'Headed to Closed Lost, not just delayed.',
    'competitive': 'A rival or build-vs-buy threat is in play.',
}

# Matches a report card heading like "1. Acme — 006AAAAAAAAAAAAAAA · $10 · ..." (with or without
# the leading "### "/"## " markdown marker -- used both to find the heading line in raw markdown
# (with marker) and to parse its fields once isolated as a card heading (without marker).
_OID_HEADING = re.compile(r'^(#{2,3}\s+.*?—\s+)(006[0-9A-Za-z]{12,15})(\b.*)$', re.M)
_CARD_META = re.compile(r'^(?P<num>\d+)\.\s+(?P<name>.+?)\s+—\s+(?P<oid>006[0-9A-Za-z]{12,15})'
                         r'\s*·\s*\$(?P<amount>[\d,]+)\s*(?:·\s*(?P<rest>.*))?$')
_MONEY = re.compile(r'\$[\d,]+(?:\.\d+)?')
_DEALCOUNT = re.compile(r'(\d+)\s+(?:in-quarter\s+)?deals?')
_GEO_HEAD = re.compile(r'^## (.+)$', re.M)
_CARD_HEAD = re.compile(r'^### (.+)$', re.M)


def _split_sections(text, pattern):
    """Split text on a heading pattern (## or ###). Returns [(heading_or_None, body), ...] --
    heading is None for the preamble before the first match, if any."""
    matches = list(pattern.finditer(text))
    if not matches:
        return [(None, text)]
    sections = []
    if matches[0].start() > 0:
        sections.append((None, text[:matches[0].start()]))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections.append((m.group(1).strip(), text[m.end():end]))
    return sections


def _severity_class(text):
    """strong/moderate/weak from the 🔴🟠🟡 severity markers (loss, competitive) or the
    explicit/implicit verdict tags (slip); neutral if neither is present."""
    if '🔴' in text: return 'strong'
    if '🟠' in text: return 'moderate'
    if '🟡' in text: return 'weak'
    if '(explicit)' in text: return 'strong'
    if '(implicit)' in text: return 'moderate'
    return 'neutral'


def _md(text):
    return markdown.markdown(text.strip(), extensions=['tables', 'fenced_code']) if text.strip() else ''


def _render_card(heading, body):
    sev = _severity_class(heading + body)
    m = _CARD_META.match(heading)
    if m:
        summary = (f'<span class="card-num">{m.group("num")}</span>'
                   f'<span class="card-name">{m.group("name")}'
                   f'<span class="card-oid mono">{m.group("oid")}</span></span>'
                   f'<span class="card-amount">${m.group("amount")}</span>')
    else:
        summary = f'<span class="card-name">{heading}</span>'
    return (f'<details class="card card--{sev}"><summary>{summary}</summary>'
            f'<div class="card-body">{_md(body)}</div></details>')


def _render_report_main(md):
    preamble_sections = _split_sections(md, _GEO_HEAD)
    preamble = preamble_sections[0][1] if preamble_sections and preamble_sections[0][0] is None else ''
    geo_sections = [s for s in preamble_sections if s[0] is not None]

    lead_lines = [l for l in preamble.splitlines()
                  if not l.startswith('Subject:') and l.strip() != 'Hi team,']
    parts = [f'<p class="lead">{_md(chr(10).join(lead_lines))}</p>']

    for geo_heading, geo_body in geo_sections:
        cards = _split_sections(geo_body, _CARD_HEAD)
        card_html = []
        for card_heading, card_body in cards:
            if card_heading is None:
                stray = card_body.strip()
                if stray:
                    card_html.append(f'<p class="empty-geo">{_md(stray)}</p>')
            else:
                card_html.append(_render_card(card_heading, card_body))
        parts.append(f'<section class="geo"><h2 class="geo-head">{geo_heading}</h2>'
                     f'{"".join(card_html)}</section>')
    return ''.join(parts)


def _nav(current, available):
    """available: the set of report keys whose page actually exists on disk (or is being written
    this call) -- nav only links pages that exist, so a partial run (e.g. only loss-risk, before
    slip/competitive have ever been rendered) never points at a 404."""
    items = [f'<a class="tab{" tab--active" if current is None else ""}" href="index.html">Overview</a>']
    for key in ('slip', 'loss', 'competitive'):
        if key in available:
            cls = 'tab tab--active' if current == key else 'tab'
            items.append(f'<a class="{cls}" href="{_PAGES[key]}">{_TITLES[key]}</a>')
    return '<nav class="tabs">' + ''.join(items) + '</nav>'


def _masthead(current, available, dateline):
    return (f'<header class="masthead">'
            f'<div class="eyebrow"><span>Tricentis GTM · Confidential</span><span>{dateline}</span></div>'
            f'<h1 class="wordmark">The Risk Brief</h1>'
            f'{_nav(current, available)}'
            f'</header>')


def _find_oids_by_report(reports):
    found = {}
    for name, md in reports.items():
        for m in _OID_HEADING.finditer(md):
            found.setdefault(m.group(2), set()).add(name)
    return found


def _inject_cross_links(md, this_report, oid_reports):
    def repl(m):
        prefix, oid, suffix = m.group(1), m.group(2), m.group(3)
        heading_line = prefix + oid + suffix
        anchor = f'<a id="{oid}"></a>'
        others = sorted(r for r in oid_reports.get(oid, []) if r != this_report)
        if not others:
            return heading_line + '\n' + anchor
        links = ' · '.join(f'<a href="{_PAGES[r]}#{oid}">{_TITLES[r]}</a>' for r in others)
        return heading_line + '\n' + anchor + f'\n\n<div class="cross-link">Also flagged in: {links}</div>'
    return _OID_HEADING.sub(repl, md)


def _headline(md):
    for line in md.splitlines():
        if line.startswith('Subject:'):
            return line[len('Subject:'):].strip()
    return ''


def _dominant_severity(md):
    counts = {'strong': 0, 'moderate': 0, 'weak': 0, 'neutral': 0}
    for heading, body in _split_sections(md, _CARD_HEAD):
        if heading is not None:
            counts[_severity_class(heading + body)] += 1
    for sev in ('strong', 'moderate', 'weak'):
        if counts[sev]:
            return sev
    return 'neutral'


_SEV_RANK = {'strong': 0, 'moderate': 1, 'weak': 2, 'neutral': 3}
_SEV_LABEL = {'strong': 'Strong', 'moderate': 'Moderate', 'weak': 'Weak', 'neutral': ''}


def _top_risk_deals(reports, limit=8):
    """Flatten every card across the reports being rendered this call into one list, ranked
    severity first then $ NACV desc -- this is the overview page's "biggest risks" list, so an
    exec sees the largest/most-confirmed threats across slip/loss/competitive without clicking in."""
    deals = []
    for name, md in reports.items():
        for heading, body in _split_sections(md, _CARD_HEAD):
            if heading is None:
                continue
            m = _CARD_META.match(heading)
            if not m:
                continue
            deals.append({
                'report': name,
                'oid': m.group('oid'),
                'account': m.group('name'),
                'amount': int(m.group('amount').replace(',', '')),
                'amount_str': m.group('amount'),
                'severity': _severity_class(heading + body),
            })
    deals.sort(key=lambda d: (_SEV_RANK[d['severity']], -d['amount']))
    return deals[:limit]


_CSS = """
:root{
  --ink:#1C1A17; --paper:#FAF8F4; --surface:#FFFFFF; --rule:#E3DDD0;
  --strong:#B23A2E; --moderate:#A6791F; --weak:#6B7280; --neutral:#8B8578; --link:#23405C;
}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);
     font:16px/1.6 "IBM Plex Sans",-apple-system,Arial,sans-serif;-webkit-font-smoothing:antialiased}
.mono{font-family:"IBM Plex Mono",Consolas,monospace}
a{color:var(--link)}
a:focus-visible,summary:focus-visible,details:focus-visible{outline:2px solid var(--link);outline-offset:2px}
@media (prefers-reduced-motion:no-preference){
  a,.tab,.ledger-row,summary{transition:color .15s ease,border-color .15s ease,background-color .15s ease}
}

.masthead{max-width:900px;margin:0 auto;padding:1.75em 1.5em 0}
.eyebrow{display:flex;justify-content:space-between;font-family:"IBM Plex Mono",monospace;
         font-size:.72em;letter-spacing:.08em;text-transform:uppercase;color:var(--weak)}
.wordmark{font-family:"Fraunces",Georgia,serif;font-style:italic;font-weight:500;
          font-size:clamp(2.1em,5vw,3em);margin:.15em 0 .5em;letter-spacing:-.01em}
.tabs{display:flex;gap:1.75em;border-bottom:1px solid var(--rule);padding-bottom:0}
.tab{font-family:"IBM Plex Mono",monospace;font-size:.78em;letter-spacing:.06em;text-transform:uppercase;
     text-decoration:none;color:var(--ink);padding-bottom:.85em;border-bottom:2px solid transparent}
.tab:hover{color:var(--link)}
.tab--active{color:var(--link);border-bottom-color:var(--link)}

main{max-width:900px;margin:0 auto;padding:2em 1.5em 4em}

/* Index ledger */
.ledger-row{display:flex;align-items:center;gap:1.5em;text-decoration:none;color:var(--ink);
            padding:1.6em 1.75em;background:var(--surface);border:1px solid var(--rule);
            border-left:6px solid var(--rule);margin-bottom:1em}
.ledger-row:hover{border-left-color:var(--link)}
.ledger-row--strong{border-left-color:var(--strong)}
.ledger-row--moderate{border-left-color:var(--moderate)}
.ledger-row--weak{border-left-color:var(--weak)}
.ledger-main{flex:1;min-width:0}
.ledger-label{font-family:"IBM Plex Mono",monospace;font-size:.75em;letter-spacing:.08em;
              text-transform:uppercase;color:var(--weak);margin:0 0 .3em}
.ledger-figure{font-family:"Fraunces",Georgia,serif;font-size:2em;font-weight:500;margin:0;line-height:1.1}
.ledger-figure .count{font-family:"IBM Plex Mono",monospace;font-size:.4em;font-weight:400;
                       color:var(--weak);margin-left:.5em;letter-spacing:0}
.ledger-caption{font-size:.85em;color:var(--weak);margin:.4em 0 0}
.ledger-arrow{font-size:1.6em;color:var(--rule);flex-shrink:0}
.ledger-row:hover .ledger-arrow{color:var(--link)}

/* Overview: top-risk list */
.top-risk{margin-top:2.5em}
.top-risk-head{font-family:"IBM Plex Mono",monospace;font-size:.8em;letter-spacing:.08em;
               text-transform:uppercase;color:var(--weak);border-bottom:1px solid var(--rule);
               padding-bottom:.6em;margin-bottom:0}
.risk-row{display:flex;align-items:center;gap:1em;text-decoration:none;color:var(--ink);
          padding:.85em 0;border-bottom:1px solid var(--rule)}
.risk-row:hover .risk-account{color:var(--link)}
.risk-rank{font-family:"IBM Plex Mono",monospace;color:var(--weak);font-size:.85em;width:1.6em;flex-shrink:0}
.risk-sev{width:9px;height:9px;border-radius:50%;flex-shrink:0;background:var(--neutral)}
.risk-sev--strong{background:var(--strong)} .risk-sev--moderate{background:var(--moderate)}
.risk-sev--weak{background:var(--weak)}
.risk-account{flex:1;min-width:0;font-family:"Fraunces",Georgia,serif;font-size:1.05em}
.risk-report{font-family:"IBM Plex Mono",monospace;font-size:.72em;letter-spacing:.05em;
             text-transform:uppercase;color:var(--weak);flex-shrink:0}
.risk-amount{font-family:"IBM Plex Mono",monospace;font-weight:600;flex-shrink:0;min-width:5.5em;text-align:right}

/* Report pages */
.lead{font-size:1.05em;color:#3a372f;max-width:62ch}
.geo{margin-top:2.5em}
.geo-head{font-family:"IBM Plex Mono",monospace;font-size:.8em;letter-spacing:.08em;text-transform:uppercase;
          color:var(--weak);border-bottom:1px solid var(--rule);padding-bottom:.6em;margin-bottom:0}
.empty-geo{font-style:italic;color:var(--weak);font-size:.92em;padding:.9em 0;margin:0}

.card{border-bottom:1px solid var(--rule);border-left:5px solid var(--neutral)}
.card--strong{border-left-color:var(--strong)}
.card--moderate{border-left-color:var(--moderate)}
.card--weak{border-left-color:var(--weak)}
.card summary{list-style:none;cursor:pointer;display:flex;align-items:baseline;gap:1em;
              padding:1.1em 1em 1.1em 1.2em}
.card summary::-webkit-details-marker{display:none}
.card summary::before{content:"+";font-family:"IBM Plex Mono",monospace;color:var(--weak);width:1em}
.card[open] summary::before{content:"–"}
.card summary:hover{background:rgba(35,64,92,.04)}
.card-num{font-family:"IBM Plex Mono",monospace;color:var(--weak);font-size:.85em;width:1.6em;flex-shrink:0}
.card-name{font-family:"Fraunces",Georgia,serif;font-size:1.15em;flex:1;min-width:0}
.card-oid{display:block;font-size:.68em;color:var(--weak);letter-spacing:.02em;margin-top:.15em}
.card-amount{font-family:"IBM Plex Mono",monospace;font-weight:600;flex-shrink:0}
.card-body{padding:0 1.2em 1.4em 3.8em;font-size:.95em}
.card-body p{margin:.5em 0}
.card-body ul,.card-body ol{margin:.4em 0;padding-left:1.2em}
.card-body blockquote{border-left:3px solid var(--rule);margin:.6em 0;padding:.1em 1em;color:#4a4638}
.card-body code{font-family:"IBM Plex Mono",monospace;background:#f0ede4;padding:1px 4px;font-size:.9em}
.card-body table{border-collapse:collapse;margin:.6em 0;font-size:.92em}
.card-body th,.card-body td{border:1px solid var(--rule);padding:4px 10px;text-align:left}
.cross-link{font-size:.82em;color:var(--weak);margin:.2em 0 .8em}

@media (max-width:600px){
  .wordmark{font-size:1.7em}
  .ledger-row{padding:1.2em 1.1em;gap:1em}
  .ledger-figure{font-size:1.5em}
  .card-body{padding-left:1.2em}
}
"""

_PAGE_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,wght@0,500;1,500&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>{css}</style></head>
<body>{masthead}<main>{body}</main></body></html>"""


def render_dashboard(reports, out_root=None):
    """reports: dict like {'slip': slip_markdown, 'loss': loss_markdown, 'competitive': competitive_markdown}
    (any subset of the three keys). Writes output/reports/dashboard/{index,slip,loss,competitive}.html
    and returns their paths, keyed the same plus 'index'."""
    out = (Path(out_root) if out_root else Path(OUTPUT)) / "reports" / "dashboard"
    out.mkdir(parents=True, exist_ok=True)
    oid_reports = _find_oids_by_report(reports)
    dateline = dt.date.today().strftime('%b %d, %Y')

    available = set(reports.keys()) | {k for k, url in _PAGES.items() if (out / url).exists()}

    written = {}
    for name, md in reports.items():
        enriched = _inject_cross_links(md, name, oid_reports)
        body = _render_report_main(enriched)
        page = _PAGE_TEMPLATE.format(
            title=f"{_TITLES[name]} — The Risk Brief", css=_CSS,
            masthead=_masthead(name, available, dateline), body=body)
        p = out / _PAGES[name]
        p.write_text(page, encoding='utf-8')
        written[name] = p

    rows = []
    for k in ('slip', 'loss', 'competitive'):
        if k not in available:
            continue
        headline = _headline(reports[k]) if k in reports else '(from a previous run)'
        amount_m = _MONEY.search(headline)
        count_m = _DEALCOUNT.search(headline)
        amount = amount_m.group(0) if amount_m else '—'
        count = count_m.group(1) if count_m else '—'
        sev = _dominant_severity(reports[k]) if k in reports else 'neutral'
        dw = 'deal' if count == '1' else 'deals'
        rows.append(
            f'<a class="ledger-row ledger-row--{sev}" href="{_PAGES[k]}">'
            f'<div class="ledger-main">'
            f'<p class="ledger-label">{_TITLES[k]}</p>'
            f'<p class="ledger-figure">{amount}<span class="count">{count} {dw}</span></p>'
            f'<p class="ledger-caption">{headline}</p>'
            f'</div><span class="ledger-arrow">→</span></a>'
        )
    top_deals = _top_risk_deals(reports, limit=8)
    risk_rows = ''.join(
        f'<a class="risk-row" href="{_PAGES[d["report"]]}#{d["oid"]}">'
        f'<span class="risk-rank">{i}</span>'
        f'<span class="risk-sev risk-sev--{d["severity"]}" title="{_SEV_LABEL[d["severity"]]}"></span>'
        f'<span class="risk-account">{d["account"]}</span>'
        f'<span class="risk-report">{_TITLES[d["report"]]}</span>'
        f'<span class="risk-amount">${d["amount_str"]}</span></a>'
        for i, d in enumerate(top_deals, 1)
    )
    top_risk_section = (
        f'<section class="top-risk"><h2 class="top-risk-head">Biggest risks this quarter</h2>'
        f'{risk_rows}</section>' if risk_rows else ''
    )
    index_body = ('<p class="lead">Pipeline exposure across slip, loss, and competitive risk — '
                  'click a line to open the full brief.</p>' + ''.join(rows) + top_risk_section)
    index_html = _PAGE_TEMPLATE.format(
        title="The Risk Brief — GTM Overview", css=_CSS,
        masthead=_masthead(None, available, dateline), body=index_body)
    idx = out / "index.html"
    idx.write_text(index_html, encoding='utf-8')
    written['index'] = idx
    return written
