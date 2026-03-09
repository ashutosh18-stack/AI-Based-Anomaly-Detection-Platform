/**
 * dashboard.js
 * ─────────────────────────────────────────────────────────────
 * Real-time Healthcare Anomaly Detection Dashboard
 *
 * Architecture:
 *   1. On load → fetch historical data & populate charts + table
 *   2. Open SSE connection → /api/stream for live updates (1 s tick)
 *   3. Poll /api/anomalies every 5 s to refresh the alerts panel
 *   4. Poll /api/stats    every 5 s to refresh aggregate bar
 *   5. Every rendered data point also updates severity UI & donut chart
 */

/* ═══════════════════════════════════════════════════════════════
   CONFIG
════════════════════════════════════════════════════════════════ */
const API_BASE = '';          // same origin
const CHART_MAX_POINTS = 60; // data points shown in rolling window
const POLL_INTERVAL_MS = 5000;

/* ═══════════════════════════════════════════════════════════════
   CHART.JS GLOBAL DEFAULTS
════════════════════════════════════════════════════════════════ */
Chart.defaults.color = '#718096';
Chart.defaults.borderColor = 'rgba(99,179,237,0.08)';
Chart.defaults.font.family = "'Inter', sans-serif";

/* ═══════════════════════════════════════════════════════════════
   PALETTE
════════════════════════════════════════════════════════════════ */
const COLORS = {
  hr:   '#f472b6',
  spo2: '#34d399',
  temp: '#fb923c',
  bp:   '#818cf8',
  score:'#ef4444',
  high:  '#ef4444',
  medium:'#f59e0b',
  low:   '#10b981',
};

/* ═══════════════════════════════════════════════════════════════
   STATE
════════════════════════════════════════════════════════════════ */
const state = {
  charts: {},      // chart instances keyed by name
  alerts: [],      // recent alert items (max 50)
  sseActive: false,
  stats: { high: 0, medium: 0, low: 0, total: 0 },
};

/* rolling buffers */
const buf = {
  labels: [],
  hr:     [],
  spo2:   [],
  temp:   [],
  bp:     [],
  score:  [],
};

/* ═══════════════════════════════════════════════════════════════
   HELPERS
════════════════════════════════════════════════════════════════ */
function fmtTime(isoStr) {
  const d = isoStr ? new Date(isoStr) : new Date();
  return d.toLocaleTimeString('en-US', { hour12: false });
}

function fmtDateTime(isoStr) {
  if (!isoStr) return '--';
  return new Date(isoStr).toLocaleString('en-US', {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  });
}

function clamp(v) { return Math.max(0, Math.min(1, v)); }

function severityClass(s) { return s === 'HIGH' ? 'high' : s === 'MEDIUM' ? 'medium' : 'low'; }

function pushToBuffer(arr, val, max) {
  arr.push(val);
  if (arr.length > max) arr.shift();
}

async function apiFetch(endpoint) {
  try {
    const r = await fetch(API_BASE + endpoint);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  } catch (e) {
    console.error('[API]', endpoint, e.message);
    return null;
  }
}

/* ═══════════════════════════════════════════════════════════════
   CHART FACTORY
════════════════════════════════════════════════════════════════ */
function makeLineChart(canvasId, label, color, yConfig = {}) {
  const ctx = document.getElementById(canvasId)?.getContext('2d');
  if (!ctx) return null;

  const gradient = ctx.createLinearGradient(0, 0, 0, 200);
  gradient.addColorStop(0, color + '55');
  gradient.addColorStop(1, color + '00');

  return new Chart(ctx, {
    type: 'line',
    data: {
      labels: [],
      datasets: [{
        label,
        data: [],
        borderColor: color,
        backgroundColor: gradient,
        borderWidth: 2,
        pointRadius: 0,
        pointHoverRadius: 5,
        pointHoverBackgroundColor: color,
        fill: true,
        tension: 0.35,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      animation: { duration: 300 },
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#0d1b2e',
          borderColor: 'rgba(99,179,237,0.2)',
          borderWidth: 1,
          titleColor: '#e2eaf5',
          bodyColor: '#718096',
        },
      },
      scales: {
        x: {
          grid: { color: 'rgba(99,179,237,0.06)' },
          ticks: { maxTicksLimit: 8, maxRotation: 0 },
        },
        y: {
          grid: { color: 'rgba(99,179,237,0.06)' },
          ...yConfig,
        },
      },
    },
  });
}

function makeDonutChart(canvasId) {
  const ctx = document.getElementById(canvasId)?.getContext('2d');
  if (!ctx) return null;
  return new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['HIGH', 'MEDIUM', 'LOW'],
      datasets: [{
        data: [0, 0, 0],
        backgroundColor: [COLORS.high, COLORS.medium, COLORS.low],
        borderColor: '#060d1a',
        borderWidth: 3,
        hoverOffset: 6,
      }],
    },
    options: {
      responsive: true,
      cutout: '68%',
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#0d1b2e',
          borderColor: 'rgba(99,179,237,0.2)',
          borderWidth: 1,
          titleColor: '#e2eaf5',
          bodyColor: '#718096',
        },
      },
    },
  });
}

/* ═══════════════════════════════════════════════════════════════
   INIT CHARTS
════════════════════════════════════════════════════════════════ */
function initCharts() {
  state.charts.hr    = makeLineChart('chartHR',    'Heart Rate (bpm)',        COLORS.hr,   { min: 40,  max: 180 });
  state.charts.spo2  = makeLineChart('chartSpO2',  'SpO₂ (%)',               COLORS.spo2, { min: 70,  max: 105 });
  state.charts.temp  = makeLineChart('chartTemp',  'Temperature (°C)',        COLORS.temp, { min: 33,  max: 42  });
  state.charts.bp    = makeLineChart('chartBP',    'Blood Pressure (mmHg)',   COLORS.bp,   { min: 50,  max: 220 });
  state.charts.score = makeLineChart('chartScore', 'Anomaly Score',           COLORS.score,{ min: 0,   max: 1.05});
  state.charts.donut = makeDonutChart('chartDonut');
  buildDonutLegend();
}

/* ═══════════════════════════════════════════════════════════════
   DATA UPDATE  ─  pushes one vitals record to all charts + UI
════════════════════════════════════════════════════════════════ */
function updateChartsFromRecord(rec) {
  const label = fmtTime(rec.timestamp);

  pushToBuffer(buf.labels, label,         CHART_MAX_POINTS);
  pushToBuffer(buf.hr,     rec.heart_rate,CHART_MAX_POINTS);
  pushToBuffer(buf.spo2,   rec.spo2,      CHART_MAX_POINTS);
  pushToBuffer(buf.temp,   rec.temperature,CHART_MAX_POINTS);
  pushToBuffer(buf.bp,     rec.blood_pressure, CHART_MAX_POINTS);
  pushToBuffer(buf.score,  rec.anomaly_score,  CHART_MAX_POINTS);

  // Update each chart dataset
  ['hr','spo2','temp','bp','score'].forEach(key => {
    const ch = state.charts[key];
    if (!ch) return;
    ch.data.labels         = [...buf.labels];
    ch.data.datasets[0].data = [...buf[key]];
    ch.update('none');   // no animation on every tick for performance
  });
}

/* ═══════════════════════════════════════════════════════════════
   STAT CARDS
════════════════════════════════════════════════════════════════ */
function updateStatCards(rec) {
  if (!rec) return;

  const setText = (id, v) => {
    const el = document.getElementById(id);
    if (el && el.textContent !== String(v)) el.textContent = v;
  };

  setText('val-hr',   Number(rec.heart_rate).toFixed(1));
  setText('val-spo2', Number(rec.spo2).toFixed(1));
  setText('val-temp', Number(rec.temperature).toFixed(2));
  setText('val-bp',   Number(rec.blood_pressure).toFixed(1));
  setText('val-score',Number(rec.anomaly_score).toFixed(4));

  const badge = document.getElementById('badge-severity');
  if (badge) {
    badge.textContent = rec.severity || '---';
    badge.className   = 'severity-badge ' + (rec.severity || '');
  }

  setText('sub-patient', 'Patient: ' + (rec.patient_id || '--'));

  // Colour the anomaly score card value
  const scoreEl = document.getElementById('val-score');
  if (scoreEl) {
    const s = Number(rec.anomaly_score);
    scoreEl.style.color = s >= 0.75 ? COLORS.high : s >= 0.4 ? COLORS.medium : COLORS.low;
  }

  // Sub-labels with normal range hints
  const hints = {
    'sub-hr':   `Normal: 60–100 bpm`,
    'sub-spo2': `Normal: ≥ 95 %`,
    'sub-temp': `Normal: 36.1–37.5 °C`,
    'sub-bp':   `Normal: 110–130 mmHg`,
  };
  Object.entries(hints).forEach(([id, txt]) => setText(id, txt));
}

/* ═══════════════════════════════════════════════════════════════
   AGGREGATE BAR
════════════════════════════════════════════════════════════════ */
function updateAggBar(stats) {
  if (!stats) return;
  state.stats.high   = Number(stats.high_alerts   || 0);
  state.stats.medium = Number(stats.medium_alerts  || 0);
  state.stats.low    = Number(stats.low_records    || 0);
  state.stats.total  = Number(stats.total_records  || 0);

  document.getElementById('agg-high').textContent   = state.stats.high;
  document.getElementById('agg-medium').textContent = state.stats.medium;
  document.getElementById('agg-low').textContent    = state.stats.low;
  document.getElementById('agg-total').textContent  = state.stats.total;
  document.getElementById('agg-updated').textContent = stats.last_updated
    ? fmtTime(stats.last_updated)
    : '--:--:--';

  updateDonut();
}

/* ═══════════════════════════════════════════════════════════════
   DONUT CHART
════════════════════════════════════════════════════════════════ */
function updateDonut() {
  const ch = state.charts.donut;
  if (!ch) return;
  ch.data.datasets[0].data = [state.stats.high, state.stats.medium, state.stats.low];
  ch.update();

  // Legend values
  const items = document.querySelectorAll('.donut-legend-val');
  if (items[0]) items[0].textContent = state.stats.high;
  if (items[1]) items[1].textContent = state.stats.medium;
  if (items[2]) items[2].textContent = state.stats.low;
}

function buildDonutLegend() {
  const container = document.getElementById('donutLegend');
  if (!container) return;
  const entries = [
    { label: 'HIGH',   color: COLORS.high,   valId: 'dl-high'   },
    { label: 'MEDIUM', color: COLORS.medium, valId: 'dl-medium' },
    { label: 'LOW',    color: COLORS.low,    valId: 'dl-low'    },
  ];
  container.innerHTML = entries.map(e => `
    <div class="donut-legend-item">
      <span class="donut-legend-dot" style="background:${e.color}"></span>
      <span class="donut-legend-label">${e.label}</span>
      <span class="donut-legend-val" id="${e.valId}">0</span>
    </div>
  `).join('');
}

/* ═══════════════════════════════════════════════════════════════
   ALERTS PANEL
════════════════════════════════════════════════════════════════ */
function renderAlerts(records) {
  const container = document.getElementById('alertsList');
  if (!container) return;

  if (!records || records.length === 0) {
    container.innerHTML = '<p class="panel__empty">No alerts detected yet.</p>';
    return;
  }

  container.innerHTML = records.slice(0, 50).map(rec => {
    const sev = rec.severity || 'LOW';
    const sevBg = sev === 'HIGH'
      ? COLORS.high
      : sev === 'MEDIUM' ? COLORS.medium : COLORS.low;
    return `
    <div class="alert-item">
      <div class="alert-item__stripe alert-item__stripe--${sev}"></div>
      <div class="alert-item__content">
        <div class="alert-item__row1">
          <span class="alert-item__patient">Patient ${rec.patient_id || '--'}</span>
          <span class="alert-item__time">${fmtDateTime(rec.timestamp)}</span>
        </div>
        <div class="alert-item__vitals">
          HR ${Number(rec.heart_rate).toFixed(1)} bpm &nbsp;|&nbsp;
          SpO₂ ${Number(rec.spo2).toFixed(1)} % &nbsp;|&nbsp;
          Temp ${Number(rec.temperature).toFixed(2)} °C &nbsp;|&nbsp;
          BP ${Number(rec.blood_pressure).toFixed(1)} mmHg
        </div>
        <div class="alert-item__badge-row">
          <span class="severity-badge ${sev}">${sev}</span>
          <span class="alert-item__score">Score: ${Number(rec.anomaly_score).toFixed(4)}</span>
        </div>
      </div>
    </div>`;
  }).join('');
}

/* ═══════════════════════════════════════════════════════════════
   HISTORY TABLE
════════════════════════════════════════════════════════════════ */
function renderHistoryTable(records) {
  const tbody = document.getElementById('historyBody');
  if (!tbody) return;

  if (!records || records.length === 0) {
    tbody.innerHTML = '<tr><td colspan="8" class="table-empty">No records found.</td></tr>';
    return;
  }

  tbody.innerHTML = records.map(r => {
    const sev = r.severity || 'LOW';
    return `<tr class="row-${sev}">
      <td>${r.patient_id || '--'}</td>
      <td>${fmtDateTime(r.timestamp)}</td>
      <td>${Number(r.heart_rate).toFixed(1)}</td>
      <td>${Number(r.spo2).toFixed(1)}</td>
      <td>${Number(r.temperature).toFixed(2)}</td>
      <td>${Number(r.blood_pressure).toFixed(1)}</td>
      <td style="color:${sev==='HIGH'?COLORS.high:sev==='MEDIUM'?COLORS.medium:COLORS.low}">${Number(r.anomaly_score).toFixed(4)}</td>
      <td><span class="severity-badge ${sev}">${sev}</span></td>
    </tr>`;
  }).join('');
}

async function loadHistory(patientId = '') {
  const url = `/api/history?limit=100${patientId ? '&patient_id=' + patientId : ''}`;
  const resp = await apiFetch(url);
  if (resp?.data) renderHistoryTable(resp.data);
}

async function loadPatients() {
  const resp = await apiFetch('/api/patients');
  if (!resp?.data) return;
  const sel = document.getElementById('patientFilter');
  if (!sel) return;
  resp.data.forEach(pid => {
    const opt = document.createElement('option');
    opt.value = pid;
    opt.textContent = pid;
    sel.appendChild(opt);
  });
}

/* ═══════════════════════════════════════════════════════════════
   SSE  –  Server-Sent Events live feed
════════════════════════════════════════════════════════════════ */
function openSSE() {
  if (state.sseActive) return;

  const sse = new EventSource(API_BASE + '/api/stream');
  state.sseActive = true;

  const statusDot   = document.querySelector('.topnav__status .status-dot');
  const statusLabel = document.querySelector('.topnav__status .status-label');

  sse.onopen = () => {
    if (statusDot)   { statusDot.className = 'status-dot status-dot--connected'; }
    if (statusLabel) { statusLabel.textContent = 'Live'; }
  };

  sse.onmessage = (event) => {
    try {
      const payload = JSON.parse(event.data);
      if (payload.error) {
        console.warn('[SSE]', payload.error);
        return;
      }

      const rec = payload.latest;
      if (rec && rec.heart_rate != null) {
        updateChartsFromRecord(rec);
        updateStatCards(rec);
      }

      if (payload.stats) {
        updateAggBar(payload.stats);
      }
    } catch (e) {
      console.error('[SSE parse]', e);
    }
  };

  sse.onerror = () => {
    state.sseActive = false;
    if (statusDot)   { statusDot.className = 'status-dot status-dot--error'; }
    if (statusLabel) { statusLabel.textContent = 'Reconnecting…'; }
    sse.close();
    setTimeout(openSSE, 4000);   // retry after 4 s
  };
}

/* ═══════════════════════════════════════════════════════════════
   POLLING  ─  alerts + stats fallback / refresh
════════════════════════════════════════════════════════════════ */
async function pollAnomalies() {
  const resp = await apiFetch('/api/anomalies?severity=MEDIUM&limit=50');
  if (resp?.data) renderAlerts(resp.data);
}

async function pollStats() {
  const resp = await apiFetch('/api/stats');
  if (resp?.data) updateAggBar(resp.data);
}

/* ═══════════════════════════════════════════════════════════════
   BOOTSTRAP  ─  historical data on first load
════════════════════════════════════════════════════════════════ */
async function bootstrap() {
  // Load last 60 records to pre-populate charts
  const histResp = await apiFetch('/api/history?limit=60');
  if (histResp?.data) {
    const records = [...histResp.data].reverse(); // oldest first
    records.forEach(rec => {
      pushToBuffer(buf.labels, fmtTime(rec.timestamp), CHART_MAX_POINTS);
      pushToBuffer(buf.hr,    rec.heart_rate,    CHART_MAX_POINTS);
      pushToBuffer(buf.spo2,  rec.spo2,          CHART_MAX_POINTS);
      pushToBuffer(buf.temp,  rec.temperature,   CHART_MAX_POINTS);
      pushToBuffer(buf.bp,    rec.blood_pressure,CHART_MAX_POINTS);
      pushToBuffer(buf.score, rec.anomaly_score, CHART_MAX_POINTS);
    });

    ['hr','spo2','temp','bp','score'].forEach(key => {
      const ch = state.charts[key];
      if (!ch) return;
      ch.data.labels            = [...buf.labels];
      ch.data.datasets[0].data  = [...buf[key]];
      ch.update();
    });

    if (records.length) {
      updateStatCards(records[records.length - 1]);
    }

    renderHistoryTable(histResp.data);
  }

  await Promise.all([pollAnomalies(), pollStats()]);
  await loadPatients();
}

/* ═══════════════════════════════════════════════════════════════
   EVENT LISTENERS
════════════════════════════════════════════════════════════════ */
document.getElementById('clearAlertsBtn')?.addEventListener('click', () => {
  const el = document.getElementById('alertsList');
  if (el) el.innerHTML = '<p class="panel__empty">Alerts cleared.</p>';
});

document.getElementById('refreshHistoryBtn')?.addEventListener('click', () => {
  const pid = document.getElementById('patientFilter')?.value || '';
  loadHistory(pid);
});

document.getElementById('patientFilter')?.addEventListener('change', (e) => {
  loadHistory(e.target.value);
});

/* ═══════════════════════════════════════════════════════════════
   MAIN
════════════════════════════════════════════════════════════════ */
document.addEventListener('DOMContentLoaded', async () => {
  initCharts();
  await bootstrap();
  openSSE();

  // Polling fallbacks (also work when SSE is unavailable)
  setInterval(pollAnomalies, POLL_INTERVAL_MS);
  setInterval(pollStats,     POLL_INTERVAL_MS);
});
