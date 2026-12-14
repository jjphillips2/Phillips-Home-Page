# Waiver Wire Finds that Won't Break the Bank

> **Status:** Launching Dec 16, 2026, just in time for Week 15 waivers.

## The Problem

Which waiver wire players are worth spending on as the fantasy playoffs loom?

## Why It Matters

Fantasy apps like Sleeper give each manager a finite FAAB (free agent acquisition budget) to bid on players week by week. Early in the year, spending big to patch a lineup hit by injuries is barely a concern since there's plenty of budget left. However, as the playoffs approach, team managers have to be more selective on how they spend their money.

The same logic applies to leagues with a traditional waiver wire order. Going all in on one player sends you to the back of the line, with no hope of recovering a lineup if that player busts.

## What It Does

The Waiver Wire Board is a Streamlit app that ranks the players most likely still available in your league, so you can see who is worth a bid before your playoff matchups. Enter your Sleeper username and pick one of your leagues to see your league's real waiver wire along with how much FAAB you have left (or your waiver position in a rolling waiver league). You can also paste a league ID, or just set the league and roster size to estimate who's already taken. From there you can filter by position and injury status, change the look-back window and fantasy playoff weeks, and adjust the score weights yourself.

<!-- Live app: add the Streamlit Community Cloud link here -->
<!-- Screenshot: add a screenshot of the board here -->

## How the Score Works

Every metric is z-scored **within position** over the look-back window (4 weeks by default), so a WR is only compared to other WRs. The metrics roll up into five groups, and each group gets a weight:

| Group | Default weight | What goes in it |
|-------|----------------|-----------------|
| Opportunity | 40% | Snap %, target share, air yards share, WOPR (WR/TE); carry share and total opportunity share (RB); rushing share (QB) |
| Expected points | 25% | xFP: what a player's volume is usually worth in half-PPR |
| Trend | 15% | Change in snap % and xFP vs. the weeks before the window |
| Matchups | 15% | Average points the fantasy playoff opponents allow to the position (bye weeks count as zero) |
| Efficiency | 5% | EPA per opportunity |

A few details worth calling out:

- **xFP** comes from a regression of weekly half-PPR points on usage (carries, targets, air yards, and pass attempts for QBs), fit by position on the **two prior seasons**. Fitting on past seasons keeps this year's luck from leaking into what "normal" volume is worth.
- **Opportunity gets the biggest weight on purpose.** Volume is stickier week to week than efficiency, which is why efficiency only gets 5%.
- **Buy low flag:** players with above-median xFP for their position who are scoring 2+ points per game under it. Their volume says they're due.

## Data

| Source | What | Frequency |
|--------|------|-----------|
| [nflverse](https://github.com/nflverse/nflverse-data) bulk NFL data | Weekly player stats, snap counts, schedules, and injury reports | Weekly |
| [Sleeper API](https://docs.sleeper.com/) | Live injury status, trending adds (last 48 hours), and league rosters | Live |

## Limitations

- A 4-week window is a small sample, so one big game or a short injury absence can swing a player's numbers.
- Without a Sleeper league ID, who's rostered is only an estimate based on season points and roster size.
- Scoring is half-PPR only.

## Repo Structure

```
Fantasy_Playoffs/
├── waiver_app.py       # Streamlit app
├── waiver_metrics.py   # data loading, metrics, and scoring
├── theme.py            # dashboard styling (dark glass theme, KPI tiles, chart style)
├── .streamlit/config.toml  # Streamlit color theme
├── data/cache/         # auto-downloaded data (gitignored)
├── requirements.txt
└── README.md
```

## How to Run

```bash
git clone https://github.com/jjphillips2/Phillips-Home-Page.git
cd Phillips-Home-Page/Fantasy_Playoffs
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run waiver_app.py
```

The data downloads automatically on the first run and is cached in `data/cache/`, so later runs load fast.

For a quick table in the terminal instead of the app: `python waiver_metrics.py`

## About

<!-- One or two lines about you, e.g. background, what you're working toward, and a link to your LinkedIn. -->

*All data is public. Views are my own.*
