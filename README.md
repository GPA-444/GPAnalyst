# GPAnalyst — LoL Esports Intelligence Platform

A modular data platform for analyzing professional League of Legends teams and players competing in ERL-tier leagues.

Built as a Performance Analyst portfolio targeting **LFL**, **NL** (French Div 2), **NLC**, **LES** (SuperLiga), and **LEC**.

---

## What it does

### Module 1 — Team Analysis *(complete)*
- ETL pipeline pulling data from Oracle's Elixir into PostgreSQL
- Normalized KPIs: Early Game Rating (EGR), Objective Control Rating (OCR), Side Preference Score (SPS)
- Interactive Streamlit dashboard with 4 tabs: Overview, Gold Timeline, Objectives, Side Analysis
- Filters by league, team, patch, and last N games

### Module 2 — Player Scouting *(planned)*
Identify players with similar profiles using Euclidean distance and Cosine similarity. Radar chart comparison.

### Module 3 — Draft Analysis *(planned)*
Measure draft effectiveness using champion scores (Early, Scaling, Engage, Peel). Identify meta compositions per patch.

### Module 4 — Playstyle Discovery *(planned)*
K-Means clustering to automatically discover playstyle archetypes (e.g. Roam Heavy, Vision Focus, Lane Dominant).

### Module 5 — Win Prediction *(planned)*
XGBoost model trained on 15-minute game state to predict match outcome with 80-90% target accuracy.

---

## Tech Stack

| Layer | Tools |
|---|---|
| Language | Python, SQL |
| Data | Pandas, NumPy, Scikit-Learn, SciPy |
| Database | PostgreSQL |
| Dashboard | Streamlit, Plotly |
| Versioning | Git, GitHub |

---

## Data Sources

- **Oracle's Elixir** — match and player stats for ERL leagues (2026)
- **Riot API** — match timelines for win prediction (Module 5)
- **Games of Legends** — draft history (Module 3)

---

## Project Structure

```
project_analyst/
│
├── data/
│   └── raw/              ← Oracle's Elixir CSVs (not committed)
│
├── etl/
│   ├── load_matches.py   ← Extract, clean and load match data into PostgreSQL
│   └── compute_kpis.py   ← Aggregate stats and compute normalized KPIs
│
├── dashboard/
│   └── app.py            ← Streamlit dashboard (Module 1)
│
├── .env                  ← DB credentials (not committed)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Prerequisites
- Python 3.10+
- PostgreSQL 18
- Oracle's Elixir 2026 CSV (download from https://oracleselixir.com/tools/downloads)

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure environment
Create a `.env` file in the root folder:
```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=lol_esports
DB_USER=postgres
DB_PASSWORD=yourpassword
```

### 4. Set up the database
Run `schema.sql` in pgAdmin or via psql:
```bash
psql -U postgres -d lol_esports -f schema.sql
```

### 5. Run the ETL
```bash
python etl/load_matches.py
python etl/compute_kpis.py
```

### 6. Launch the dashboard
```bash
streamlit run dashboard/app.py
```

---

## KPI Definitions

**Early Game Rating (EGR)**
```
EGR = z(GoldDiff@15) + z(FirstBloodRate) + z(FirstTowerRate)
```
All components normalized via z-score within the league sample. Higher = stronger early game relative to peers.

**Objective Control Rating (OCR)**
```
OCR = z(DragonRate) + z(BaronRate) + z(HeraldRate)
```
Higher = better objective control relative to the league.

**Side Preference Score (SPS)**
```
SPS = WinRate_BlueSide - WinRate_RedSide
```
Positive = performs better on blue side. Directly actionable for draft preparation.

---

## Author

Built by GPA — aspiring Performance Analyst targeting ERL organizations.
