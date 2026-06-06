# dashboard/app.py
# ============================================================
# Module 1 — Team Analysis Dashboard
# ============================================================

import os
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import streamlit as st

# ============================================================
# Page config
# ============================================================

st.set_page_config(
    page_title="LoL Esports Intelligence",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================
# Custom CSS
# ============================================================

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@400;600;700&family=Inter:wght@300;400;500&display=swap');

    /* Background */
    .stApp {
        background-color: #0a0e1a;
        color: #e0e6f0;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: #0d1220;
        border-right: 1px solid #1e2a40;
    }

    /* Metric cards */
    [data-testid="stMetric"] {
        background-color: #111827;
        border: 1px solid #1e2a40;
        border-radius: 8px;
        padding: 16px;
    }

    [data-testid="stMetricValue"] {
        color: #38bdf8;
        font-family: 'Rajdhani', sans-serif;
        font-size: 2rem !important;
        font-weight: 700;
    }

    [data-testid="stMetricLabel"] {
        color: #64748b;
        font-family: 'Inter', sans-serif;
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
    }

    /* Headers */
    h1, h2, h3 {
        font-family: 'Rajdhani', sans-serif !important;
        letter-spacing: 0.04em;
    }

    h1 { color: #f0f4ff; font-size: 2.2rem !important; }
    h2 { color: #cbd5e1; font-size: 1.4rem !important; }
    h3 { color: #94a3b8; font-size: 1.1rem !important; }

    /* Dividers */
    hr { border-color: #1e2a40; }

    /* Selectbox and widgets */
    .stSelectbox label, .stSlider label, .stMultiSelect label {
        color: #64748b !important;
        font-family: 'Inter', sans-serif;
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
    }

    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        background-color: #0d1220;
        border-bottom: 1px solid #1e2a40;
        gap: 8px;
    }

    .stTabs [data-baseweb="tab"] {
        color: #64748b;
        font-family: 'Rajdhani', sans-serif;
        font-size: 1rem;
        font-weight: 600;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        border-radius: 4px 4px 0 0;
    }

    .stTabs [aria-selected="true"] {
        color: #38bdf8 !important;
        border-bottom: 2px solid #38bdf8 !important;
        background-color: transparent !important;
    }

    /* Dataframe */
    [data-testid="stDataFrame"] {
        border: 1px solid #1e2a40;
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================
# DB Connection
# ============================================================

load_dotenv()

@st.cache_resource
def get_engine():
    db_url = (
        f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
        f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
    )
    return create_engine(db_url)

# If .env still causes issues, replace the db_url line above with:
# db_url = "postgresql+psycopg2://postgres:yourpassword@localhost:5432/lol_esports"

engine = get_engine()

# ============================================================
# Load data
# ============================================================

@st.cache_data(ttl=300)
def load_kpis():
    with engine.connect() as conn:
        return pd.read_sql(text("SELECT * FROM team_kpis"), conn)

@st.cache_data(ttl=300)
def load_matches():
    with engine.connect() as conn:
        return pd.read_sql(text("SELECT * FROM matches"), conn)

kpis_df    = load_kpis()
matches_df = load_matches()

LEAGUES = sorted(matches_df["league"].dropna().unique().tolist())

# ============================================================
# Plotly theme
# ============================================================

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter", color="#94a3b8", size=12),
    title_font=dict(family="Rajdhani", color="#e0e6f0", size=18),
    legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor="#1e2a40"),
    margin=dict(l=40, r=20, t=50, b=40),
)

COLORS = {
    "primary":  "#38bdf8",
    "positive": "#34d399",
    "negative": "#f87171",
    "neutral":  "#94a3b8",
    "accent":   "#a78bfa",
}

# ============================================================
# Sidebar — Filters
# ============================================================

with st.sidebar:
    st.markdown("## ⚡ LoL Intelligence")
    st.markdown("---")

    selected_league = st.selectbox("League", LEAGUES)

    teams_in_league = sorted(
        matches_df[matches_df["league"] == selected_league]["team_name"]
        .dropna().unique().tolist()
    )
    selected_team = st.selectbox("Team", teams_in_league)

    patches_in_league = sorted(
        matches_df[matches_df["league"] == selected_league]["patch"]
        .dropna().unique().tolist(), reverse=True
    )
    selected_patches = st.multiselect(
        "Patches", patches_in_league,
        default=patches_in_league,
        help="Filter by patch. Default = all patches."
    )

    last_n = st.slider("Last N games", min_value=5, max_value=50, value=50, step=5,
                       help="Limit analysis to the most recent N games of this team.")

    st.markdown("---")
    st.markdown(
        "<span style='color:#64748b;font-size:0.7rem;'>Data: Oracle's Elixir · 2026</span>",
        unsafe_allow_html=True
    )

# ============================================================
# Filter data
# ============================================================

team_matches = matches_df[
    (matches_df["team_name"] == selected_team) &
    (matches_df["patch"].isin(selected_patches))
].sort_values("date", ascending=False).head(last_n)

league_matches = matches_df[
    (matches_df["league"] == selected_league) &
    (matches_df["patch"].isin(selected_patches))
]

team_kpi = kpis_df[kpis_df["team_name"] == selected_team]
if len(team_kpi) > 0:
    team_kpi = team_kpi.iloc[0]
else:
    team_kpi = None

# ============================================================
# Header
# ============================================================

st.markdown(f"# {selected_team}")
st.markdown(f"**{selected_league}** · {len(team_matches)} games analysed")
st.markdown("---")

# ============================================================
# Tabs
# ============================================================

tab1, tab2, tab3, tab4 = st.tabs([
    "Overview", "Gold Timeline", "Objectives", "Side Analysis"
])

# ============================================================
# TAB 1 — Overview
# ============================================================

with tab1:

    # KPI cards
    col1, col2, col3, col4, col5 = st.columns(5)

    wr   = team_matches["result"].mean()
    gp   = len(team_matches)
    egr  = float(team_kpi["egr"])  if team_kpi is not None else 0
    ocr  = float(team_kpi["ocr"])  if team_kpi is not None else 0
    sps  = float(team_kpi["sps"])  if team_kpi is not None and team_kpi["sps"] is not None else 0

    col1.metric("Win Rate",  f"{wr:.0%}")
    col2.metric("Games",     gp)
    col3.metric("EGR",       f"{egr:+.2f}", help="Early Game Rating (z-score sum, normalized within league)")
    col4.metric("OCR",       f"{ocr:+.2f}", help="Objective Control Rating (z-score sum, normalized within league)")
    col5.metric("SPS",       f"{sps:+.2f}", help="Side Preference Score = WR Blue - WR Red")

    st.markdown("---")

    # League ranking table
    st.markdown("### League Rankings")

    league_kpis = kpis_df[kpis_df["league"] == selected_league].copy()

    # Recompute rank columns
    for col in ["egr", "ocr", "win_rate"]:
        league_kpis[f"{col}_rank"] = league_kpis[col].rank(ascending=False).astype(int)

    display_cols = {
        "team_name":      "Team",
        "games_played":   "GP",
        "win_rate":       "Win Rate",
        "egr":            "EGR",
        "ocr":            "OCR",
        "sps":            "SPS",
    }

    table = league_kpis[list(display_cols.keys())].copy()
    table = table.rename(columns=display_cols)
    table["Win Rate"] = table["Win Rate"].map(lambda x: f"{x:.0%}" if pd.notna(x) else "—")
    table["EGR"]      = table["EGR"].map(lambda x: f"{x:+.2f}" if pd.notna(x) else "—")
    table["OCR"]      = table["OCR"].map(lambda x: f"{x:+.2f}" if pd.notna(x) else "—")
    table["SPS"]      = table["SPS"].map(lambda x: f"{x:+.2f}" if pd.notna(x) else "—")
    table = table.sort_values("EGR", ascending=False).reset_index(drop=True)

    # Highlight selected team
    def highlight_team(row):
        if row["Team"] == selected_team:
            return ["background-color: #1e3a5f"] * len(row)
        return [""] * len(row)

    st.dataframe(
        table.style.apply(highlight_team, axis=1),
        width='stretch',
        hide_index=True
    )

# ============================================================
# TAB 2 — Gold Timeline
# ============================================================

with tab2:
    st.markdown("### Average Gold Differential")

    checkpoints = [10, 15]
    team_avgs   = [team_matches["gold_diff_10"].mean(), team_matches["gold_diff_15"].mean()]
    league_avgs = [league_matches["gold_diff_10"].mean(), league_matches["gold_diff_15"].mean()]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=checkpoints, y=team_avgs,
        mode="lines+markers",
        name=selected_team,
        line=dict(color=COLORS["primary"], width=3),
        marker=dict(size=10, color=COLORS["primary"]),
        fill="tozeroy",
        fillcolor="rgba(56,189,248,0.08)"
    ))

    fig.add_trace(go.Scatter(
        x=checkpoints, y=league_avgs,
        mode="lines+markers",
        name=f"{selected_league} Average",
        line=dict(color=COLORS["neutral"], width=2, dash="dash"),
        marker=dict(size=8, color=COLORS["neutral"]),
    ))

    fig.add_hline(y=0, line_color="#1e2a40", line_width=1)

    fig.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Minute",
        yaxis_title="Gold Difference",
        xaxis_tickvals=[10, 15],
        xaxis_ticktext=["@10", "@15"],
        yaxis_zeroline=True,
        yaxis_zerolinecolor="#334155",
        hovermode="x unified",
    )

    st.plotly_chart(fig, width='stretch')

    # Per-game gold diff scatter
    st.markdown("### Gold Differential @15 — Per Game")

    team_matches_sorted = team_matches.sort_values("date").reset_index(drop=True)
    team_matches_sorted["game_num"] = range(1, len(team_matches_sorted) + 1)
    team_matches_sorted["color"] = team_matches_sorted["result"].map(
        {1: COLORS["positive"], 0: COLORS["negative"]}
    )
    team_matches_sorted["outcome"] = team_matches_sorted["result"].map({1: "Win", 0: "Loss"})

    fig2 = go.Figure()

    for outcome, color in [("Win", COLORS["positive"]), ("Loss", COLORS["negative"])]:
        subset = team_matches_sorted[team_matches_sorted["outcome"] == outcome]
        fig2.add_trace(go.Scatter(
            x=subset["game_num"],
            y=subset["gold_diff_15"],
            mode="markers",
            name=outcome,
            marker=dict(color=color, size=10, opacity=0.85),
            hovertemplate=f"<b>{outcome}</b><br>Game %{{x}}<br>Gold Diff @15: %{{y:+,}}<extra></extra>"
        ))

    fig2.add_hline(y=0, line_color="#334155", line_width=1)
    fig2.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Game number (chronological)",
        yaxis_title="Gold Difference @15",
    )
    st.plotly_chart(fig2, width='stretch')

# ============================================================
# TAB 3 — Objectives
# ============================================================

with tab3:
    st.markdown("### Objective Control")

    obj_cols  = ["dragons", "barons", "heralds"]
    obj_labels = ["Dragons", "Barons", "Heralds"]

    team_obj   = [team_matches[c].mean() for c in obj_cols]
    league_obj = [league_matches[c].mean() for c in obj_cols]

    fig3 = go.Figure()

    fig3.add_trace(go.Bar(
        name=selected_team,
        x=obj_labels,
        y=team_obj,
        marker_color=COLORS["primary"],
        opacity=0.9
    ))

    fig3.add_trace(go.Bar(
        name=f"{selected_league} Average",
        x=obj_labels,
        y=league_obj,
        marker_color=COLORS["neutral"],
        opacity=0.6
    ))

    fig3.update_layout(
        **PLOTLY_LAYOUT,
        barmode="group",
        yaxis_title="Average per game",
        xaxis=dict(gridcolor="#1e2a40"),
        yaxis=dict(gridcolor="#1e2a40"),
    )

    st.plotly_chart(fig3, width='stretch')

    # First objectives rates
    st.markdown("### First Objective Rates")

    col1, col2 = st.columns(2)

    fb_rate = team_matches["first_blood"].mean()
    ft_rate = team_matches["first_tower"].mean()

    with col1:
        fig_fb = go.Figure(go.Indicator(
            mode="gauge+number",
            value=round(fb_rate * 100, 1),
            title={"text": "First Blood Rate", "font": {"color": "#94a3b8", "family": "Rajdhani"}},
            number={"suffix": "%", "font": {"color": COLORS["primary"], "family": "Rajdhani", "size": 36}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": "#1e2a40"},
                "bar":  {"color": COLORS["primary"]},
                "bgcolor": "#111827",
                "bordercolor": "#1e2a40",
                "steps": [
                    {"range": [0, 40],  "color": "#1a2035"},
                    {"range": [40, 60], "color": "#1e2a40"},
                    {"range": [60, 100],"color": "#1a3050"},
                ],
                "threshold": {
                    "line": {"color": COLORS["accent"], "width": 2},
                    "thickness": 0.75,
                    "value": 50
                }
            }
        ))
        fig_fb.update_layout(paper_bgcolor="rgba(0,0,0,0)", font_color="#94a3b8",
                             height=250, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_fb, width='stretch')

    with col2:
        fig_ft = go.Figure(go.Indicator(
            mode="gauge+number",
            value=round(ft_rate * 100, 1),
            title={"text": "First Tower Rate", "font": {"color": "#94a3b8", "family": "Rajdhani"}},
            number={"suffix": "%", "font": {"color": COLORS["accent"], "family": "Rajdhani", "size": 36}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": "#1e2a40"},
                "bar":  {"color": COLORS["accent"]},
                "bgcolor": "#111827",
                "bordercolor": "#1e2a40",
                "steps": [
                    {"range": [0, 40],  "color": "#1a2035"},
                    {"range": [40, 60], "color": "#1e2a40"},
                    {"range": [60, 100],"color": "#1a1a35"},
                ],
                "threshold": {
                    "line": {"color": COLORS["primary"], "width": 2},
                    "thickness": 0.75,
                    "value": 50
                }
            }
        ))
        fig_ft.update_layout(paper_bgcolor="rgba(0,0,0,0)", font_color="#94a3b8",
                             height=250, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_ft, width='stretch')

# ============================================================
# TAB 4 — Side Analysis
# ============================================================

with tab4:
    st.markdown("### Blue Side vs Red Side")

    blue_games = team_matches[team_matches["side"] == "Blue"]
    red_games  = team_matches[team_matches["side"] == "Red"]

    col1, col2, col3 = st.columns(3)

    blue_wr = blue_games["result"].mean() if len(blue_games) > 0 else 0
    red_wr  = red_games["result"].mean()  if len(red_games)  > 0 else 0

    col1.metric("Blue Side WR", f"{blue_wr:.0%}", f"{len(blue_games)} games")
    col2.metric("Red Side WR",  f"{red_wr:.0%}",  f"{len(red_games)} games")
    col3.metric("SPS",          f"{blue_wr - red_wr:+.0%}",
                help="Positive = better on blue side")

    st.markdown("---")

    # Win rate comparison bar
    fig5 = go.Figure()

    fig5.add_trace(go.Bar(
        x=["Blue Side", "Red Side"],
        y=[blue_wr * 100, red_wr * 100],
        marker_color=[COLORS["primary"], COLORS["accent"]],
        text=[f"{blue_wr:.0%}", f"{red_wr:.0%}"],
        textposition="outside",
        textfont=dict(color="#e0e6f0", family="Rajdhani", size=16),
        width=0.4
    ))

    fig5.add_hline(y=50, line_color="#334155", line_dash="dash", line_width=1,
                   annotation_text="50%", annotation_font_color="#64748b")

    fig5.update_layout(
        **PLOTLY_LAYOUT,
        yaxis=dict(range=[0, 110], gridcolor="#1e2a40", ticksuffix="%"),
        xaxis=dict(gridcolor="rgba(0,0,0,0)"),
        showlegend=False,
    )

    st.plotly_chart(fig5, width='stretch')

    # Gold diff by side
    st.markdown("### Gold Differential @15 by Side")

    fig6 = go.Figure()

    for side, color, games in [
        ("Blue", COLORS["primary"], blue_games),
        ("Red",  COLORS["accent"],  red_games)
    ]:
        if len(games) > 0:
            games_sorted = games.sort_values("date").reset_index(drop=True)
            games_sorted["game_num"] = range(1, len(games_sorted) + 1)
            fig6.add_trace(go.Box(
                y=games["gold_diff_15"].dropna(),
                name=f"{side} Side",
                marker_color=color,
                line_color=color,
                fillcolor=color.replace(")", ", 0.15)").replace("rgb", "rgba") if "rgb" in color else color,
                boxpoints="all",
                jitter=0.3,
                pointpos=-1.5,
            ))

    fig6.add_hline(y=0, line_color="#334155", line_width=1)
    fig6.update_layout(
        **PLOTLY_LAYOUT,
        yaxis_title="Gold Difference @15",
        xaxis=dict(gridcolor="rgba(0,0,0,0)"),
    )

    st.plotly_chart(fig6, width='stretch')
