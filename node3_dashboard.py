import streamlit as st
import requests
import time
import pandas as pd
import os

NODE2_URL = os.getenv("NODE2_URL", "http://127.0.0.1:5002")

st.set_page_config(
    page_title="Ad Attribution — Stream Monitor",
    page_icon="⬡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ── GLOBAL CSS ──────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;600;800&display=swap');

:root {
    --bg:        #080c10;
    --surface:   #0d1117;
    --border:    #1a2332;
    --accent:    #00d4ff;
    --accent2:   #7c3aed;
    --green:     #00ff88;
    --amber:     #ffb800;
    --red:       #ff4757;
    --text:      #e2e8f0;
    --muted:     #4a5568;
    --mono:      'Space Mono', monospace;
    --display:   'Syne', sans-serif;
}

/* ── Base ── */
html, body, .stApp {
    background: var(--bg) !important;
    color: var(--text) !important;
    font-family: var(--display) !important;
}
.stApp { background: var(--bg) !important; }
[data-testid="stAppViewContainer"] { background: var(--bg) !important; }
[data-testid="stHeader"] { background: transparent !important; }
section[data-testid="stSidebar"] { display: none; }

/* hide default streamlit chrome */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 1.5rem 2rem 2rem !important; max-width: 100% !important; }

/* ── Markdown & text ── */
h1,h2,h3,h4,p,div,span,label { font-family: var(--display) !important; }
.stMarkdown p { color: var(--text); }

/* ── Grid scanlines overlay ── */
.stApp::before {
    content: '';
    position: fixed; inset: 0; pointer-events: none; z-index: 0;
    background-image:
        linear-gradient(rgba(0,212,255,.015) 1px, transparent 1px),
        linear-gradient(90deg, rgba(0,212,255,.015) 1px, transparent 1px);
    background-size: 40px 40px;
}

/* ── KPI card ── */
.kpi-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.25rem 1.5rem;
    position: relative;
    overflow: hidden;
    transition: border-color .2s;
}
.kpi-card::before {
    content: '';
    position: absolute; top: 0; left: 0;
    width: 100%; height: 2px;
}
.kpi-card.accent::before  { background: linear-gradient(90deg, var(--accent), transparent); }
.kpi-card.green::before   { background: linear-gradient(90deg, var(--green), transparent); }
.kpi-card.amber::before   { background: linear-gradient(90deg, var(--amber), transparent); }
.kpi-card.red::before     { background: linear-gradient(90deg, var(--red),   transparent); }
.kpi-card.purple::before  { background: linear-gradient(90deg, var(--accent2), transparent); }

.kpi-label {
    font-family: var(--mono) !important;
    font-size: .65rem !important;
    letter-spacing: .15em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: .5rem;
}
.kpi-value {
    font-family: var(--mono) !important;
    font-size: 2rem !important;
    font-weight: 700;
    line-height: 1;
    margin-bottom: .25rem;
}
.kpi-sub {
    font-family: var(--mono) !important;
    font-size: .7rem !important;
    color: var(--muted);
}
.kpi-card.accent .kpi-value { color: var(--accent); }
.kpi-card.green  .kpi-value { color: var(--green);  }
.kpi-card.amber  .kpi-value { color: var(--amber);  }
.kpi-card.red    .kpi-value { color: var(--red);    }
.kpi-card.purple .kpi-value { color: var(--accent2);}

/* ── Section header ── */
.section-header {
    display: flex; align-items: center; gap: .75rem;
    margin: 1.75rem 0 1rem;
}
.section-tag {
    font-family: var(--mono) !important;
    font-size: .6rem; letter-spacing: .2em; text-transform: uppercase;
    color: var(--accent); background: rgba(0,212,255,.08);
    border: 1px solid rgba(0,212,255,.2);
    padding: .2rem .6rem; border-radius: 4px;
}
.section-title {
    font-family: var(--display) !important;
    font-size: 1.1rem; font-weight: 600; color: var(--text);
}
.section-line {
    flex: 1; height: 1px;
    background: linear-gradient(90deg, var(--border), transparent);
}

/* ── Attribution table ── */
.attr-table { width: 100%; border-collapse: collapse; }
.attr-table td {
    padding: .65rem .9rem;
    font-family: var(--mono) !important;
    font-size: .8rem;
    border-bottom: 1px solid var(--border);
}
.attr-table tr:last-child td { border-bottom: none; }
.attr-table .state { color: var(--muted); }
.attr-table .val   { text-align: right; font-weight: 700; }
.attr-table .dot   {
    display: inline-block; width: 8px; height: 8px;
    border-radius: 50%; margin-right: .5rem; vertical-align: middle;
}

/* ── RAM bar ── */
.ram-bar-wrap {
    background: var(--border); border-radius: 4px;
    height: 6px; margin-top: .6rem; overflow: hidden;
}
.ram-bar-fill {
    height: 100%; border-radius: 4px;
    background: linear-gradient(90deg, var(--accent2), var(--accent));
    transition: width .4s ease;
}

/* ── Live badge ── */
.live-badge {
    display: inline-flex; align-items: center; gap: .4rem;
    font-family: var(--mono) !important;
    font-size: .65rem; letter-spacing: .1em; text-transform: uppercase;
    color: var(--green); background: rgba(0,255,136,.08);
    border: 1px solid rgba(0,255,136,.25);
    padding: .2rem .7rem; border-radius: 20px;
}
.live-dot {
    width: 6px; height: 6px; border-radius: 50%;
    background: var(--green);
    animation: pulse 1.4s ease-in-out infinite;
}
@keyframes pulse {
    0%,100% { opacity: 1; transform: scale(1); }
    50%      { opacity: .4; transform: scale(.7); }
}

/* ── Page header ── */
.page-header {
    display: flex; justify-content: space-between; align-items: flex-start;
    padding-bottom: 1.25rem;
    border-bottom: 1px solid var(--border);
    margin-bottom: .5rem;
}
.page-title {
    font-family: var(--display) !important;
    font-size: 1.6rem; font-weight: 800; color: var(--text);
    letter-spacing: -.02em; line-height: 1.1;
}
.page-subtitle {
    font-family: var(--mono) !important;
    font-size: .7rem; color: var(--muted);
    margin-top: .35rem; letter-spacing: .05em;
}
.header-right { text-align: right; }
.tick-counter {
    font-family: var(--mono) !important;
    font-size: .7rem; color: var(--muted);
}

/* ── Chart container ── */
.chart-wrap {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1rem 1.25rem .5rem;
}
.chart-title {
    font-family: var(--mono) !important;
    font-size: .65rem; letter-spacing: .15em; text-transform: uppercase;
    color: var(--muted); margin-bottom: .75rem;
}

/* streamlit chart overrides */
[data-testid="stVegaLiteChart"] canvas,
[data-testid="stArrowVegaLiteChart"] { border-radius: 6px; }
.js-plotly-plot, .plotly { background: transparent !important; }

/* Override streamlit metric widget remnants */
[data-testid="metric-container"] { display: none !important; }
[data-testid="stHorizontalBlock"] > div { gap: 1rem !important; }
</style>
""", unsafe_allow_html=True)

# ── SESSION STATE ────────────────────────────────────────────────────────────
for key in ["history_match_rate", "history_latency", "history_ram_records", "time_ticks"]:
    if key not in st.session_state:
        st.session_state[key] = []

# ── HELPERS ─────────────────────────────────────────────────────────────────
def kpi(label, value, sub, variant="accent"):
    return f"""
<div class="kpi-card {variant}">
  <div class="kpi-label">{label}</div>
  <div class="kpi-value">{value}</div>
  <div class="kpi-sub">{sub}</div>
</div>"""

def section(tag, title):
    st.markdown(f"""
<div class="section-header">
  <span class="section-tag">{tag}</span>
  <span class="section-title">{title}</span>
  <div class="section-line"></div>
</div>""", unsafe_allow_html=True)

# ── CHART THEME ──────────────────────────────────────────────────────────────
CHART_CFG = dict(
    use_container_width=True,
    height=180,
)
def styled_chart(df, color):
    st.markdown('<div class="chart-wrap">', unsafe_allow_html=True)
    st.line_chart(df, color=color, **CHART_CFG)
    st.markdown('</div>', unsafe_allow_html=True)

# ── MAIN LOOP ────────────────────────────────────────────────────────────────
placeholder = st.empty()
tick = 0

while True:
    try:
        response = requests.get(f"{NODE2_URL}/get_metrics", timeout=1)
        data = response.json()
        node_online = True
    except Exception:
        data = {
            "match_rate_percentage": 0.0, "avg_processing_latency_ms": 0.0,
            "buffer_ram_usage_records": 0, "current_ram_bytes": 0,
            "estimated_ram_1h_mb": 0.0, "successful_matches": 0,
            "late_clicks": 0, "missed_clicks": 0,
            "total_clicks": 0, "total_impressions": 0,
        }
        node_online = False

    tick += 1
    st.session_state.time_ticks.append(tick)
    st.session_state.history_match_rate.append(data["match_rate_percentage"])
    st.session_state.history_latency.append(data["avg_processing_latency_ms"])
    st.session_state.history_ram_records.append(data["buffer_ram_usage_records"])

    WINDOW = 60
    if len(st.session_state.time_ticks) > WINDOW:
        for k in ["time_ticks","history_match_rate","history_latency","history_ram_records"]:
            st.session_state[k].pop(0)

    # ── RAM bar pct (cap at 100%) ──
    ram_pct = min(100, (data["estimated_ram_1h_mb"] / 10) * 100) if data["estimated_ram_1h_mb"] else 0

    # ── Node status badge ──
    if node_online:
        status_html = '<span class="live-badge"><span class="live-dot"></span>Node 2 — Online</span>'
    else:
        status_html = '<span class="live-badge" style="color:#ff4757;border-color:rgba(255,71,87,.25);background:rgba(255,71,87,.08)"><span class="live-dot" style="background:#ff4757"></span>Node 2 — Offline</span>'

    with placeholder.container():

        # ── PAGE HEADER ──
        st.markdown(f"""
<div class="page-header">
  <div>
    <div class="page-title">Ad-Click Attribution</div>
    <div class="page-subtitle">Distributed Stream Monitor · Symmetric Hash Join · Event-Time Window</div>
  </div>
  <div class="header-right">
    {status_html}
    <div class="tick-counter" style="margin-top:.5rem">tick #{tick} · 1s refresh</div>
  </div>
</div>""", unsafe_allow_html=True)

        # ══ SECTION 1: KPIs ══════════════════════════════════════════════════
        section("01", "Traffic & Latency")

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.markdown(kpi(
                "Match Rate",
                f"{data['match_rate_percentage']}%",
                f"{data['successful_matches']} matched / {data['total_clicks']} clicks",
                "green"
            ), unsafe_allow_html=True)
        with k2:
            st.markdown(kpi(
                "Avg Latency",
                f"{data['avg_processing_latency_ms']} ms",
                "per event end-to-end",
                "accent"
            ), unsafe_allow_html=True)
        with k3:
            st.markdown(kpi(
                "Impressions",
                f"{data['total_impressions']:,}",
                "total received",
                "purple"
            ), unsafe_allow_html=True)
        with k4:
            st.markdown(kpi(
                "Clicks",
                f"{data['total_clicks']:,}",
                "total received",
                "amber"
            ), unsafe_allow_html=True)

        # ══ SECTION 2: COST MODEL ════════════════════════════════════════════
        section("02", "Distributed Cost Model  —  size(R) = card(R) × length(R)")

        r1, r2, r3 = st.columns(3)
        with r1:
            st.markdown(kpi(
                "Current Buffer RAM",
                f"{data['current_ram_bytes']:,}",
                f"Bytes  ·  {data['buffer_ram_usage_records']} unjoined records",
                "accent"
            ), unsafe_allow_html=True)
        with r2:
            st.markdown(f"""
<div class="kpi-card amber">
  <div class="kpi-label">Projected RAM — 1h Window</div>
  <div class="kpi-value">~{data['estimated_ram_1h_mb']} MB</div>
  <div class="kpi-sub">λ × W × α × record_size  (Mục 4.4.2)</div>
  <div class="ram-bar-wrap"><div class="ram-bar-fill" style="width:{ram_pct:.1f}%"></div></div>
</div>""", unsafe_allow_html=True)
        with r3:
            st.markdown(kpi(
                "Evicted Impressions",
                f"{data['missed_clicks']}",
                "window expired before click arrived",
                "red"
            ), unsafe_allow_html=True)

        st.markdown("<div style='height:.75rem'></div>", unsafe_allow_html=True)

        # ══ SECTION 3: ATTRIBUTION TABLE + CHARTS ════════════════════════════
        section("03", "Attribution Results & Time-Series")

        left, right = st.columns([1, 2])

        with left:
            total_attributed = data["successful_matches"] + data["late_clicks"] + data["missed_clicks"]
            pct_match = (data["successful_matches"] / total_attributed * 100) if total_attributed else 0
            pct_late  = (data["late_clicks"]        / total_attributed * 100) if total_attributed else 0
            pct_miss  = (data["missed_clicks"]       / total_attributed * 100) if total_attributed else 0

            st.markdown(f"""
<div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:1.25rem 1.5rem;">
  <div class="kpi-label" style="margin-bottom:.9rem">Attribution Breakdown</div>
  <table class="attr-table">
    <tr>
      <td class="state"><span class="dot" style="background:var(--green)"></span>Matched ≤ 10s</td>
      <td class="val" style="color:var(--green)">{data['successful_matches']:,}</td>
      <td class="val" style="color:var(--muted);font-size:.7rem">{pct_match:.1f}%</td>
    </tr>
    <tr>
      <td class="state"><span class="dot" style="background:var(--amber)"></span>Late Click &gt; 10s</td>
      <td class="val" style="color:var(--amber)">{data['late_clicks']:,}</td>
      <td class="val" style="color:var(--muted);font-size:.7rem">{pct_late:.1f}%</td>
    </tr>
    <tr>
      <td class="state"><span class="dot" style="background:var(--red)"></span>Evicted (unmatched)</td>
      <td class="val" style="color:var(--red)">{data['missed_clicks']:,}</td>
      <td class="val" style="color:var(--muted);font-size:.7rem">{pct_miss:.1f}%</td>
    </tr>
  </table>

  <div style="margin-top:1.2rem">
    <div class="kpi-label" style="margin-bottom:.5rem">Match composition</div>
    <div style="display:flex;height:6px;border-radius:4px;overflow:hidden;gap:2px">
      <div style="flex:{pct_match};background:var(--green);border-radius:4px 0 0 4px;transition:flex .4s"></div>
      <div style="flex:{pct_late};background:var(--amber);transition:flex .4s"></div>
      <div style="flex:{pct_miss};background:var(--red);border-radius:0 4px 4px 0;transition:flex .4s"></div>
    </div>
  </div>
</div>""", unsafe_allow_html=True)

        with right:
            df_mr = pd.DataFrame({
                "t": st.session_state.time_ticks,
                "Match Rate (%)": st.session_state.history_match_rate,
            }).set_index("t")

            df_combo = pd.DataFrame({
                "t": st.session_state.time_ticks,
                "Latency (ms)": st.session_state.history_latency,
                "Buffer records": st.session_state.history_ram_records,
            }).set_index("t")

            st.markdown('<div class="chart-wrap">', unsafe_allow_html=True)
            st.markdown('<div class="chart-title">Match Rate trend (%)</div>', unsafe_allow_html=True)
            st.line_chart(df_mr, color=["#00ff88"], use_container_width=True, height=140)
            st.markdown('</div>', unsafe_allow_html=True)

            st.markdown("<div style='height:.6rem'></div>", unsafe_allow_html=True)

            st.markdown('<div class="chart-wrap">', unsafe_allow_html=True)
            st.markdown('<div class="chart-title">Latency (ms) · Buffer records</div>', unsafe_allow_html=True)
            st.line_chart(df_combo, color=["#00d4ff", "#ffb800"], use_container_width=True, height=140)
            st.markdown('</div>', unsafe_allow_html=True)

    time.sleep(1)