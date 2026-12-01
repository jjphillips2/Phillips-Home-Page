import nflreadpy as nfl
import pandas as pd

frames = []
for yr in range(2020, 2027):
    try:
        df = nfl.load_player_stats([yr]).to_pandas()
        frames.append(df)
        print(f"{yr}: {len(df):,} rows")
    except Exception as e:
        print(f"{yr}: FAILED - {e}")

stats = pd.concat(frames, ignore_index=True)
print(stats.shape)


import os
os.makedirs("data", exist_ok=True)

# Regular season only (fantasy doesn't use NFL playoff games)
stats = stats[stats["season_type"] == "REG"]

# Skill positions
stats = stats[stats["position"].isin(["QB", "RB", "WR", "TE"])]

# Half-PPR points
stats["half_ppr"] = stats["fantasy_points_ppr"] - 0.5 * stats["receptions"].fillna(0)

keep = ["player_id", "player_display_name", "position", "team", "opponent_team",
        "season", "week", "receptions", "targets", "carries", "half_ppr"]
stats = stats[[c for c in keep if c in stats.columns]]

stats.to_parquet("data/player_weeks.parquet", index=False)
print(stats.shape)
print(stats.groupby("position")["half_ppr"].describe())



import matplotlib.pyplot as plt

fig, axes = plt.subplots(1, 4, figsize=(16, 4))
for ax, pos in zip(axes, ["QB", "RB", "WR", "TE"]):
    stats.loc[stats["position"] == pos, "half_ppr"].hist(bins=40, ax=ax)
    ax.set_title(pos)
plt.tight_layout()
plt.savefig("data/half_ppr_by_position.png")
plt.show()


top_teams = stats["team"].dropna().value_counts().head(4).index
fig, axes = plt.subplots(1, 4, figsize=(16, 4))
for ax, team in zip(axes, top_teams):
    stats.loc[stats["team"] == team, "half_ppr"].hist(bins=40, ax=ax)
    ax.set_title(team)
plt.tight_layout()
plt.savefig("data/half_ppr_by_team.png")
plt.show()


x = nfl.load_pbp([2026])

print(x.columns)