"""
Carbon-Aware Workload Scheduler — All-in-One Local App
======================================================
Run with:  python app.py
Then open: http://localhost:8000
"""

import random
import json
import time
import threading
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# ─── MOCK DATA ────────────────────────────────────────────────────────────────

REGIONS = ["us-east", "eu-west", "asia-south"]

CARBON_DATA = {
    "us-east":    {"base": 410, "label": "USA East Coast"},
    "eu-west":    {"base": 130, "label": "Europe West"},
    "asia-south": {"base": 590, "label": "Asia South"},
}

COST_DATA = {
    "us-east":    {"base": 22, "currency": "$/hr"},
    "eu-west":    {"base": 31, "currency": "$/hr"},
    "asia-south": {"base": 9,  "currency": "$/hr"},
}

# ─── SCHEDULER STATE ──────────────────────────────────────────────────────────

scheduler_state = {
    "best_region": None,
    "regions": [],
    "history": [],
    "last_run": None,
    "app_status": {
        "us-east":    "stopped",
        "eu-west":    "stopped",
        "asia-south": "stopped",
    }
}

def get_carbon(region):
    base = CARBON_DATA[region]["base"]
    # Simulate slight variation over time
    return round(base + random.uniform(-30, 30), 1)

def get_cost(region):
    base = COST_DATA[region]["base"]
    return round(base + random.uniform(-2, 2), 2)

def get_latency(region):
    # Realistically varied latency per region
    ranges = {"us-east": (20, 80), "eu-west": (60, 140), "asia-south": (90, 200)}
    lo, hi = ranges[region]
    return round(random.uniform(lo, hi), 1)

def run_scheduler():
    """Evaluate all regions and pick the best one using the scoring formula."""
    scored = []
    for r in REGIONS:
        carbon  = get_carbon(r)
        cost    = get_cost(r)
        latency = get_latency(r)

        # score = 0.5*carbon + 0.3*cost + 0.2*latency  (lower = better)
        score = (0.5 * carbon) + (0.3 * cost) + (0.2 * latency)

        scored.append({
            "region":  r,
            "label":   CARBON_DATA[r]["label"],
            "carbon":  carbon,
            "cost":    cost,
            "latency": latency,
            "score":   round(score, 2),
        })

    scored.sort(key=lambda x: x["score"])
    best = scored[0]["region"]

    # Update simulated K8s-namespace app status
    new_status = {r: "stopped" for r in REGIONS}
    new_status[best] = "running"

    # Save to history (keep last 10 runs)
    history_entry = {
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "best_region": best,
        "score": scored[0]["score"],
    }

    scheduler_state["best_region"] = best
    scheduler_state["regions"] = scored
    scheduler_state["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    scheduler_state["app_status"] = new_status
    scheduler_state["history"].insert(0, history_entry)
    scheduler_state["history"] = scheduler_state["history"][:10]

    return scheduler_state

# ─── AUTO-SCHEDULER BACKGROUND THREAD ────────────────────────────────────────

def auto_schedule():
    while True:
        run_scheduler()
        time.sleep(15)  # Re-evaluate every 15 seconds

# ─── HTML DASHBOARD ───────────────────────────────────────────────────────────

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Carbon-Aware Workload Scheduler</title>
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap" rel="stylesheet"/>
  <style>
    :root {
      --bg: #060d1a;
      --surface: rgba(15, 25, 50, 0.85);
      --surface2: rgba(20, 35, 70, 0.7);
      --border: rgba(56, 189, 248, 0.15);
      --border-bright: rgba(56, 189, 248, 0.5);
      --text: #e2eeff;
      --muted: #7a92b8;
      --accent: #38bdf8;
      --accent2: #10b981;
      --warn: #f59e0b;
      --danger: #ef4444;
      --score-good: #10b981;
      --score-mid: #f59e0b;
      --score-bad: #ef4444;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Outfit', sans-serif; }

    body {
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      overflow-x: hidden;
    }

    /* Animated background */
    body::before {
      content: '';
      position: fixed; inset: 0; z-index: 0;
      background:
        radial-gradient(ellipse 80% 60% at 10% 0%, rgba(16,185,129,0.12) 0%, transparent 60%),
        radial-gradient(ellipse 70% 50% at 90% 100%, rgba(56,189,248,0.12) 0%, transparent 60%),
        radial-gradient(ellipse 50% 40% at 50% 50%, rgba(99,102,241,0.05) 0%, transparent 70%);
      pointer-events: none;
    }

    .layout { position: relative; z-index: 1; display: grid; grid-template-columns: 260px 1fr; min-height: 100vh; }

    /* ── SIDEBAR ── */
    .sidebar {
      background: rgba(6, 13, 26, 0.95);
      border-right: 1px solid var(--border);
      padding: 1.5rem 1rem;
      display: flex; flex-direction: column; gap: 0.5rem;
    }
    .sidebar-brand {
      padding: 1rem;
      margin-bottom: 1rem;
      border-bottom: 1px solid var(--border);
    }
    .sidebar-brand h1 { font-size: 1.1rem; font-weight: 700; color: var(--accent); }
    .sidebar-brand p  { font-size: 0.7rem; color: var(--muted); margin-top: 2px; }

    .nav-item {
      display: flex; align-items: center; gap: 0.75rem;
      padding: 0.75rem 1rem; border-radius: 10px;
      cursor: pointer; font-size: 0.9rem; font-weight: 500;
      color: var(--muted); transition: all 0.2s;
    }
    .nav-item:hover { background: var(--surface2); color: var(--text); }
    .nav-item.active { background: rgba(56,189,248,0.12); color: var(--accent); border: 1px solid var(--border); }
    .nav-item .icon { font-size: 1.1rem; width: 22px; text-align: center; }

    .sidebar-status {
      margin-top: auto;
      padding: 1rem;
      background: var(--surface2);
      border-radius: 10px;
      border: 1px solid var(--border);
      font-size: 0.75rem;
    }
    .sidebar-status .live-dot {
      display: inline-block; width: 8px; height: 8px;
      background: var(--accent2); border-radius: 50%;
      box-shadow: 0 0 6px var(--accent2);
      animation: pulse 2s infinite;
      margin-right: 6px;
    }

    /* ── MAIN CONTENT ── */
    .main { overflow-y: auto; }

    .topbar {
      padding: 1.25rem 2rem;
      border-bottom: 1px solid var(--border);
      display: flex; align-items: center; justify-content: space-between;
      backdrop-filter: blur(10px);
      background: rgba(6,13,26,0.6);
      position: sticky; top: 0; z-index: 10;
    }
    .topbar h2 { font-size: 1.1rem; font-weight: 600; }
    .topbar-actions { display: flex; gap: 0.75rem; align-items: center; }

    .btn {
      padding: 0.5rem 1.25rem; border-radius: 8px; border: none;
      font-size: 0.875rem; font-weight: 600; cursor: pointer; transition: all 0.2s;
      font-family: 'Outfit', sans-serif;
    }
    .btn-primary {
      background: linear-gradient(135deg, #38bdf8, #0ea5e9);
      color: #000;
    }
    .btn-primary:hover { transform: translateY(-1px); box-shadow: 0 4px 14px rgba(56,189,248,0.4); }
    .btn-primary:active { transform: translateY(0); }
    .btn-primary:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
    .btn-outline {
      background: transparent; color: var(--muted);
      border: 1px solid var(--border);
    }
    .btn-outline:hover { border-color: var(--accent); color: var(--accent); }

    .page { padding: 2rem; display: none; }
    .page.active { display: block; }

    /* ── CARDS ── */
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.5rem;
      backdrop-filter: blur(12px);
    }
    .card-title {
      font-size: 0.8rem; font-weight: 600; text-transform: uppercase;
      letter-spacing: 0.08em; color: var(--muted); margin-bottom: 1rem;
    }

    /* ── OVERVIEW PAGE ── */
    .hero-winner {
      background: linear-gradient(135deg, rgba(16,185,129,0.1), rgba(56,189,248,0.08));
      border: 1px solid rgba(16,185,129,0.3);
      border-radius: 20px; padding: 2rem;
      display: flex; align-items: center; gap: 2rem;
      margin-bottom: 2rem; position: relative; overflow: hidden;
    }
    .hero-winner::before {
      content: '';
      position: absolute; top: -50%; right: -10%;
      width: 300px; height: 300px;
      background: radial-gradient(circle, rgba(16,185,129,0.15), transparent 70%);
      pointer-events: none;
    }
    .winner-badge {
      width: 90px; height: 90px; border-radius: 50%;
      background: linear-gradient(135deg, var(--accent2), #059669);
      display: flex; align-items: center; justify-content: center;
      font-size: 2.5rem; flex-shrink: 0;
      box-shadow: 0 0 30px rgba(16,185,129,0.4);
    }
    .winner-info { flex: 1; }
    .winner-label { font-size: 0.8rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.1em; }
    .winner-region {
      font-size: 2.5rem; font-weight: 800; color: var(--accent2);
      text-shadow: 0 0 30px rgba(16,185,129,0.5);
      line-height: 1.1;
    }
    .winner-sublabel { font-size: 0.9rem; color: var(--muted); margin-top: 4px; }
    .winner-score { text-align: right; }
    .winner-score-num { font-size: 2rem; font-weight: 700; color: var(--accent); }
    .winner-score-label { font-size: 0.75rem; color: var(--muted); }
    .winner-score-formula {
      margin-top: 0.5rem; font-size: 0.7rem; color: var(--muted);
      background: rgba(0,0,0,0.3); padding: 4px 10px; border-radius: 20px;
    }

    .stats-grid {
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.5rem; margin-bottom: 2rem;
    }
    .stat-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
      padding: 1.25rem; display: flex; flex-direction: column; gap: 0.5rem;
    }
    .stat-icon { font-size: 1.5rem; }
    .stat-value { font-size: 1.6rem; font-weight: 700; }
    .stat-label { font-size: 0.8rem; color: var(--muted); }
    .stat-sub   { font-size: 0.75rem; color: var(--muted); margin-top: auto; }

    /* ── REGION CARDS ── */
    .regions-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.5rem; margin-bottom: 2rem; }

    .region-card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 16px; padding: 1.5rem;
      transition: transform 0.25s, border-color 0.25s, box-shadow 0.25s;
      position: relative; overflow: hidden;
    }
    .region-card:hover { transform: translateY(-4px); border-color: var(--border-bright); }
    .region-card.winner {
      border-color: rgba(16,185,129,0.5);
      box-shadow: 0 0 24px rgba(16,185,129,0.15);
    }
    .region-card.winner::before {
      content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px;
      background: linear-gradient(90deg, var(--accent2), var(--accent));
    }

    .region-header { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 1.25rem; }
    .region-name  { font-size: 1.1rem; font-weight: 700; }
    .region-label { font-size: 0.75rem; color: var(--muted); margin-top: 2px; }
    .region-status {
      font-size: 0.7rem; font-weight: 600; padding: 3px 10px; border-radius: 20px;
      text-transform: uppercase; letter-spacing: 0.05em;
    }
    .region-status.running { background: rgba(16,185,129,0.15); color: var(--accent2); border: 1px solid rgba(16,185,129,0.3); }
    .region-status.stopped { background: rgba(100,100,100,0.1); color: var(--muted); border: 1px solid rgba(100,100,100,0.2); }

    .metric-bar { margin-bottom: 1rem; }
    .metric-bar-header { display: flex; justify-content: space-between; font-size: 0.8rem; margin-bottom: 4px; }
    .metric-bar-label { color: var(--muted); }
    .metric-bar-value { font-weight: 600; }
    .metric-bar-track {
      height: 6px; background: rgba(255,255,255,0.06); border-radius: 3px; overflow: hidden;
    }
    .metric-bar-fill { height: 100%; border-radius: 3px; transition: width 0.6s ease; }
    .fill-carbon { background: linear-gradient(90deg, #10b981, #f59e0b, #ef4444); }
    .fill-cost   { background: linear-gradient(90deg, #38bdf8, #818cf8); }
    .fill-latency{ background: linear-gradient(90deg, #10b981, #f59e0b); }

    .region-score-row {
      display: flex; justify-content: space-between; align-items: center;
      margin-top: 1rem; padding-top: 1rem; border-top: 1px dashed var(--border);
    }
    .region-score-text { font-size: 0.8rem; color: var(--muted); }
    .region-score-num  { font-size: 1.2rem; font-weight: 700; }

    /* ── METRICS PAGE ── */
    .metrics-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }

    .metrics-table { width: 100%; border-collapse: collapse; font-size: 0.875rem; }
    .metrics-table th {
      text-align: left; padding: 0.75rem 1rem; font-size: 0.75rem; font-weight: 600;
      text-transform: uppercase; letter-spacing: 0.07em; color: var(--muted);
      border-bottom: 1px solid var(--border);
    }
    .metrics-table td {
      padding: 1rem; border-bottom: 1px solid rgba(255,255,255,0.04);
      vertical-align: middle;
    }
    .metrics-table tr:hover td { background: var(--surface2); }
    .metrics-table tr:last-child td { border-bottom: none; }

    .badge {
      display: inline-flex; align-items: center; gap: 4px;
      padding: 3px 10px; border-radius: 20px; font-size: 0.72rem; font-weight: 600;
    }
    .badge-green  { background: rgba(16,185,129,0.12); color: var(--accent2); border: 1px solid rgba(16,185,129,0.25); }
    .badge-yellow { background: rgba(245,158,11,0.12); color: var(--warn);    border: 1px solid rgba(245,158,11,0.25); }
    .badge-red    { background: rgba(239,68,68,0.12);  color: var(--danger);  border: 1px solid rgba(239,68,68,0.25); }
    .badge-blue   { background: rgba(56,189,248,0.12); color: var(--accent);  border: 1px solid rgba(56,189,248,0.25); }

    /* ── CHART BARS ── */
    .chart-wrap { display: flex; gap: 1.5rem; margin-bottom: 2rem; }
    .chart-block { flex: 1; background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 1.25rem; }
    .chart-block-title { font-size: 0.78rem; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: 0.07em; margin-bottom: 1.25rem; }
    .bar-chart { display: flex; align-items: flex-end; gap: 1rem; height: 120px; }
    .bar-group { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 6px; height: 100%; justify-content: flex-end; }
    .bar-fill-outer { width: 100%; display: flex; align-items: flex-end; flex: 1; }
    .bar-fill { width: 100%; border-radius: 6px 6px 0 0; transition: height 0.6s ease; }
    .bar-label { font-size: 0.72rem; color: var(--muted); text-align: center; }
    .bar-value { font-size: 0.75rem; font-weight: 600; }

    /* ── HISTORY ── */
    .history-list { display: flex; flex-direction: column; gap: 0.75rem; }
    .history-item {
      display: flex; align-items: center; gap: 1rem;
      padding: 0.75rem 1rem; background: var(--surface2);
      border: 1px solid var(--border); border-radius: 10px; font-size: 0.85rem;
    }
    .history-time { color: var(--muted); font-size: 0.75rem; min-width: 60px; }
    .history-region { font-weight: 600; color: var(--accent2); }
    .history-score  { margin-left: auto; color: var(--muted); font-size: 0.78rem; }

    /* ── ABOUT PAGE ── */
    .about-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }
    .about-card { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 1.5rem; }
    .about-card h3 { font-size: 1rem; font-weight: 700; margin-bottom: 0.75rem; color: var(--accent); }
    .about-card p  { font-size: 0.875rem; color: var(--muted); line-height: 1.6; }
    .formula-box {
      background: rgba(0,0,0,0.4); border: 1px solid var(--border);
      border-radius: 10px; padding: 1rem 1.5rem; margin-top: 1rem;
      font-family: 'Courier New', monospace; font-size: 0.9rem; color: var(--accent2);
      text-align: center;
    }
    .weights-list { list-style: none; margin-top: 0.75rem; }
    .weights-list li {
      display: flex; justify-content: space-between; padding: 0.4rem 0;
      border-bottom: 1px solid var(--border); font-size: 0.85rem;
    }
    .weights-list li:last-child { border-bottom: none; }
    .weights-list .wt { font-weight: 700; color: var(--accent); }

    /* ── ANIMATIONS ── */
    @keyframes pulse { 0%,100%{opacity:1;} 50%{opacity:0.3;} }
    @keyframes fadeIn { from{opacity:0; transform:translateY(10px);} to{opacity:1; transform:translateY(0);} }
    .fade-in { animation: fadeIn 0.4s ease both; }
    .spin { animation: spin 1s linear infinite; display: inline-block; }
    @keyframes spin { to { transform: rotate(360deg); } }

    /* ── TOAST ── */
    #toast {
      position: fixed; bottom: 2rem; right: 2rem;
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 12px; padding: 1rem 1.5rem;
      font-size: 0.875rem; z-index: 1000;
      transform: translateX(120%); transition: transform 0.3s ease;
      backdrop-filter: blur(12px);
    }
    #toast.show { transform: translateX(0); }

    /* ── LOADER ── */
    .loader-overlay {
      position: fixed; inset: 0; background: rgba(6,13,26,0.8);
      display: flex; align-items: center; justify-content: center;
      z-index: 100; display: none;
    }
    .loader-box {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 16px; padding: 2rem 3rem; text-align: center;
    }
    .loader-icon { font-size: 2.5rem; }
    .loader-text { color: var(--muted); margin-top: 0.5rem; font-size: 0.9rem; }

    /* ── LAST UPDATED BADGE ── */
    .upd-badge {
      font-size: 0.72rem; color: var(--muted);
      background: var(--surface2); padding: 4px 10px; border-radius: 20px;
      border: 1px solid var(--border);
    }

    /* ── RESPONSIVE ── */
    @media(max-width:900px) {
      .layout { grid-template-columns: 1fr; }
      .sidebar { flex-direction: row; flex-wrap: wrap; }
      .stats-grid, .regions-grid { grid-template-columns: 1fr; }
      .chart-wrap { flex-direction: column; }
      .about-grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>

<div class="loader-overlay" id="loaderOverlay">
  <div class="loader-box">
    <div class="loader-icon spin">⚡</div>
    <div class="loader-text">Running Scheduler…</div>
  </div>
</div>

<div id="toast">✅ Scheduler executed successfully</div>

<div class="layout">
  <!-- ── SIDEBAR ── -->
  <aside class="sidebar">
    <div class="sidebar-brand">
      <h1>🌍 CarbonAware</h1>
      <p>Workload Scheduler</p>
    </div>

    <div class="nav-item active" data-page="overview" onclick="nav(this)">
      <span class="icon">🏠</span> Overview
    </div>
    <div class="nav-item" data-page="metrics" onclick="nav(this)">
      <span class="icon">📊</span> Metrics
    </div>
    <div class="nav-item" data-page="regions" onclick="nav(this)">
      <span class="icon">🌐</span> Regions
    </div>
    <div class="nav-item" data-page="history" onclick="nav(this)">
      <span class="icon">📋</span> History
    </div>
    <div class="nav-item" data-page="about" onclick="nav(this)">
      <span class="icon">ℹ️</span> About
    </div>

    <div class="sidebar-status">
      <div style="font-weight:600; margin-bottom:6px;">
        <span class="live-dot"></span>System Status
      </div>
      <div style="color:var(--muted); font-size:0.72rem;">
        Auto-refresh: every 15s<br>
        Services: <span style="color:var(--accent2)">Active</span>
      </div>
    </div>
  </aside>

  <!-- ── MAIN ── -->
  <main class="main">
    <div class="topbar">
      <h2 id="pageTitle">Overview</h2>
      <div class="topbar-actions">
        <span class="upd-badge" id="lastUpdated">Not evaluated yet</span>
        <button class="btn btn-outline" onclick="scheduleOnce()" id="runBtn">▶ Run Scheduler</button>
      </div>
    </div>

    <!-- ── PAGE: OVERVIEW ── -->
    <div class="page active" id="page-overview">

      <div class="hero-winner card fade-in" id="heroWinner">
        <div class="winner-badge" id="winnerEmoji">🌍</div>
        <div class="winner-info">
          <div class="winner-label">🏆 Best Region Selected</div>
          <div class="winner-region" id="winnerRegion">Evaluating…</div>
          <div class="winner-sublabel" id="winnerLabel">—</div>
        </div>
        <div class="winner-score">
          <div class="winner-score-num" id="winnerScore">—</div>
          <div class="winner-score-label">Lowest Score Wins</div>
          <div class="winner-score-formula">score = 0.5×carbon + 0.3×cost + 0.2×latency</div>
        </div>
      </div>

      <div class="stats-grid" id="statsGrid">
        <!-- filled by JS -->
      </div>

      <p class="card-title" style="margin-bottom:1rem;">Region Comparison</p>
      <div class="regions-grid" id="regionsGrid">
        <!-- filled by JS -->
      </div>

    </div>

    <!-- ── PAGE: METRICS ── -->
    <div class="page" id="page-metrics">
      <div class="chart-wrap" id="chartWrap">
        <!-- filled by JS -->
      </div>

      <div class="card">
        <div class="card-title">Raw Metric Data</div>
        <table class="metrics-table" id="metricsTable">
          <thead>
            <tr>
              <th>Region</th>
              <th>Carbon Intensity</th>
              <th>Power Cost</th>
              <th>Network Latency</th>
              <th>Final Score</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody id="metricsBody"></tbody>
        </table>
      </div>
    </div>

    <!-- ── PAGE: REGIONS ── -->
    <div class="page" id="page-regions">
      <div class="card" style="margin-bottom:1.5rem;">
        <div class="card-title">Kubernetes Namespace Simulation</div>
        <p style="font-size:0.875rem; color:var(--muted); line-height:1.7;">
          Each region is simulated as a Kubernetes <strong style="color:var(--accent)">namespace</strong>.
          The scheduler evaluates carbon, cost, and latency then deploys the workload
          to the optimal namespace, removing it from all others.
        </p>
      </div>
      <div class="regions-grid" id="regionsGridFull"></div>
    </div>

    <!-- ── PAGE: HISTORY ── -->
    <div class="page" id="page-history">
      <div class="card">
        <div class="card-title">Scheduler Decision History (last 10 runs)</div>
        <div class="history-list" id="historyList">
          <div style="color:var(--muted); font-size:0.875rem;">No history yet. Run the scheduler first.</div>
        </div>
      </div>
    </div>

    <!-- ── PAGE: ABOUT ── -->
    <div class="page" id="page-about">
      <div class="about-grid">
        <div class="about-card">
          <h3>📌 Project Motive</h3>
          <p>
            Data centers consume massive amounts of energy and contribute significantly
            to global carbon emissions. By scheduling workloads intelligently — choosing
            regions with lower carbon intensity — we can dramatically reduce the
            environmental footprint of cloud computing without sacrificing performance.
          </p>
        </div>
        <div class="about-card">
          <h3>⚖️ Scoring Formula</h3>
          <p>Each region is scored based on three weighted metrics. <strong style="color:var(--text)">Lower score = better region.</strong></p>
          <div class="formula-box">score = 0.5×carbon + 0.3×cost + 0.2×latency</div>
          <ul class="weights-list">
            <li><span>Carbon Intensity (gCO₂/kWh)</span><span class="wt">50%</span></li>
            <li><span>Power Cost ($/hr)</span><span class="wt">30%</span></li>
            <li><span>Network Latency (ms)</span><span class="wt">20%</span></li>
          </ul>
        </div>
        <div class="about-card">
          <h3>🌐 Simulated Regions</h3>
          <p>Three Kubernetes namespaces simulate global regions. The scheduler deploys the workload into the winning namespace.</p>
          <ul class="weights-list" style="margin-top:0.75rem;">
            <li><span>🇺🇸 <strong>us-east</strong> (USA East Coast)</span><span style="color:var(--muted)">~410 gCO₂</span></li>
            <li><span>🇪🇺 <strong>eu-west</strong> (Europe West)</span><span style="color:var(--accent2)">~130 gCO₂ ✓</span></li>
            <li><span>🌏 <strong>asia-south</strong> (Asia South)</span><span style="color:var(--danger)">~590 gCO₂</span></li>
          </ul>
        </div>
        <div class="about-card">
          <h3>⚙️ How It Works</h3>
          <p>
            <strong style="color:var(--text)">1. Query Metrics</strong> — Carbon, cost, and latency data is fetched for all regions.<br><br>
            <strong style="color:var(--text)">2. Score & Rank</strong> — Each region is scored using the weighted formula.<br><br>
            <strong style="color:var(--text)">3. Deploy</strong> — Kubernetes Python client deploys the app to the winning namespace (or simulates it locally).<br><br>
            <strong style="color:var(--text)">4. Auto-Refresh</strong> — Repeats every 15 seconds for live adaptation.
          </p>
        </div>
      </div>
    </div>

  </main>
</div>

<script>
const REGION_META = {
  "us-east":    { label: "USA East Coast", flag: "🇺🇸" },
  "eu-west":    { label: "Europe West",    flag: "🇪🇺" },
  "asia-south": { label: "Asia South",     flag: "🌏" },
};

let state = null;
let refreshTimer = null;

// ── NAVIGATION ──
function nav(el) {
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  el.classList.add('active');
  const page = el.dataset.page;
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.getElementById('page-' + page).classList.add('active');
  document.getElementById('pageTitle').textContent = el.textContent.trim().replace(/^.\\s/, '').trim();
  if (state) renderAll();
}

// ── FETCH + RENDER ──
async function fetchState() {
  try {
    const res = await fetch('/api/evaluate');
    state = await res.json();
    renderAll();
    document.getElementById('lastUpdated').textContent = 'Updated: ' + new Date().toLocaleTimeString();
  } catch(e) {
    console.error('Fetch error:', e);
  }
}

function renderAll() {
  if (!state || !state.regions) return;
  renderHero();
  renderStats();
  renderRegionsGrid('regionsGrid');
  renderRegionsGrid('regionsGridFull');
  renderMetricsTable();
  renderCharts();
  renderHistory();
}

function renderHero() {
  const best = state.regions.find(r => r.region === state.best_region);
  if (!best) return;
  const meta = REGION_META[best.region] || {};
  document.getElementById('winnerEmoji').textContent = meta.flag || '🌍';
  document.getElementById('winnerRegion').textContent = best.region;
  document.getElementById('winnerLabel').textContent = meta.label || '';
  document.getElementById('winnerScore').textContent = best.score.toFixed(2);
}

function renderStats() {
  const best = state.regions.find(r => r.region === state.best_region);
  if (!best) return;
  const grid = document.getElementById('statsGrid');
  grid.innerHTML = `
    <div class="stat-card fade-in">
      <div class="stat-icon">⚡</div>
      <div class="stat-value" style="color:var(--accent2)">${best.carbon} <span style="font-size:0.8rem;font-weight:400">gCO₂/kWh</span></div>
      <div class="stat-label">Carbon Intensity (Best)</div>
      <div class="stat-sub">Lowest = cleanest energy</div>
    </div>
    <div class="stat-card fade-in">
      <div class="stat-icon">💰</div>
      <div class="stat-value" style="color:var(--accent)">${best.cost} <span style="font-size:0.8rem;font-weight:400">$/hr</span></div>
      <div class="stat-label">Power Cost (Best)</div>
      <div class="stat-sub">Operational efficiency</div>
    </div>
    <div class="stat-card fade-in">
      <div class="stat-icon">🕒</div>
      <div class="stat-value" style="color:var(--warn)">${best.latency} <span style="font-size:0.8rem;font-weight:400">ms</span></div>
      <div class="stat-label">Network Latency (Best)</div>
      <div class="stat-sub">Response time to users</div>
    </div>
  `;
}

function scoreColor(score) {
  if (score < 100) return 'var(--accent2)';
  if (score < 200) return 'var(--warn)';
  return 'var(--danger)';
}

function badgeForCarbon(c) {
  if (c < 200) return '<span class="badge badge-green">🌿 Low</span>';
  if (c < 450) return '<span class="badge badge-yellow">⚠️ Medium</span>';
  return '<span class="badge badge-red">🔴 High</span>';
}
function badgeForLatency(l) {
  if (l < 60) return '<span class="badge badge-green">Fast</span>';
  if (l < 130) return '<span class="badge badge-yellow">Moderate</span>';
  return '<span class="badge badge-red">Slow</span>';
}

function renderRegionsGrid(containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;
  const maxCarbon = Math.max(...state.regions.map(r=>r.carbon));
  const maxCost   = Math.max(...state.regions.map(r=>r.cost));
  const maxLat    = Math.max(...state.regions.map(r=>r.latency));

  container.innerHTML = state.regions.map(r => {
    const isWinner = r.region === state.best_region;
    const meta = REGION_META[r.region] || {};
    const status = state.app_status[r.region] || 'stopped';
    return `
    <div class="region-card ${isWinner ? 'winner' : ''} fade-in">
      <div class="region-header">
        <div>
          <div class="region-name">${meta.flag || ''} ${r.region}</div>
          <div class="region-label">${meta.label || ''}</div>
        </div>
        <span class="region-status ${status}">${status === 'running' ? '🟢 Running' : '⭕ Stopped'}</span>
      </div>

      <div class="metric-bar">
        <div class="metric-bar-header">
          <span class="metric-bar-label">⚡ Carbon</span>
          <span class="metric-bar-value">${r.carbon} gCO₂/kWh</span>
        </div>
        <div class="metric-bar-track"><div class="metric-bar-fill fill-carbon" style="width:${(r.carbon/maxCarbon*100).toFixed(1)}%"></div></div>
      </div>
      <div class="metric-bar">
        <div class="metric-bar-header">
          <span class="metric-bar-label">💰 Cost</span>
          <span class="metric-bar-value">$${r.cost}/hr</span>
        </div>
        <div class="metric-bar-track"><div class="metric-bar-fill fill-cost" style="width:${(r.cost/maxCost*100).toFixed(1)}%"></div></div>
      </div>
      <div class="metric-bar">
        <div class="metric-bar-header">
          <span class="metric-bar-label">🕒 Latency</span>
          <span class="metric-bar-value">${r.latency} ms</span>
        </div>
        <div class="metric-bar-track"><div class="metric-bar-fill fill-latency" style="width:${(r.latency/maxLat*100).toFixed(1)}%"></div></div>
      </div>

      <div class="region-score-row">
        <span class="region-score-text">Final Score</span>
        <span class="region-score-num" style="color:${scoreColor(r.score)}">${r.score.toFixed(2)}</span>
      </div>
      ${isWinner ? '<div style="margin-top:0.75rem;text-align:center;font-size:0.78rem;color:var(--accent2);font-weight:600;">🏆 Deployed Here</div>' : ''}
    </div>`;
  }).join('');
}

function renderMetricsTable() {
  const body = document.getElementById('metricsBody');
  if (!body) return;
  body.innerHTML = state.regions.map(r => {
    const isWinner = r.region === state.best_region;
    const meta = REGION_META[r.region] || {};
    return `<tr>
      <td><strong>${meta.flag || ''} ${r.region}</strong><br><span style="color:var(--muted);font-size:0.75rem">${meta.label}</span></td>
      <td>${r.carbon} gCO₂/kWh &nbsp;${badgeForCarbon(r.carbon)}</td>
      <td>$${r.cost}/hr</td>
      <td>${r.latency} ms &nbsp;${badgeForLatency(r.latency)}</td>
      <td><strong style="color:${scoreColor(r.score)}">${r.score.toFixed(2)}</strong></td>
      <td>${isWinner ? '<span class="badge badge-green">🏆 Selected</span>' : '<span class="badge" style="background:rgba(100,100,100,0.1);color:var(--muted);border:1px solid rgba(100,100,100,0.2)">Standby</span>'}</td>
    </tr>`;
  }).join('');
}

function renderCharts() {
  const wrap = document.getElementById('chartWrap');
  if (!wrap) return;

  const charts = [
    { key: 'carbon',  label: 'Carbon Intensity (gCO₂/kWh)', color: '#10b981', unit: '' },
    { key: 'cost',    label: 'Power Cost ($/hr)',             color: '#38bdf8', unit: '$' },
    { key: 'latency', label: 'Network Latency (ms)',          color: '#f59e0b', unit: '' },
  ];

  wrap.innerHTML = charts.map(ch => {
    const max = Math.max(...state.regions.map(r => r[ch.key]));
    const bars = state.regions.map(r => {
      const heightPct = max > 0 ? (r[ch.key] / max * 100) : 10;
      const isW = r.region === state.best_region;
      return `<div class="bar-group">
        <div class="bar-value" style="color:${isW ? ch.color : 'var(--muted)'}">${ch.unit}${r[ch.key]}</div>
        <div class="bar-fill-outer">
          <div class="bar-fill" style="height:${heightPct}%; background:${isW ? ch.color : 'rgba(255,255,255,0.08)'}; box-shadow:${isW ? '0 0 10px ' + ch.color + '44' : 'none'}"></div>
        </div>
        <div class="bar-label">${r.region.replace('asia-south','asia')}</div>
      </div>`;
    }).join('');
    return `<div class="chart-block">
      <div class="chart-block-title">${ch.label}</div>
      <div class="bar-chart">${bars}</div>
    </div>`;
  }).join('');
}

function renderHistory() {
  const list = document.getElementById('historyList');
  if (!list || !state.history || !state.history.length) return;
  list.innerHTML = state.history.map((h, i) => {
    const meta = REGION_META[h.best_region] || {};
    return `<div class="history-item fade-in">
      <span class="history-time">${h.timestamp}</span>
      <span>${i === 0 ? '🏆' : '📍'}</span>
      <span class="history-region">${meta.flag || ''} ${h.best_region}</span>
      <span style="color:var(--muted);font-size:0.78rem">${meta.label}</span>
      <span class="history-score">Score: ${h.score.toFixed(2)}</span>
    </div>`;
  }).join('');
}

// ── MANUAL TRIGGER ──
async function scheduleOnce() {
  const btn = document.getElementById('runBtn');
  const overlay = document.getElementById('loaderOverlay');
  btn.disabled = true; btn.textContent = '⏳ Running…';
  overlay.style.display = 'flex';
  await fetchState();
  overlay.style.display = 'none';
  btn.disabled = false; btn.textContent = '▶ Run Scheduler';
  showToast('✅ Scheduler executed — ' + (state && state.best_region ? state.best_region + ' selected' : 'done'));
}

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 3000);
}

// ── INIT + AUTO REFRESH ──
fetchState();
refreshTimer = setInterval(fetchState, 15000);
</script>
</body>
</html>"""

# ─── HTTP SERVER ───────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # silence default logging

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, html):
        body = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed  = urlparse(self.path)
        path    = parsed.path
        params  = parse_qs(parsed.query)

        # ── Dashboard ──
        if path in ("/", "/dashboard"):
            self.send_html(DASHBOARD_HTML)

        # ── Scheduler: evaluate all regions ──
        elif path == "/api/evaluate":
            result = run_scheduler()
            self.send_json(result)

        # ── Carbon service ──
        elif path == "/api/carbon":
            region = params.get("region", ["us-east"])[0]
            self.send_json({"region": region, "carbon_intensity": get_carbon(region)})

        # ── Cost service ──
        elif path == "/api/cost":
            region = params.get("region", ["us-east"])[0]
            self.send_json({"region": region, "cost_score": get_cost(region)})

        # ── Latency service ──
        elif path == "/api/latency":
            region = params.get("region", ["us-east"])[0]
            self.send_json({"region": region, "latency_ms": get_latency(region)})

        # ── App service: Hello from <region> ──
        elif path == "/api/app":
            region = params.get("region", [scheduler_state.get("best_region") or "unscheduled"])[0]
            self.send_json({"message": f"Hello from {region}"})

        # ── Health ──
        elif path == "/api/health":
            self.send_json({"status": "ok", "services": ["carbon","cost","latency","scheduler","app","dashboard"]})

        else:
            self.send_json({"error": "not found"}, 404)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.end_headers()


# ─── MAIN ENTRY POINT ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    # Force UTF-8 stdout for emoji support on Windows
    if sys.stdout.encoding != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    PORT = 8000

    # Start auto-scheduler in the background
    t = threading.Thread(target=auto_schedule, daemon=True)
    t.start()

    # Run initial evaluation
    run_scheduler()

    server = HTTPServer(("0.0.0.0", PORT), Handler)

    print("\n" + "="*60)
    print("  Carbon-Aware Workload Scheduler")
    print("="*60)
    print(f"  [OK] Dashboard   ->  http://localhost:{PORT}")
    print(f"  [OK] Scheduler   ->  http://localhost:{PORT}/api/evaluate")
    print(f"  [OK] Carbon      ->  http://localhost:{PORT}/api/carbon?region=eu-west")
    print(f"  [OK] Cost        ->  http://localhost:{PORT}/api/cost?region=us-east")
    print(f"  [OK] Latency     ->  http://localhost:{PORT}/api/latency?region=asia-south")
    print(f"  [OK] App         ->  http://localhost:{PORT}/api/app")
    print("="*60)
    print("  Press Ctrl+C to stop\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")

