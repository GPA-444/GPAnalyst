# etl/load_matches.py
# ============================================================
# ETL — Load Oracle's Elixir CSV into PostgreSQL
# Filters for target leagues only, team rows only
# ============================================================

import os
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# ============================================================
# Config
# ============================================================

load_dotenv()

DB_URL = (
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
    f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

# Path to your CSV file
CSV_PATH = "data/raw/2026_Oracles_Elixir.csv"

# Target leagues — adjust if Oracle's Elixir uses different names
# Run the script once with PRINT_LEAGUES = True to see all available league names
TARGET_LEAGUES = ["LFL", "NL", "NLC", "LES", "LEC"]
PRINT_LEAGUES = False

# ============================================================
# Extract
# ============================================================

print("Loading CSV...")
df = pd.read_csv(CSV_PATH, low_memory=False)
print(f"  Total rows loaded: {len(df)}")

if PRINT_LEAGUES:
    print("\nAll leagues in the CSV:")
    print(sorted(df["league"].dropna().unique().tolist()))
    print("\nSet PRINT_LEAGUES = False and update TARGET_LEAGUES, then re-run.")
    exit()

# ============================================================
# Filter
# ============================================================

# Keep team rows only (participantid 100 and 200 are team summary rows)
# Oracle's Elixir uses participantid 100/200 for team aggregates
df_teams = df[df["participantid"].isin([100, 200])].copy()
print(f"  Team rows only: {len(df_teams)}")

# Filter for target leagues
df_teams = df_teams[df_teams["league"].isin(TARGET_LEAGUES)].copy()
print(f"  After league filter: {len(df_teams)}")

if len(df_teams) == 0:
    print("\nWARNING: No rows found after league filter.")
    print("Set PRINT_LEAGUES = True and re-run to check available league names.")
    exit()

# ============================================================
# Transform — map Oracle's Elixir columns to our schema
# ============================================================

def safe_int(series):
    """Convert to nullable integer, handling NaN."""
    return pd.to_numeric(series, errors="coerce").astype("Int64")

def safe_float(series):
    return pd.to_numeric(series, errors="coerce")

matches = pd.DataFrame()

matches["game_id"]        = df_teams["gameid"].astype(str)
matches["date"]           = pd.to_datetime(df_teams["date"], errors="coerce").dt.date
matches["patch"]          = df_teams["patch"].astype(str)
matches["league"]         = df_teams["league"].astype(str)
matches["split"]          = df_teams["split"].astype(str)
matches["team_name"]      = df_teams["teamname"].astype(str)
matches["side"]           = df_teams["side"].astype(str)
matches["result"]         = safe_int(df_teams["result"])
matches["game_duration"]  = safe_int(df_teams["gamelength"])

# Early game
matches["gold_diff_10"]   = safe_int(df_teams["golddiffat10"])
matches["gold_diff_15"]   = safe_int(df_teams["golddiffat15"])
matches["xp_diff_10"]     = safe_int(df_teams["xpdiffat10"])
matches["xp_diff_15"]     = safe_int(df_teams["xpdiffat15"])
matches["first_blood"]    = safe_int(df_teams["firstblood"])
matches["first_tower"]    = safe_int(df_teams["firsttower"])

# Objectives
matches["dragons"]        = safe_int(df_teams["dragons"])
matches["barons"]         = safe_int(df_teams["barons"])
matches["heralds"]        = safe_int(df_teams["heralds"])
matches["void_grubs"]     = safe_int(df_teams["void_grubs"])

# Opponent name: find the other team in the same game
# We'll compute this after building the base dataframe
matches["opponent"]       = ""

print(f"\nTransformed dataframe shape: {matches.shape}")

# ============================================================
# Add opponent name
# ============================================================

print("Computing opponent names...")

# Build a lookup: game_id -> {Blue: teamname, Red: teamname}
opponent_map = (
    matches[["game_id", "side", "team_name"]]
    .set_index(["game_id", "side"])["team_name"]
    .unstack("side")
    .rename(columns={"Blue": "blue_team", "Red": "red_team"})
)

def get_opponent(row):
    try:
        game = opponent_map.loc[row["game_id"]]
        if row["side"] == "Blue":
            return game["red_team"]
        else:
            return game["blue_team"]
    except Exception:
        return ""

matches["opponent"] = matches.apply(get_opponent, axis=1)

# ============================================================
# Load into PostgreSQL
# ============================================================

print("\nConnecting to PostgreSQL...")
engine = create_engine(DB_URL)

# Clear existing data for target leagues before inserting
with engine.begin() as conn:
    for league in TARGET_LEAGUES:
        conn.execute(
            text("DELETE FROM matches WHERE league = :league"),
            {"league": league}
        )
    print(f"  Cleared existing rows for leagues: {TARGET_LEAGUES}")

print("Inserting rows...")
matches.to_sql(
    name="matches",
    con=engine,
    if_exists="append",
    index=False,
    method="multi",
    chunksize=500
)

# ============================================================
# Verify
# ============================================================

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT league, COUNT(*) as games
        FROM matches
        GROUP BY league
        ORDER BY league
    """))
    print("\nRows inserted per league:")
    for row in result:
        print(f"  {row.league}: {row.games} team-game rows")

print("\nETL complete.")