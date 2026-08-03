"""One self-contained HTML brief for the Monday reporting cycle: the dashboard visuals and all
three risk reports in a single file (images inlined as data URIs), so it can be emailed or dropped
in Slack without the dashboard's JSON feeds or any server.

Reuses render_dashboard's card/section rendering and stylesheet -- this module only adds the
wrapper (cover figures, dashboard section, per-report sections) around that same markup."""
import datetime as dt
from pathlib import Path

from config import OUTPUT
from capture_dashboard import PAGE_TITLES, data_uri
from render_dashboard import (_CSS, _TITLES, _TAGLINES, _dominant_severity, _headline,
                              _render_report_main, _top_risk_deals, _MONEY, _DEALCOUNT, _SEV_LABEL)

# latest/<stem>.md for each report key. slip publishes two scrutiny levels; the strict one is the
# brief's slip section and the broad one rides along as an extra section.
REPORT_FILES = {
    'slip': ('slip', 'slip_strict'),
    'loss': ('loss', 'loss'),
    'competitive': ('competitive', 'competitive_risk'),
}

_EXTRA_CSS = """
.brief-section{margin-top:3.5em}
.brief-section-head{font-family:"Fraunces",Georgia,serif;font-style:italic;font-size:1.8em;
                    margin:0 0 .2em}
.brief-section-tag{font-size:.95em;color:var(--weak);margin:0 0 1.2em}
.toc{margin:2em 0 0;padding:0;list-style:none}
.toc a{font-family:"IBM Plex Mono",monospace;font-size:.85em;letter-spacing:.04em;
       text-transform:uppercase;text-decoration:none}
.toc li{padding:.45em 0;border-bottom:1px solid var(--rule)}
.figure{margin:2em 0}
.figure img{width:100%;border:1px solid var(--rule);background:var(--surface)}
.figure figcaption{font-family:"IBM Plex Mono",monospace;font-size:.72em;letter-spacing:.08em;
                   text-transform:uppercase;color:var(--weak);margin-top:.6em}
.missing{font-style:italic;color:var(--weak)}
"""

_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,wght@0,500;1,500&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>{css}</style></head>
<body><header class="masthead">
<div class="eyebrow"><span>Tricentis GTM · Confidential</span><span>{dateline}</span></div>
<h1 class="wordmark">The Weekly Risk Brief</h1></header>
<main>{body}</main></body></html>"""


def load_reports(out_root=None):
    """{key: markdown} for every risk report that has a latest/ file on disk. Missing reports are
    simply absent -- the brief renders what ran."""
    root = (Path(out_root) if out_root else Path(OUTPUT)) / 'reports'
    reports = {}
    for key, (folder, stem) in REPORT_FILES.items():
        p = root / folder / 'latest' / f'{stem}.md'
        if p.exists():
            reports[key] = p.read_text(encoding='utf-8')
    return reports


def _ledger(reports):
    rows = []
    for key in ('slip', 'loss', 'competitive'):
        if key not in reports:
            continue
        headline = _headline(reports[key])
        amount = (_MONEY.search(headline).group(0) if _MONEY.search(headline) else '—')
        count_m = _DEALCOUNT.search(headline)
        count = count_m.group(1) if count_m else '—'
        sev = _dominant_severity(reports[key])
        rows.append(
            f'<a class="ledger-row ledger-row--{sev}" href="#{key}">'
            f'<div class="ledger-main"><p class="ledger-label">{_TITLES[key]}</p>'
            f'<p class="ledger-figure">{amount}'
            f'<span class="count">{count} {"deal" if count == "1" else "deals"}</span></p>'
            f'<p class="ledger-caption">{headline}</p></div>'
            f'<span class="ledger-arrow">→</span></a>')
    return ''.join(rows)


def _top_risks(reports):
    deals = _top_risk_deals(reports, limit=10)
    if not deals:
        return ''
    rows = ''.join(
        f'<a class="risk-row" href="#{d["report"]}">'
        f'<span class="risk-rank">{i}</span>'
        f'<span class="risk-sev risk-sev--{d["severity"]}" title="{_SEV_LABEL[d["severity"]]}"></span>'
        f'<span class="risk-account">{d["account"]}</span>'
        f'<span class="risk-report">{_TITLES[d["report"]]}</span>'
        f'<span class="risk-amount">${d["amount_str"]}</span></a>'
        for i, d in enumerate(deals, 1))
    return (f'<section class="top-risk"><h2 class="top-risk-head">Biggest risks this quarter</h2>'
            f'{rows}</section>')


def _dashboard_section(shots):
    if not shots:
        return ('<section class="brief-section" id="dashboard">'
                '<h2 class="brief-section-head">The dashboard</h2>'
                '<p class="missing">Dashboard visuals unavailable for this run — '
                'open dashboard/index.html over http:// for the live version.</p></section>')
    figures = ''.join(
        f'<figure class="figure"><img alt="{PAGE_TITLES.get(name, name)} dashboard" '
        f'src="{data_uri(path)}"><figcaption>{PAGE_TITLES.get(name, name)}</figcaption></figure>'
        for name, path in shots.items())
    return ('<section class="brief-section" id="dashboard">'
            '<h2 class="brief-section-head">The dashboard</h2>'
            '<p class="brief-section-tag">Coverage, pipe balance, pipe create, deal scoring and '
            'call sentiment as of this run.</p>'
            f'{figures}</section>')


def render_weekly_brief(reports, shots=None, out_root=None, date=None):
    """Write output/reports/weekly/{latest/gtm_weekly_brief.html, archive/<date>/...} from the
    already-assembled report markdown plus dashboard screenshots. Returns both paths."""
    shots = shots or {}
    date = date or dt.date.today().strftime('%Y-%m-%d')

    sections = [_dashboard_section(shots)]
    for key in ('slip', 'loss', 'competitive'):
        if key not in reports:
            continue
        body = _render_report_main(reports[key])
        sections.append(f'<section class="brief-section" id="{key}">'
                        f'<h2 class="brief-section-head">{_TITLES[key]}</h2>'
                        f'<p class="brief-section-tag">{_TAGLINES[key]}</p>{body}</section>')

    toc = ''.join(f'<li><a href="#{k}">{t}</a></li>'
                  for k, t in [('dashboard', 'The dashboard')]
                  + [(k, _TITLES[k]) for k in ('slip', 'loss', 'competitive') if k in reports])
    body = ('<p class="lead">One brief for the week: the GTM dashboard and every risk report, '
            'self-contained — no server, no data feeds.</p>'
            + _ledger(reports) + _top_risks(reports) + f'<ul class="toc">{toc}</ul>'
            + ''.join(sections))
    html = _TEMPLATE.format(title=f'The Weekly Risk Brief — {date}', css=_CSS + _EXTRA_CSS,
                            dateline=dt.datetime.strptime(date, '%Y-%m-%d').strftime('%b %d, %Y'),
                            body=body)

    root = (Path(out_root) if out_root else Path(OUTPUT)) / 'reports' / 'weekly'
    latest, arch = root / 'latest', root / 'archive' / date
    latest.mkdir(parents=True, exist_ok=True)
    arch.mkdir(parents=True, exist_ok=True)
    p_latest = latest / 'gtm_weekly_brief.html'
    p_arch = arch / f'gtm_weekly_brief_{date}.html'
    p_latest.write_text(html, encoding='utf-8')
    p_arch.write_text(html, encoding='utf-8')
    return {'latest': p_latest, 'archive': p_arch, 'date': date}


if __name__ == '__main__':
    from capture_dashboard import capture_dashboard
    print(render_weekly_brief(load_reports(), capture_dashboard()))
