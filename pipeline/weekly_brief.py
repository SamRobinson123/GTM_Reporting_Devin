"""One self-contained HTML brief for the Monday reporting cycle: the dashboard visuals and the
combined risk report's summary in a single file (images inlined as data URIs), so it can be
emailed or dropped in Slack without the dashboard's JSON feeds or any server.

The risk section reads output/data/risk/{risk_candidates,risk_judgments}.json directly (via
render_risk_report.build_view_model) for its KPIs and flagged-deal ledger, rather than
regex-scraping markdown -- there is no markdown anymore, gtm-risk-report writes JSON and a
single HTML report. The brief links that report rather than re-embedding its interactive drawer
(a nested <iframe srcdoc> is fragile in mail clients).

Reuses render_dashboard's stylesheet -- this module only adds the wrapper (cover figures,
dashboard section, risk section) around that same look."""
import datetime as dt
from pathlib import Path

from config import OUTPUT
from capture_dashboard import PAGE_TITLES, data_uri
from render_dashboard import _CSS
from render_risk_report import load_judgments, load_candidates, build_view_model

_SEV_LABEL = {'strong': 'Strong', 'moderate': 'Moderate', 'weak': 'Weak'}
_BADGE_ORDER = ('loss', 'slip', 'competitive')
_BADGE_LABEL = {'loss': 'Loss', 'slip': 'Slip', 'competitive': 'Competitive'}


def _fmt_usd(n):
    return f"${round(n or 0):,}"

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
    """Returns {'risk': <view model>} if the risk judgments + candidates JSON exist on disk on
    this run, else {}. Kept as a dict (rather than a single value) so brief() and its caller
    (weekly.py) can check truthiness the same way the old three-report version did."""
    try:
        judgments = load_judgments(out_root=out_root)
        candidates = load_candidates(out_root=out_root)
    except FileNotFoundError:
        return {}
    return {'risk': build_view_model(judgments, candidates)}


def _deal_severity(deal):
    """Worst (highest) severity across a deal's flagged badges, for ledger/ranking color. Slip
    carries no severity of its own -- treated as 'moderate' for ranking purposes only."""
    order = {'strong': 0, 'moderate': 1, 'weak': 2}
    sevs = []
    for badge in deal['badges']:
        v = deal['verdicts'].get(badge, {})
        sevs.append(v.get('severity', 'moderate'))
    return min(sevs, key=lambda s: order.get(s, 1)) if sevs else 'moderate'


def _ledger(view):
    if not view:
        return ''
    k = view['kpis']
    sev = 'strong' if k['by_badge']['loss'] else ('moderate' if k['multi_risk'] else 'weak')
    headline = (f"{k['deals_flagged']} deal{'s' if k['deals_flagged'] != 1 else ''} flagged "
                f"({_fmt_usd(k['nacv_flagged'])} of {_fmt_usd(k['nacv_total'])} open)")
    return (f'<a class="ledger-row ledger-row--{sev}" href="#risk">'
            f'<div class="ledger-main"><p class="ledger-label">Risk report</p>'
            f'<p class="ledger-figure">{_fmt_usd(k["nacv_flagged"])}'
            f'<span class="count">{k["deals_flagged"]} deals</span></p>'
            f'<p class="ledger-caption">{headline}</p></div>'
            f'<span class="ledger-arrow">→</span></a>')


def _top_risks(view, limit=10):
    if not view:
        return ''
    deals = sorted(view['deals'], key=lambda d: (_deal_severity(d) != 'strong', -d['nacv']))[:limit]
    if not deals:
        return ''
    rows = ''.join(
        f'<a class="risk-row" href="#risk">'
        f'<span class="risk-rank">{i}</span>'
        f'<span class="risk-sev risk-sev--{_deal_severity(d)}" '
        f'title="{_SEV_LABEL.get(_deal_severity(d), "")}"></span>'
        f'<span class="risk-account">{d["account_name"]}</span>'
        f'<span class="risk-report">{"/".join(_BADGE_LABEL[b] for b in d["badges"])}</span>'
        f'<span class="risk-amount">{_fmt_usd(d["nacv"])}</span></a>'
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


def _risk_section(view, risk_report_href):
    if not view:
        return ('<section class="brief-section" id="risk">'
                '<h2 class="brief-section-head">Risk report</h2>'
                '<p class="missing">Risk report unavailable for this run — '
                'run the gtm-risk-report skill.</p></section>')
    k = view['kpis']
    by_badge = ''.join(f'<li>{_BADGE_LABEL[b]} — {k["by_badge"][b]}</li>' for b in _BADGE_ORDER)
    return (
        '<section class="brief-section" id="risk">'
        '<h2 class="brief-section-head">Risk report</h2>'
        '<p class="brief-section-tag">Every open deal flagged for slip, loss, or competitive '
        'risk this quarter.</p>'
        f'<p>{k["deals_flagged"]} of {k["candidates_total"]} open deals flagged — '
        f'{_fmt_usd(k["nacv_flagged"])} of {_fmt_usd(k["nacv_total"])} open NACV. '
        f'{k["multi_risk"]} deal(s) flagged on 2+ fronts.</p>'
        f'<ul>{by_badge}</ul>'
        f'<p><a href="{risk_report_href}">Open the full interactive risk report →</a></p>'
        '</section>')


def render_weekly_brief(reports, shots=None, out_root=None, date=None):
    """Write output/reports/weekly/{latest/gtm_weekly_brief.html, archive/<date>/...} from the
    risk report's view model (reports={'risk': <view model>}, see load_reports) plus dashboard
    screenshots. Returns both paths."""
    shots = shots or {}
    date = date or dt.date.today().strftime('%Y-%m-%d')
    view = reports.get('risk')

    sections = [_dashboard_section(shots), _risk_section(view, '../../risk/latest/risk_report.html')]

    toc = ''.join(f'<li><a href="#{k}">{t}</a></li>'
                  for k, t in [('dashboard', 'The dashboard'), ('risk', 'Risk report')])
    body = ('<p class="lead">One brief for the week: the GTM dashboard and the combined risk '
            'report, self-contained — no server, no data feeds.</p>'
            + _ledger(view) + _top_risks(view) + f'<ul class="toc">{toc}</ul>'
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
