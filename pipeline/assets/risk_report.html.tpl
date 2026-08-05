<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GTM Risk Report</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
/*__CSS__*/
</style>
</head>
<body>

<header class="mast">
  <div class="mast-inner">
    <!--__LOGO__-->
    <p class="mast-title">GTM Risk Report — Week of {{DATELINE}} · {{QUARTER}}</p>
  </div>
</header>

<main>
  <div class="page-head">
    <div>
      <h1>Deals at risk</h1>
      <div class="tagline">Every open deal flagged for slip, loss, or competitive risk — one row per deal, all evidence together.</div>
    </div>
    <div class="meta-note">{{DATA_FRESHNESS}}</div>
  </div>

  <div class="kpi-strip" id="kpi-strip"></div>
  <div class="filters" id="filters"></div>
  <div id="geo-blocks"></div>

  <div class="section-divider">
    <h2>Regional pipe balance</h2>
    <div class="sub">Coverage at four points in the quarter, by Geo → Region → Territory</div>
  </div>
  <div class="filters" id="bal-quarter-filter" style="margin-bottom:10px;"></div>
  <div class="filters" id="bal-metric-pills"></div>
  <div id="bal-table-wrap"></div>
  <p class="footer-note" id="bal-ctx"></p>
  <p class="footer-note">{{RECONCILIATION_NOTE}}</p>
</main>

<div class="drawer-overlay" id="overlay"></div>
<div class="drawer" id="drawer"></div>

<script id="risk-data" type="application/json">
<!--__DATA__-->
</script>
<script>
/*__JS__*/
</script>

</body>
</html>
