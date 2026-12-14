"""
Waiver-wire scoring for half-PPR fantasy football.

Pulls free nflverse data (weekly player stats, snap counts, schedules,
injury reports) plus live Sleeper data (injury status, trending adds,
league rosters), builds opportunity-based metrics, and ranks the players
who are most likely available on waivers.

Run directly for a quick table:   python waiver_metrics.py
Or use the Streamlit app:          streamlit run waiver_app.py
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download"
SLEEPER = "https://api.sleeper.app/v1"
CACHE_DIR = Path(__file__).resolve().parent / "data" / "cache"
SKILL = ["QB", "RB", "WR", "TE"]

# Typical number of players at each position that one team keeps rostered
# in a 15-man, 1QB half-PPR league. Scaled by roster size in the app.
ROSTERED_PER_TEAM = {"QB": 1.6, "RB": 4.6, "WR": 5.2, "TE": 1.6}

# Metrics that feed each scoring group, by position.
# Every metric is z-scored within position; a group's score is the mean
# of its metrics' z-scores.
GROUPS = {
    "Opportunity": {
        "QB": ["snap_pct", "rush_share"],
        "RB": ["opp_share", "carry_share", "target_share", "snap_pct"],
        "WR": ["wopr", "target_share", "air_yards_share", "snap_pct"],
        "TE": ["wopr", "target_share", "snap_pct"],
    },
    "Expected points": {pos: ["xfp_pg"] for pos in SKILL},
    "Trend": {pos: ["snap_trend", "xfp_trend"] for pos in SKILL},
    "Efficiency": {pos: ["epa_per_opp"] for pos in SKILL},
    "Matchups": {pos: ["playoff_matchup"] for pos in SKILL},
}
DEFAULT_WEIGHTS = {
    "Opportunity": 0.40,
    "Expected points": 0.25,
    "Trend": 0.15,
    "Efficiency": 0.05,
    "Matchups": 0.15,
}

# Injury designations (Sleeper and NFL report wording) that the app can filter out.
INJURY_STATUSES = ["Questionable", "Doubtful", "Out", "IR", "PUP", "Sus", "NA",
                   "DNP (practice)"]


# --------------------------------------------------------------------------
# Loading (cached to disk so the app stays fast)
# --------------------------------------------------------------------------

def _cached_csv(url: str, name: str, max_age_hours: float) -> pd.DataFrame:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / name
    if path.exists() and (time.time() - path.stat().st_mtime) < max_age_hours * 3600:
        return pd.read_csv(path, low_memory=False)
    df = pd.read_csv(url, low_memory=False)
    df.to_csv(path, index=False)
    return df


def load_player_weeks(season: int, max_age_hours: float = 6) -> pd.DataFrame:
    df = _cached_csv(f"{NFLVERSE}/stats_player/stats_player_week_{season}.csv",
                     f"player_week_{season}.csv", max_age_hours)
    df = df[df["season_type"] == "REG"].copy()
    df["half_ppr"] = df["fantasy_points_ppr"] - 0.5 * df["receptions"].fillna(0)
    return df


def load_snaps(season: int, max_age_hours: float = 6) -> pd.DataFrame:
    df = _cached_csv(f"{NFLVERSE}/snap_counts/snap_counts_{season}.csv",
                     f"snaps_{season}.csv", max_age_hours)
    return df[df["game_type"] == "REG"]


def load_players(max_age_hours: float = 24) -> pd.DataFrame:
    return _cached_csv(f"{NFLVERSE}/players/players.csv", "players.csv", max_age_hours)


def load_schedule(max_age_hours: float = 6) -> pd.DataFrame:
    return _cached_csv(f"{NFLVERSE}/schedules/games.csv", "games.csv", max_age_hours)


def load_injury_reports(season: int, max_age_hours: float = 6) -> pd.DataFrame:
    return _cached_csv(f"{NFLVERSE}/injuries/injuries_{season}.csv",
                       f"injuries_{season}.csv", max_age_hours)


def _get_json(url: str):
    import requests
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    return r.json()


def load_sleeper_players(max_age_hours: float = 24) -> pd.DataFrame:
    """Sleeper's full player table (~5 MB). Sleeper asks callers to pull it at most once a day."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / "sleeper_players.json"
    if path.exists() and (time.time() - path.stat().st_mtime) < max_age_hours * 3600:
        raw = pd.read_json(path, orient="index")
    else:
        data = _get_json(f"{SLEEPER}/players/nfl")
        raw = pd.DataFrame.from_dict(data, orient="index")
        raw.to_json(path, orient="index")
    raw = raw.reset_index(names="sleeper_id")
    raw["sleeper_id"] = raw["sleeper_id"].astype(str)
    raw["gsis_id"] = raw["gsis_id"].astype("string").str.strip()
    raw["espn_id"] = pd.to_numeric(raw.get("espn_id"), errors="coerce")
    return raw[["sleeper_id", "gsis_id", "espn_id", "full_name", "team", "position",
                "injury_status", "status", "search_rank"]]


def load_sleeper_trending(hours: int = 48, limit: int = 200) -> pd.DataFrame:
    data = _get_json(f"{SLEEPER}/players/nfl/trending/add?lookback_hours={hours}&limit={limit}")
    df = pd.DataFrame(data, columns=["player_id", "count"])
    return df.rename(columns={"player_id": "sleeper_id", "count": "trending_adds"}).astype(
        {"sleeper_id": str})


def load_sleeper_league(league_id: str) -> tuple[int, set[str]]:
    """Returns (number of teams, set of rostered Sleeper player IDs) for a real league."""
    league = _get_json(f"{SLEEPER}/league/{league_id}")
    rosters = _get_json(f"{SLEEPER}/league/{league_id}/rosters")
    rostered = {str(p) for r in rosters for p in (r.get("players") or [])}
    return int(league.get("total_rosters", len(rosters))), rostered


def load_sleeper_user_leagues(username: str, season: int) -> tuple[dict, pd.DataFrame]:
    """Look up a Sleeper user by username and list their NFL leagues for a season."""
    user = _get_json(f"{SLEEPER}/user/{username.strip()}")
    if not user:
        raise ValueError(f"No Sleeper user named '{username}'")
    leagues = _get_json(f"{SLEEPER}/user/{user['user_id']}/leagues/nfl/{season}") or []
    df = pd.DataFrame([{"league_id": str(lg["league_id"]), "name": lg.get("name", "Unnamed league"),
                        "total_rosters": lg.get("total_rosters")} for lg in leagues],
                      columns=["league_id", "name", "total_rosters"])
    return user, df


def load_sleeper_league_info(league_id: str, user_id: str | None = None) -> dict:
    """Everything the app needs from one league: size, rostered players, scoring,
    and (if a user is given) that user's waiver budget or waiver position."""
    league = _get_json(f"{SLEEPER}/league/{league_id}")
    rosters = _get_json(f"{SLEEPER}/league/{league_id}/rosters")
    settings = league.get("settings") or {}
    info = {
        "name": league.get("name", "League"),
        "n_teams": int(league.get("total_rosters", len(rosters))),
        "rostered": {str(p) for r in rosters for p in (r.get("players") or [])},
        "rec_points": (league.get("scoring_settings") or {}).get("rec"),
        "is_faab": settings.get("waiver_type") == 2,
        "faab_total": settings.get("waiver_budget"),
        "faab_used": None,
        "waiver_position": None,
        "owners": {},        # Sleeper player ID -> fantasy team name
        "my_players": set(),
    }
    try:
        users = _get_json(f"{SLEEPER}/league/{league_id}/users") or []
        names = {str(u["user_id"]): (u.get("metadata") or {}).get("team_name") or u.get("display_name")
                 for u in users}
    except Exception:
        names = {}
    for r in rosters:
        team_name = names.get(str(r.get("owner_id"))) or f"Team {r.get('roster_id', '?')}"
        for pid in r.get("players") or []:
            info["owners"][str(pid)] = team_name
    if user_id is not None:
        mine = next((r for r in rosters if str(r.get("owner_id")) == str(user_id)
                     or str(user_id) in [str(c) for c in (r.get("co_owners") or [])]), None)
        if mine:
            rs = mine.get("settings") or {}
            info["faab_used"] = rs.get("waiver_budget_used", 0)
            info["waiver_position"] = rs.get("waiver_position")
            info["my_players"] = {str(p) for p in (mine.get("players") or [])}
    return info


# --------------------------------------------------------------------------
# Expected fantasy points (opportunity-implied points)
# --------------------------------------------------------------------------

XFP_FEATURES = {
    "QB": ["attempts", "passing_air_yards", "carries"],
    "RB": ["carries", "targets", "receiving_air_yards"],
    "WR": ["targets", "receiving_air_yards", "carries"],
    "TE": ["targets", "receiving_air_yards"],
}


def fit_xfp(history: pd.DataFrame) -> dict[str, np.ndarray]:
    """Least-squares fit of weekly half-PPR points on usage, per position.

    Fit on prior seasons only, so the current season's luck doesn't leak in.
    The result answers: "what is this much volume usually worth?"
    """
    coefs = {}
    for pos, feats in XFP_FEATURES.items():
        d = history[history["position"] == pos]
        d = d[(d[feats].fillna(0).sum(axis=1)) > 0]
        X = np.column_stack([np.ones(len(d)), d[feats].fillna(0).to_numpy(float)])
        y = d["half_ppr"].to_numpy(float)
        coefs[pos], *_ = np.linalg.lstsq(X, y, rcond=None)
    return coefs


def apply_xfp(df: pd.DataFrame, coefs: dict[str, np.ndarray]) -> pd.Series:
    out = pd.Series(np.nan, index=df.index)
    for pos, feats in XFP_FEATURES.items():
        m = df["position"] == pos
        X = np.column_stack([np.ones(m.sum()), df.loc[m, feats].fillna(0).to_numpy(float)])
        out[m] = X @ coefs[pos]
    return out


# --------------------------------------------------------------------------
# Metric building
# --------------------------------------------------------------------------

@dataclass
class Inputs:
    weeks: pd.DataFrame          # current-season player-weeks
    history: pd.DataFrame        # prior seasons, for the xFP fit
    snaps: pd.DataFrame
    players: pd.DataFrame        # nflverse player table (ID crosswalk)
    schedule: pd.DataFrame
    injuries: pd.DataFrame       # nflverse weekly injury reports
    sleeper: pd.DataFrame | None = None
    trending: pd.DataFrame | None = None
    season: int = 2026
    notes: list[str] = field(default_factory=list)


def load_all(season: int = 2026, history_seasons: int = 2, use_sleeper: bool = True) -> Inputs:
    weeks = load_player_weeks(season)
    history = pd.concat([load_player_weeks(s, max_age_hours=24 * 30)
                         for s in range(season - history_seasons, season)], ignore_index=True)
    inp = Inputs(weeks=weeks, history=history, snaps=load_snaps(season),
                 players=load_players(), schedule=load_schedule(),
                 injuries=load_injury_reports(season), season=season)
    if use_sleeper:
        try:
            inp.sleeper = load_sleeper_players()
            inp.trending = load_sleeper_trending()
        except Exception as e:  # network down, API change, etc.
            inp.notes.append(f"Sleeper unavailable ({e}); using NFL injury reports instead.")
    return inp


def _team_week_totals(weeks: pd.DataFrame) -> pd.DataFrame:
    t = weeks.groupby(["team", "week"], as_index=False)[["carries", "targets"]].sum()
    return t.rename(columns={"carries": "team_carries", "targets": "team_targets"})


def _playoff_matchups(weeks: pd.DataFrame, schedule: pd.DataFrame, season: int,
                      playoff_weeks: list[int]) -> pd.DataFrame:
    """Average half-PPR points each defense allows per game to each position,
    then each team's average over its fantasy-playoff opponents."""
    allowed = (weeks[weeks["position"].isin(SKILL)]
               .groupby(["opponent_team", "position", "week"])["half_ppr"].sum()
               .groupby(["opponent_team", "position"]).mean()
               .rename("allowed").reset_index())
    g = schedule[(schedule["season"] == season) & (schedule["game_type"] == "REG")
                 & (schedule["week"].isin(playoff_weeks))]
    games = pd.concat([
        g[["week", "home_team", "away_team"]].rename(columns={"home_team": "team", "away_team": "opp"}),
        g[["week", "away_team", "home_team"]].rename(columns={"away_team": "team", "home_team": "opp"}),
    ])
    m = games.merge(allowed, left_on="opp", right_on="opponent_team")
    # Bye weeks inside the playoff window count as zero.
    out = (m.groupby(["team", "position"])["allowed"].sum() / len(playoff_weeks))
    return out.rename("playoff_matchup").reset_index()


def build_metrics(inp: Inputs, lookback: int = 4, playoff_weeks: list[int] | None = None,
                  min_games: int = 2) -> pd.DataFrame:
    """One row per player with every metric over the last `lookback` weeks."""
    playoff_weeks = playoff_weeks or [15, 16, 17]
    w = inp.weeks[inp.weeks["position"].isin(SKILL)].copy()
    last_week = int(w["week"].max())
    recent_cut = last_week - lookback + 1

    # Shares that need team totals
    w = w.merge(_team_week_totals(inp.weeks), on=["team", "week"], how="left")
    w["carry_share"] = w["carries"].fillna(0) / w["team_carries"].replace(0, np.nan)
    w["opp_share"] = ((w["carries"].fillna(0) + w["targets"].fillna(0))
                      / (w["team_carries"] + w["team_targets"]).replace(0, np.nan))
    w["rush_share"] = w["carry_share"]

    # Snap share (snap counts use PFR IDs; map to GSIS)
    xwalk = inp.players[["gsis_id", "pfr_id"]].dropna().drop_duplicates("pfr_id")
    s = inp.snaps.merge(xwalk, left_on="pfr_player_id", right_on="pfr_id", how="inner")
    s = s[["gsis_id", "week", "offense_pct"]].rename(columns={"gsis_id": "player_id",
                                                              "offense_pct": "snap_pct"})
    w = w.merge(s.drop_duplicates(["player_id", "week"]), on=["player_id", "week"], how="left")

    # Expected points and efficiency
    w["xfp"] = apply_xfp(w, fit_xfp(inp.history))
    opps = w["carries"].fillna(0) + w["targets"].fillna(0)
    w["epa_total"] = w["rushing_epa"].fillna(0) + w["receiving_epa"].fillna(0)
    w.loc[w["position"] == "QB", "epa_total"] += w["passing_epa"].fillna(0)
    opps = opps.where(w["position"] != "QB", opps + w["attempts"].fillna(0))
    w["opps"] = opps

    recent = w[w["week"] >= recent_cut]
    earlier = w[w["week"] < recent_cut]

    agg = recent.groupby("player_id").agg(
        name=("player_display_name", "last"),
        position=("position", "last"),
        team=("team", "last"),
        games=("week", "nunique"),
        ppg=("half_ppr", "mean"),
        volatility=("half_ppr", "std"),
        xfp_pg=("xfp", "mean"),
        snap_pct=("snap_pct", "mean"),
        target_share=("target_share", "mean"),
        air_yards_share=("air_yards_share", "mean"),
        wopr=("wopr", "mean"),
        carry_share=("carry_share", "mean"),
        rush_share=("rush_share", "mean"),
        opp_share=("opp_share", "mean"),
        epa_sum=("epa_total", "sum"),
        opp_sum=("opps", "sum"),
    )
    agg["epa_per_opp"] = agg["epa_sum"] / agg["opp_sum"].replace(0, np.nan)
    agg["fpoe_pg"] = agg["ppg"] - agg["xfp_pg"]

    season = w.groupby("player_id").agg(season_pts=("half_ppr", "sum"),
                                        season_games=("week", "nunique"))
    prior = earlier.groupby("player_id").agg(prior_snap=("snap_pct", "mean"),
                                             prior_xfp=("xfp", "mean"))
    agg = agg.join(season).join(prior)
    # Trend = recent window minus everything before it (0 if no earlier games)
    agg["snap_trend"] = (agg["snap_pct"] - agg["prior_snap"]).fillna(0)
    agg["xfp_trend"] = (agg["xfp_pg"] - agg["prior_xfp"]).fillna(0)

    agg = agg[agg["games"] >= min_games].reset_index()
    mu = _playoff_matchups(inp.weeks, inp.schedule, inp.season, playoff_weeks)
    agg = agg.merge(mu, on=["team", "position"], how="left")

    agg = _attach_status(agg, inp, last_week)
    agg.attrs["last_week"] = last_week
    return agg.drop(columns=["epa_sum", "opp_sum", "prior_snap", "prior_xfp"])


# Sleeper and nflverse spell a few team codes differently.
_TEAM_FIX = {"LA": "LAR"}


def _name_key(name) -> str:
    """'Kenneth Walker III' -> 'kennethwalker' so names match across sources."""
    import re
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", str(name).lower())
    return re.sub(r"[^a-z]", "", s)


def sleeper_crosswalk(df: pd.DataFrame, sleeper: pd.DataFrame, players: pd.DataFrame) -> pd.Series:
    """Map each nflverse player_id (GSIS) in df to a Sleeper ID.

    Sleeper only lists GSIS IDs for a minority of players, so match in order:
    1) GSIS ID, 2) ESPN ID, 3) name + position + team, 4) name + position
    (only when that name/position is unique in Sleeper's table).
    """
    sl = sleeper[sleeper["position"].isin(SKILL)].copy()
    sl["name_key"] = sl["full_name"].map(_name_key)
    out = pd.Series(pd.NA, index=df.index, dtype="string")

    def fill(left_keys: pd.Series, right: pd.DataFrame, right_key: str):
        right = right.dropna(subset=[right_key])
        right = right[~right[right_key].duplicated(keep=False)]       # ambiguous -> skip
        lookup = right.set_index(right_key)["sleeper_id"]
        hits = left_keys.map(lookup)
        out.update(hits[out.isna() & hits.notna()].astype("string"))

    # 1) GSIS
    sl["gsis_key"] = sl["gsis_id"].astype("string").str.strip()
    fill(df["player_id"].astype("string"), sl, "gsis_key")
    # 2) ESPN, via nflverse's player table
    espn = df["player_id"].map(players.drop_duplicates("gsis_id").set_index("gsis_id")["espn_id"])
    fill(pd.to_numeric(espn, errors="coerce"), sl, "espn_id")
    # 3) name + position + team
    sl["npt"] = sl["name_key"] + "|" + sl["position"] + "|" + sl["team"].fillna("")
    team = df["team"].replace(_TEAM_FIX).fillna("")
    fill(df["name"].map(_name_key) + "|" + df["position"] + "|" + team, sl, "npt")
    # 4) name + position (handles players who changed teams)
    sl["np"] = sl["name_key"] + "|" + sl["position"]
    fill(df["name"].map(_name_key) + "|" + df["position"], sl, "np")
    return out


def _attach_status(df: pd.DataFrame, inp: Inputs, last_week: int) -> pd.DataFrame:
    """Injury status + Sleeper IDs. Sleeper is live; the NFL report is the fallback."""
    if inp.sleeper is not None:
        df["sleeper_id"] = sleeper_crosswalk(df, inp.sleeper, inp.players)
        status = inp.sleeper.drop_duplicates("sleeper_id").set_index("sleeper_id")["injury_status"]
        df["injury_status"] = df["sleeper_id"].map(status)
        if inp.trending is not None:
            df = df.merge(inp.trending, on="sleeper_id", how="left")
    else:
        df["sleeper_id"] = pd.NA
        rep = inp.injuries
        # Game statuses only post late in the week, so use the latest week that has them...
        status_week = rep.loc[rep["report_status"].notna(), "week"].max()
        inj = rep[(rep["week"] == status_week) & rep["report_status"].notna()]
        inj = inj.drop_duplicates("gsis_id", keep="last")[["gsis_id", "report_status"]]
        # ...and flag anyone missing practice in a newer week that has no statuses yet.
        newer = rep[(rep["week"] > status_week)
                    & rep["practice_status"].astype(str).str.contains("Did Not Participate")]
        dnp = newer.drop_duplicates("gsis_id", keep="last")[["gsis_id"]].assign(
            report_status="DNP (practice)")
        inj = pd.concat([dnp, inj[~inj["gsis_id"].isin(dnp["gsis_id"])]])
        df = df.merge(inj.rename(columns={"report_status": "injury_status"}),
                      left_on="player_id", right_on="gsis_id", how="left").drop(columns="gsis_id")
        # Roster status catches IR / PUP / suspensions the weekly report omits.
        roster = inp.players.set_index("gsis_id")["status"]
        rs = df["player_id"].map(roster)
        df.loc[rs.eq("RES") & df["injury_status"].isna(), "injury_status"] = "IR"
        df.loc[rs.eq("PUP") & df["injury_status"].isna(), "injury_status"] = "PUP"
        df.loc[rs.eq("SUS") & df["injury_status"].isna(), "injury_status"] = "Sus"
    if "trending_adds" not in df:
        df["trending_adds"] = np.nan
    df["trending_adds"] = df["trending_adds"].fillna(0).astype(int)
    df["injury_status"] = df["injury_status"].where(df["injury_status"].notna(), None)
    return df


# --------------------------------------------------------------------------
# Availability + scoring
# --------------------------------------------------------------------------

def estimate_rostered(df: pd.DataFrame, league_size: int, roster_size: int = 15) -> pd.Series:
    """Proxy for 'already on a team': the top N at each position by season points,
    where N = league size x typical rostered players per team (scaled by roster size)."""
    rostered = pd.Series(False, index=df.index)
    scale = roster_size / 15
    for pos, per_team in ROSTERED_PER_TEAM.items():
        n = int(round(league_size * per_team * scale))
        idx = df[df["position"] == pos].nlargest(n, "season_pts").index
        rostered[idx] = True
    return rostered


def score(df: pd.DataFrame, weights: dict[str, float] | None = None) -> pd.DataFrame:
    """Z-score every metric within position, average into groups, weight into one score."""
    weights = weights or DEFAULT_WEIGHTS
    out = df.copy()
    total_w = sum(weights.values()) or 1.0
    out["score"] = 0.0
    for group, by_pos in GROUPS.items():
        col = f"{group.lower().replace(' ', '_')}_z"
        out[col] = np.nan
        for pos, metrics in by_pos.items():
            m = out["position"] == pos
            zs = []
            for metric in metrics:
                x = out.loc[m, metric]
                sd = x.std()
                zs.append(((x - x.mean()) / sd).clip(-3, 3) if sd and sd > 0 else x * 0)
            out.loc[m, col] = pd.concat(zs, axis=1).mean(axis=1).fillna(0)
        out["score"] += weights.get(group, 0) / total_w * out[col]
    # Flag likely positive regression: big expected volume, unlucky results so far
    out["buy_low"] = (out["xfp_pg"] > out.groupby("position")["xfp_pg"].transform("median")) \
        & (out["fpoe_pg"] < -2)
    return out


def waiver_board(df: pd.DataFrame, league_size: int = 12, roster_size: int = 15,
                 rostered_ids: set[str] | None = None,
                 exclude_injury: list[str] | None = None,
                 weights: dict[str, float] | None = None,
                 positions: list[str] | None = None,
                 show: str = "available",
                 owners: dict[str, str] | None = None,
                 my_players: set[str] | None = None) -> pd.DataFrame:
    """Score everyone, then filter the board.

    show: "available" (waiver wire), "rostered" (on other teams, i.e. trade
    targets; your own players are left out when known), or "all".
    """
    scored = score(df, weights)
    if rostered_ids is not None:                    # real Sleeper league rosters
        scored["rostered"] = scored["sleeper_id"].astype("string").isin(rostered_ids)
    else:                                           # league-size estimate
        scored["rostered"] = estimate_rostered(scored, league_size, roster_size)
    sid = scored["sleeper_id"].astype("string")
    if owners:
        scored["owner"] = sid.map(owners)
    if show == "available":
        board = scored[~scored["rostered"]]
    elif show == "rostered":
        board = scored[scored["rostered"] & ~sid.isin(my_players or set()).fillna(False)]
    else:
        board = scored
    if exclude_injury:
        board = board[~board["injury_status"].isin(exclude_injury)]
    if positions:
        board = board[board["position"].isin(positions)]
    return board.sort_values("score", ascending=False)


DISPLAY_COLS = ["name", "position", "team", "owner", "score", "injury_status", "trending_adds",
                "ppg", "xfp_pg", "fpoe_pg", "snap_pct", "snap_trend", "target_share",
                "wopr", "opp_share", "playoff_matchup", "volatility", "buy_low", "games"]


if __name__ == "__main__":
    inp = load_all()
    for n in inp.notes:
        print("NOTE:", n)
    metrics = build_metrics(inp)
    board = waiver_board(metrics, league_size=12, exclude_injury=INJURY_STATUSES)
    pd.set_option("display.width", 200)
    print(f"Through week {metrics.attrs['last_week']}")
    for pos in SKILL:
        print(f"\n== {pos}")
        print(board[board["position"] == pos][DISPLAY_COLS].head(8).round(2).to_string(index=False))
