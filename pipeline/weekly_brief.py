"""One self-contained HTML brief for the Monday reporting cycle: the dashboard visuals and the
combined risk report's summary in a single file (images inlined as data URIs), so it can be
emailed or dropped in Slack without the dashboard's JSON feeds or any server.

The risk section reads output/data/risk/{risk_candidates,risk_judgments}.json directly (via
render_risk_report.build_view_model) for its KPIs and flagged-deal ledger, rather than
regex-scraping markdown -- there is no markdown anymore, gtm-risk-report writes JSON and a
single HTML report. The brief links that report rather than re-embedding its interactive drawer
(a nested <iframe srcdoc> is fragile in mail clients).

_CSS is the shared Risk Brief stylesheet (formerly render_dashboard's); this module adds the
wrapper (cover figures, dashboard section, risk section) around that same look."""
import datetime as dt
from pathlib import Path

from config import OUTPUT
from capture_dashboard import PAGE_TITLES, data_uri
from render_risk_report import load_judgments, load_candidates, build_view_model

_SEV_LABEL = {'strong': 'Strong', 'moderate': 'Moderate', 'weak': 'Weak'}
_BADGE_ORDER = ('loss', 'slip', 'competitive')
_BADGE_LABEL = {'loss': 'Loss', 'slip': 'Slip', 'competitive': 'Competitive'}


def _fmt_usd(n):
    return f"${round(n or 0):,}"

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
