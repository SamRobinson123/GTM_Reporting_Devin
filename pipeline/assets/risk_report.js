/* ===== lifted helpers (verbatim from dashboard/index.html, copied not imported: not modules) ===== */
const escapeHtml = s => String(s).replace(/[&<>"']/g, c => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' }[c]));
const escapeRegExp = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const fmtUSD = n => {
  if (n == null || Number.isNaN(n)) return '—';
  const sign = n < 0 ? '-' : '';
  return sign + '$' + Math.round(Math.abs(n)).toLocaleString('en-US');
};
const fmtDate = s => {
  if (!s) return '—';
  const d = new Date(s);
  if (isNaN(d)) return '—';
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
};
const GEO_ORDER = ['AMS', 'EMEA', 'APAC', 'Public Sector', 'Unassigned'];

const treeCollapsed = { balance: {} };
function isTreeCollapsed(store, key, defaultCollapsed) {
  const v = treeCollapsed[store][key];
  return v === undefined ? defaultCollapsed : v;
}
function treeToggle(store, key, defaultCollapsed) { treeCollapsed[store][key] = !isTreeCollapsed(store, key, defaultCollapsed); }
function wireTreeToggle(containerId, store, onRerender) {
  document.querySelector(containerId).addEventListener('click', e => {
    const tr = e.target.closest('tr[data-toggle-key]');
    if (!tr) return;
    treeToggle(store, tr.dataset.toggleKey, tr.dataset.toggleDefault === 'true');
    onRerender();
  });
}

function treeBody(nodes, store, cells) {
  const geos = GEO_ORDER.filter(g => nodes.some(r => r.Geo === g && r.Region == null));
  const totalsRow = nodes.find(r => r.Geo === 'All');

  let body = '';
  geos.forEach(geo => {
    const geoRow = nodes.find(r => r.Geo === geo && r.Region == null);
    if (!geoRow) return;
    const regions = [...new Set(nodes.filter(r => r.Geo === geo && r.Region != null && r.Territory == null).map(r => r.Region))].sort();
    const geoKey = `G::${geo}`, geoCollapsed = isTreeCollapsed(store, geoKey, false);
    body += `<tr class="row-geo ${geoCollapsed ? 'is-collapsed' : ''}" data-toggle-key="${geoKey}" data-toggle-default="false">
      <td><span class="row-chev">▾</span>${geo}${regions.length ? `<span class="row-meta">${regions.length} region${regions.length === 1 ? '' : 's'}</span>` : ''}</td>
      ${cells(geoRow)}
    </tr>`;
    if (!geoCollapsed) {
      regions.forEach(region => {
        const regionRow = nodes.find(r => r.Geo === geo && r.Region === region && r.Territory == null);
        if (!regionRow) return;
        const territories = [...new Set(nodes.filter(r => r.Geo === geo && r.Region === region && r.Territory != null).map(r => r.Territory))].sort();
        const regionKey = `R::${geo}::${region}`, regionCollapsed = isTreeCollapsed(store, regionKey, true);
        body += `<tr class="row-region ${regionCollapsed ? 'is-collapsed' : ''}" data-toggle-key="${regionKey}" data-toggle-default="true">
          <td><span class="row-chev">▾</span>${region}${territories.length ? `<span class="row-meta">${territories.length} territor${territories.length === 1 ? 'y' : 'ies'}</span>` : ''}</td>
          ${cells(regionRow)}
        </tr>`;
        if (!regionCollapsed) {
          territories.forEach(territory => {
            const tRow = nodes.find(r => r.Geo === geo && r.Region === region && r.Territory === territory);
            if (!tRow) return;
            body += `<tr class="row-territory"><td>${territory}</td>${cells(tRow)}</tr>`;
          });
        }
      });
    }
  });

  return body + (totalsRow ? `<tr class="totals"><td>All</td>${cells(totalsRow)}</tr>` : '');
}

function pivotByGrain(rows, tagKey) {
  const key = r => `${r.Geo}|${r.Region ?? ''}|${r.Territory ?? ''}`;
  const map = new Map();
  rows.forEach(r => {
    const k = key(r);
    if (!map.has(k)) map.set(k, { Geo: r.Geo, Region: r.Region, Territory: r.Territory });
    map.get(k)[r[tagKey]] = r;
  });
  return [...map.values()];
}

/* ===== risk report ===== */
const DATA = JSON.parse(document.getElementById('risk-data').textContent);
const { deals, kpis, timepoints } = DATA;

let filterState = { badge: 'all', slipExplicitOnly: false };

function $(sel) { return document.querySelector(sel); }
function $$(sel, root) { return [...(root || document).querySelectorAll(sel)]; }

function filteredDeals() {
  return deals.filter(d => {
    if (filterState.badge === 'all') return true;
    if (!d.badges.includes(filterState.badge)) return false;
    if (filterState.badge === 'slip' && filterState.slipExplicitOnly) {
      return d.verdicts.slip && d.verdicts.slip.kind === 'explicit';
    }
    return true;
  });
}

function renderKpis() {
  const byBadge = kpis.by_badge;
  $('#kpi-strip').innerHTML = `
    <div class="kpi-row">
      <div class="kpi-card"><div class="k">Deals flagged</div><div class="v">${kpis.deals_flagged}</div><div class="sub">of ${kpis.candidates_total} open this quarter</div></div>
      <div class="kpi-card"><div class="k">NACV flagged</div><div class="v">${fmtUSD(kpis.nacv_flagged)}</div><div class="sub">of ${fmtUSD(kpis.nacv_total)} open</div></div>
      <div class="kpi-card">
        <div class="k">By risk type</div>
        <div class="v" style="font-size:13px; font-weight:500; display:flex; flex-direction:column; gap:4px; margin-top:2px;">
          <span class="dot-count"><span class="sev" style="background:var(--bad)"></span>Loss — ${byBadge.loss}</span>
          <span class="dot-count"><span class="sev" style="background:var(--slip)"></span>Slip — ${byBadge.slip}</span>
          <span class="dot-count"><span class="sev" style="background:var(--warn)"></span>Competitive — ${byBadge.competitive}</span>
        </div>
      </div>
      <div class="kpi-card"><div class="k">Multi-risk deals</div><div class="v">${kpis.multi_risk}</div><div class="sub">flagged on 2+ fronts</div></div>
    </div>`;
}

function renderFilters() {
  const byBadge = kpis.by_badge;
  const pills = [
    { key: 'all', label: 'All', n: kpis.deals_flagged },
    { key: 'loss', label: 'Loss', n: byBadge.loss },
    { key: 'slip', label: 'Slip', n: byBadge.slip },
    { key: 'competitive', label: 'Competitive', n: byBadge.competitive },
  ];
  $('#filters').innerHTML = pills.map(p =>
    `<button class="pill ${filterState.badge === p.key ? 'active' : ''}" data-badge="${p.key}">${p.label} <span class="n">${p.n}</span></button>`
  ).join('') + (filterState.badge === 'slip'
    ? `<button class="pill ${filterState.slipExplicitOnly ? 'active' : ''}" data-slip-explicit="1">Explicit only</button>`
    : '');
  $$('#filters button').forEach(btn => btn.addEventListener('click', () => {
    if (btn.dataset.slipExplicit) {
      filterState.slipExplicitOnly = !filterState.slipExplicitOnly;
    } else {
      filterState.badge = btn.dataset.badge;
      filterState.slipExplicitOnly = false;
    }
    renderAll();
  }));
}

function badgeSpans(deal) {
  return deal.badges.map(b => `<span class="badge ${b}">${b.charAt(0).toUpperCase() + b.slice(1)}</span>`).join('');
}

function renderGeoBlocks() {
  const rows = filteredDeals();
  const geos = [...GEO_ORDER, ...([...new Set(rows.map(d => d.geo))].filter(g => !GEO_ORDER.includes(g)))];
  const html = geos.map(geo => {
    const geoRows = rows.filter(d => d.geo === geo).sort((a, b) => b.nacv - a.nacv);
    if (!geoRows.length) return '';
    const total = geoRows.reduce((s, d) => s + (d.nacv || 0), 0);
    return `<div class="geo-block">
      <div class="geo-head">${geo} — ${geoRows.length} deal${geoRows.length === 1 ? '' : 's'} · ${fmtUSD(total)}</div>
      <table class="detail">
        <thead><tr><th style="width:34%">Account</th><th style="width:28%">Risks</th><th>AE</th><th style="text-align:right">NACV</th></tr></thead>
        <tbody>${geoRows.map(d => `
          <tr data-oid="${d.opportunity_id}">
            <td class="account">${escapeHtml(d.account_name)}<span class="oid">${escapeHtml(d.opportunity_id)}</span></td>
            <td class="risks">${badgeSpans(d)}</td>
            <td>${escapeHtml(d.account_executive || '—')}</td>
            <td class="amount">${fmtUSD(d.nacv)}</td>
          </tr>`).join('')}</tbody>
      </table>
    </div>`;
  }).join('');
  $('#geo-blocks').innerHTML = html || '<div class="empty-state">No deals match this filter.</div>';
  $$('#geo-blocks tr[data-oid]').forEach(tr => tr.addEventListener('click', () => openDrawer(tr.dataset.oid)));
}

const BADGE_LABELS = { slip: 'Slip', loss: 'Loss', competitive: 'Competitive' };

function drawerHtml(deal) {
  const meta = deal;
  const riskBlocks = deal.badges.map(badge => {
    const v = deal.verdicts[badge] || {};
    const evidence = deal.evidence.filter(e => e.badge === badge);
    return `<div class="risk-block">
      <div class="risk-block-head"><span class="badge ${badge}">${BADGE_LABELS[badge]}</span><span class="verdict">${escapeHtml(v.verdict || '')}</span></div>
      ${evidence.map(e => {
        const dateline = e.source === 'call'
          ? `Call · ${fmtDate(e.date)}${e.speaker ? ` · ${escapeHtml(e.speaker)}${e.role ? ` (${escapeHtml(e.role)})` : ''}` : ''}`
          : `Note · ${fmtDate(e.date)} · ${escapeHtml(e.field_label || e.field)}${e.author ? ` (${escapeHtml(e.author)})` : ''}`;
        const link = e.clari_url ? `<br><a class="clari-link" href="${escapeHtml(e.clari_url)}" target="_blank" rel="noopener">View call →</a>` : '';
        return `<div class="call-summary"><span class="idx">${dateline}</span>${e.context_html}${link}</div>`;
      }).join('')}
    </div>`;
  }).join('');

  return `
    <button class="drawer-close" id="drawer-close-btn">✕</button>
    <p class="drawer-title">${escapeHtml(meta.account_name)}</p>
    <p class="drawer-sub">${escapeHtml(meta.opportunity_id)} · ${escapeHtml(meta.geo)} · ${escapeHtml(meta.account_executive || '—')} · ${fmtUSD(meta.nacv)} · ${escapeHtml(meta.stage || '—')}</p>
    <div class="drawer-badges">${badgeSpans(deal)}</div>
  ` + `__SECTION_BREAK__` + `
    <h4 class="section-label">Deal</h4>
    <div class="meta-grid">
      <div class="meta-item"><div class="ml">Close date</div><div class="mv">${fmtDate(meta.close_date)}</div></div>
      <div class="meta-item"><div class="ml">Segment</div><div class="mv">${escapeHtml(meta.segment || '—')}</div></div>
      <div class="meta-item"><div class="ml">Deal type</div><div class="mv">${escapeHtml(meta.deal_type || '—')}</div></div>
      <div class="meta-item"><div class="ml">Stage age</div><div class="mv">${meta.stage_age_days != null ? meta.stage_age_days + ' days' : '—'}</div></div>
    </div>
  ` + `__SECTION_BREAK__` + `
    <h4 class="section-label">Risk evidence</h4>
    ${riskBlocks}
  `;
}

function openDrawer(oid) {
  const deal = deals.find(d => d.opportunity_id === oid);
  if (!deal) return;
  const sections = drawerHtml(deal).split('__SECTION_BREAK__');
  $('#drawer').innerHTML = `<div class="drawer-header">${sections[0]}</div>` +
    sections.slice(1).map(s => `<div class="drawer-section">${s}</div>`).join('');
  $('#drawer-close-btn').addEventListener('click', closeDrawer);
  $('#overlay').classList.add('open');
  $('#drawer').classList.add('open');
}

function closeDrawer() {
  $('#overlay').classList.remove('open');
  $('#drawer').classList.remove('open');
}

document.addEventListener('keydown', e => { if (e.key === 'Escape') closeDrawer(); });

function renderBalanceTree() {
  if (!timepoints || !timepoints.length) {
    $('#bal-table-wrap').innerHTML = '<div class="empty-state">No timepoint data — run pipeline/coverage.py</div>';
    return;
  }
  const quarters = [...new Set(timepoints.map(r => r.quarter))]
    .map(q => timepoints.find(r => r.quarter === q))
    .sort((a, b) => new Date(a.quarter_start) - new Date(b.quarter_start));
  if (!balState.quarter) balState.quarter = (quarters.find(r => r.is_current) || quarters[0]).quarter;

  $('#bal-quarter-filter').innerHTML = quarters.map(r =>
    `<button class="pill ${r.quarter === balState.quarter ? 'active' : ''}" data-q="${r.quarter}">${r.quarter}</button>`).join('');
  $$('#bal-quarter-filter button').forEach(btn => btn.addEventListener('click', () => {
    balState.quarter = btn.dataset.q; renderBalanceTree();
  }));

  $('#bal-metric-pills').innerHTML = ['coverage', 'dollars'].map(m =>
    `<button class="pill ${balState.metric === m ? 'active' : ''}" data-metric="${m}">${m === 'coverage' ? 'Coverage' : 'Dollars'}</button>`).join('');
  $$('#bal-metric-pills button').forEach(btn => btn.addEventListener('click', () => {
    balState.metric = btn.dataset.metric; renderBalanceTree();
  }));

  const ctx = timepoints.find(r => r.quarter === balState.quarter);
  $('#bal-ctx').textContent = ctx
    ? (ctx.is_future ? 'Quarter not yet started — standing only' : `Needed coverage ${ctx.cov_benchmark}×`)
    : '';

  const rows = timepoints.filter(r => r.quarter === balState.quarter);
  if (!rows.length) { $('#bal-table-wrap').innerHTML = '<div class="empty-state">No data for this quarter</div>'; return; }
  const nodes = pivotByGrain(rows, 'timepoint');
  const metric = balState.metric;

  const val = n => n == null ? null : (metric === 'coverage' ? n.coverage : n.open_pipe);
  const fmt = v => v == null ? '—' : metric === 'coverage' ? v.toFixed(2) + '×' : fmtUSD(v);
  const fmtD = v => v == null ? '—' : (v > 0 ? '+' : '') + (metric === 'coverage' ? v.toFixed(2) + '×' : fmtUSD(v));
  const dCls = v => v == null ? '' : v > 0 ? 'wow-pos' : v < 0 ? 'wow-neg' : 'wow-zero';
  const delta = (a, b) => (a == null || b == null) ? null : a - b;
  const covClass = n => {
    const cur = n.current;
    if (!cur || cur.coverage == null) return 'cov-neu';
    return cur.coverage >= (cur.cov_benchmark ?? 3) ? 'cov-ok' : 'cov-bad';
  };

  const cells = n => {
    const d1 = val(n.day1), wk = val(n.wk_ago), da = val(n.day_ago), cu = val(n.current);
    const qtd = delta(cu, d1), vsWk = delta(cu, wk), vsDa = delta(cu, da);
    return `
      <td>${fmt(d1)}</td>
      <td>${fmt(wk)}</td>
      <td>${fmt(da)}</td>
      <td class="${metric === 'coverage' ? covClass(n) : ''}">${fmt(cu)}</td>
      <td class="${dCls(qtd)}">${fmtD(qtd)}</td>
      <td class="${dCls(vsWk)}">${fmtD(vsWk)}</td>
      <td class="${dCls(vsDa)}">${fmtD(vsDa)}</td>`;
  };

  const body = treeBody(nodes, 'balance', cells);
  $('#bal-table-wrap').innerHTML = `<table class="detail">
    <thead><tr><th>Geo</th><th>Pre-Q (Day 1)</th><th>1 week ago</th><th>1 day ago</th><th>Current</th>
    <th>QTD change</th><th>Current vs. last week</th><th>Current vs. yesterday</th></tr></thead>
    <tbody>${body}</tbody>
  </table>`;
}

let balState = { quarter: null, metric: 'coverage' };

function renderAll() {
  renderKpis();
  renderFilters();
  renderGeoBlocks();
}

renderAll();
$('#overlay').addEventListener('click', closeDrawer);
wireTreeToggle('#bal-table-wrap', 'balance', renderBalanceTree);
renderBalanceTree();
