# etl/compute_kpis.py
# ============================================================
# Module 1 — Compute Team KPIs from raw matches
# Writes aggregated + normalized scores into team_kpis table
# ============================================================

import os
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# ============================================================
# Config
# ============================================================



load_dotenv()

# If .env still causes issues, hardcode like in load_matches.py
DB_URL = (
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
    f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

# Leagues to compute KPIs for
TARGET_LEAGUES = ["LEC", "LES", "LFL", "NL", "NLC"]

# Rolling window — set to None to use all games
LAST_N_GAMES = None  # e.g. 10 for last 10 games only

# ============================================================
# Load raw matches from PostgreSQL
# ============================================================

print("Connecting to PostgreSQL...")
engine = create_engine(DB_URL)

query = """
    SELECT *
    FROM matches
    WHERE league = ANY(:leagues)
    ORDER BY team_name, date
"""

with engine.connect() as conn:
    df = pd.read_sql(
        text(query),
        conn,
        params={"leagues": TARGET_LEAGUES}
    )

print(f"Loaded {len(df)} rows from matches table.")

# ============================================================
# Optional: keep only last N games per team
# ============================================================

if LAST_N_GAMES is not None:
    df = (
        df.sort_values("date", ascending=False)
        .groupby("team_name")
        .head(LAST_N_GAMES)
        .reset_index(drop=True)
    )
    print(f"Filtered to last {LAST_N_GAMES} games per team.")

# ============================================================
# Aggregate raw stats per team
# ============================================================

print("Aggregating stats per team...")

def agg_team(group):
    total = len(group)
    blue = group[group["side"] == "Blue"]
    red  = group[group["side"] == "Red"]

    return pd.Series({
        "games_played":      total,

        # Win rates
        "win_rate":          group["result"].mean(),
        "win_rate_blue":     blue["result"].mean() if len(blue) > 0 else np.nan,
        "win_rate_red":      red["result"].mean()  if len(red)  > 0 else np.nan,

        # Early game averages
        "avg_gold_diff_10":  group["gold_diff_10"].mean(),
        "avg_gold_diff_15":  group["gold_diff_15"].mean(),
        "avg_xp_diff_10":    group["xp_diff_10"].mean(),
        "avg_xp_diff_15":    group["xp_diff_15"].mean(),
        "first_blood_rate":  group["first_blood"].mean(),
        "first_tower_rate":  group["first_tower"].mean(),

        # Objective averages
        "dragon_rate":       group["dragons"].mean(),
        "baron_rate":        group["barons"].mean(),
        "herald_rate":       group["heralds"].mean(),
    })

kpis = (
    df.groupby(["team_name", "league"])
    .apply(agg_team, include_groups=False)
    .reset_index()
)

# Side Preference Score
kpis["sps"] = kpis["win_rate_blue"] - kpis["win_rate_red"]

print(f"Aggregated {len(kpis)} teams.")

# ============================================================
# Z-score normalization (within each league sample)
# ============================================================

print("Computing z-scores...")

def zscore(series):
    """Safe z-score: returns 0 if std is 0 or series is empty."""
    std = series.std()
    mean = series.mean()
    if std == 0 or pd.isna(std):
        return pd.Series([0.0] * len(series), index=series.index)
    return (series - mean) / std

# Normalize within each league
def normalize_league(group):
    group = group.copy()
    group["z_gold_diff_15"]   = zscore(group["avg_gold_diff_15"])
    group["z_first_blood"]    = zscore(group["first_blood_rate"])
    group["z_first_tower"]    = zscore(group["first_tower_rate"])
    group["z_dragon"]         = zscore(group["dragon_rate"])
    group["z_baron"]          = zscore(group["baron_rate"])
    group["z_herald"]         = zscore(group["herald_rate"])
    return group

kpis = (
    kpis.groupby("league", group_keys=False)
    .apply(normalize_league)
    .reset_index(drop=True)
)

# Composite scores
kpis["egr"] = kpis["z_gold_diff_15"] + kpis["z_first_blood"] + kpis["z_first_tower"]
kpis["ocr"] = kpis["z_dragon"] + kpis["z_baron"] + kpis["z_herald"]

# ============================================================
# Add metadata columns
# ============================================================

kpis["patch"]       = None   # NULL = all patches combined
kpis["last_n_games"] = LAST_N_GAMES
kpis["updated_at"]  = pd.Timestamp.now()

# Drop intermediate z-score columns before writing
kpis = kpis.drop(columns=[
    "z_gold_diff_15", "z_first_blood", "z_first_tower",
    "z_dragon", "z_baron", "z_herald"
])

# ============================================================
# Write to team_kpis table
# ============================================================

print("Writing KPIs to PostgreSQL...")

with engine.begin() as conn:
    conn.execute(text("DELETE FROM team_kpis WHERE patch IS NULL"))

kpis.to_sql(
    name="team_kpis",
    con=engine,
    if_exists="append",
    index=False,
    method="multi",
    chunksize=500
)

# ============================================================
# Preview results
# ============================================================

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT team_name, league, games_played,
               ROUND(win_rate::numeric, 2)        AS win_rate,
               ROUND(egr::numeric, 2)             AS egr,
               ROUND(ocr::numeric, 2)             AS ocr,
               ROUND(sps::numeric, 2)             AS sps
        FROM team_kpis
        ORDER BY league, egr DESC
    """))
    print("\nTeam KPIs (sorted by league and EGR):")
    print(f"{'Team':<30} {'League':<6} {'GP':>4} {'WR':>6} {'EGR':>6} {'OCR':>6} {'SPS':>6}")
    print("-" * 65)
    for row in result:
        print(f"{str(row.team_name):<30} {str(row.league):<6} {int(row.games_played):>4} "
              f"{float(row.win_rate or 0):>6} {float(row.egr or 0):>6} {float(row.ocr or 0):>6} {float(row.sps or 0):>6}")

print("\nKPI computation complete.")
