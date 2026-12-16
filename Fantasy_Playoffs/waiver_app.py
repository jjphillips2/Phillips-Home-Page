# waiver wire board - run with: streamlit run waiver_app.py

import altair as alt
import pandas as pd
import streamlit as st

import theme
import waiver_metrics as wm

st.set_page_config(page_title="Waiver Wire Board", layout="wide")
theme.apply()
theme.brand("Waiver Wire Board")


@st.cache_data(ttl=3600, show_spinner="Pulling nflverse + Sleeper data…")
def get_inputs(season: int) -> wm.Inputs:
    return wm.load_all(season)


@st.cache_data(ttl=3600)
def get_metrics(season: int, lookback: int, playoff_weeks: tuple, min_games: int) -> pd.DataFrame:
    return wm.build_metrics(get_inputs(season), lookback=lookback,
                            playoff_weeks=list(playoff_weeks), min_games=min_games)


# weekly actual points + xFP for the trend chart
@st.cache_data(ttl=3600)
def get_weekly(season: int) -> pd.DataFrame:
    inp = get_inputs(season)
    w = inp.weeks[inp.weeks["position"].isin(wm.SKILL)].copy()
    w["xfp"] = wm.apply_xfp(w, wm.fit_xfp(inp.history))
    return w[["player_id", "week", "half_ppr", "xfp"]]


@st.cache_data(ttl=3600, show_spinner="Finding your Sleeper leagues…")
def get_user_leagues(username: str, season: int):
    return wm.load_sleeper_user_leagues(username, season)


@st.cache_data(ttl=600, show_spinner="Loading your Sleeper league…")
def get_league_info(league_id: str, user_id: str | None):
    return wm.load_sleeper_league_info(league_id, user_id)


# Sidebar
sb = st.sidebar
sb.header("League")
season = sb.number_input("Season", 2020, 2030, 2026)
connect = sb.radio("Connect your league", ["Sleeper Username", "League ID", "None"],
                   horizontal=True,
                   help="Connecting a league uses its real rosters, so the board shows your actual waiver wire.")
league_id, user_id = "", None
if connect == "Sleeper Username":
    username = sb.text_input("Sleeper Username")
    if username.strip():
        try:
            user, leagues = get_user_leagues(username.strip(), int(season))
            user_id = user["user_id"]
            if leagues.empty:
                sb.warning(f"No {season} leagues found for {username}.")
            else:
                pick = sb.selectbox("League", leagues.index,
                                    format_func=lambda i: leagues.loc[i, "name"])
                league_id = leagues.loc[pick, "league_id"]
        except Exception as e:
            sb.error(f"Couldn't find that Sleeper user ({e}).")
elif connect == "League ID":
    league_id = sb.text_input("Sleeper League ID",
                              help="Find it in the league URL on sleeper.com.")

league_size = sb.slider("League Size (teams)", 8, 16, 12, step=2)
roster_size = sb.slider("Roster Size (players per team)", 12, 22, 15,
                        help="Bigger rosters mean deeper benches, so fewer players are left on waivers.")

rostered_ids, league_info = None, None
if league_id.strip():
    try:
        league_info = get_league_info(league_id.strip(), user_id)
        rostered_ids = league_info["rostered"]
        sb.success(f"Using real rosters from {league_info['name']} "
                   f"({league_info['n_teams']} teams).")
    except Exception as e:
        sb.error(f"Couldn't load that league ({e}). Falling back to the league-size estimate.")

sb.header("Filters")
SHOW_OPTIONS = {"Available": "available", "On other teams": "rostered", "All players": "all"}
show_label = sb.select_slider(
    "Show Players", options=list(SHOW_OPTIONS), value="Available",
    help="Available = your waiver wire. On other teams = trade targets (your own players "
         "are left out when you connect with your username). All = everyone.")
show = SHOW_OPTIONS[show_label]
positions = sb.multiselect("Positions", wm.SKILL, default=["RB", "WR", "TE"])
exclude_injury = sb.multiselect("Remove players listed as", wm.INJURY_STATUSES,
                                default=wm.INJURY_STATUSES,
                                help="Clear 'Questionable' to keep game-time decisions on the board.")
min_trending = sb.slider("Min Sleeper Adds (last 48h)", 0, 5000, 0, step=50)

sb.header("Window")
lookback = sb.slider("Look-back weeks", 2, 8, 4,
                     help="Role changes show up fastest in short windows; longer windows are steadier.")
min_games = sb.slider("Min games in window", 1, 4, 2)
playoff_weeks = sb.slider("Fantasy Playoff Weeks", 14, 18, (15, 17))

with sb.expander("Score Weights"):
    weights = {g: st.slider(g, 0.0, 1.0, w, 0.05) for g, w in wm.DEFAULT_WEIGHTS.items()}

# Data
inp = get_inputs(season)
for note in inp.notes:
    st.warning(note)
pw = tuple(range(playoff_weeks[0], playoff_weeks[1] + 1))
metrics = get_metrics(season, lookback, pw, min_games)

board = wm.waiver_board(metrics, league_size=league_size, roster_size=roster_size,
                        rostered_ids=rostered_ids, exclude_injury=exclude_injury,
                        weights=weights, positions=positions, show=show,
                        owners=league_info["owners"] if league_info else None,
                        my_players=league_info["my_players"] if league_info else None)
board = board[board["trending_adds"] >= min_trending]

# Page
last_week = metrics.attrs["last_week"]
mode = "your league's rosters" if rostered_ids is not None else \
    f"a {league_size}-team, {roster_size}-man roster estimate"
theme.header({"available": "Waiver Wire Board", "rostered": "Trade Targets",
              "all": "All Players"}[show],
             f"Half-PPR · data through week {last_week} · last {lookback} weeks · "
             f"rosters from {mode}")

# KPI tiles
top = board.iloc[0] if len(board) else None
tiles = [("Top Target", top["name"] if top is not None else "—",
          f"{top['position']} · {top['team']} · score {top['score']:+.2f}" if top is not None else "",
          theme.PINK)]
if league_info is not None and league_info["is_faab"] and league_info["faab_total"]:
    if league_info["faab_used"] is not None:
        left = league_info["faab_total"] - league_info["faab_used"]
        tiles.append(("Your FAAB left", f"${left:,}", f"of ${league_info['faab_total']:,}",
                      theme.VIOLET))
    else:
        tiles.append(("FAAB Budget", f"${league_info['faab_total']:,}",
                      "connect with your username to see what's left", theme.VIOLET))
elif league_info is not None and league_info["waiver_position"] is not None:
    tiles.append(("Your waiver position", f"#{league_info['waiver_position']}",
                  league_info["name"], theme.VIOLET))
else:
    tiles.append(("League", league_info["name"] if league_info else "Estimated",
                  f"{league_info['n_teams']} teams" if league_info
                  else f"{league_size} teams · {roster_size}-man rosters", theme.VIOLET))
tiles.append(("Buy-low candidates", str(int(board["buy_low"].sum())),
              "big volume, unlucky results", theme.CYAN))
tiles.append(("Total Players", str(len(board)), f"weeks {pw[0]}–{pw[-1]} playoff matchups",
              theme.AMBER))
theme.kpis(tiles)

if league_info is not None and league_info["rec_points"] not in (None, 0.5):
    st.info(f"Heads up: this league gives {league_info['rec_points']} points per reception. "
            "The board scores players in half-PPR.")

if board.empty:
    st.warning("No players match these filters. Try loosening the sidebar settings.")
    st.stop()

# weekly trend + top targets
left_col, right_col = st.columns([2.2, 1], gap="medium")
with left_col:
    with st.container(border=True):
        st.markdown("#### Weekly Trend")
        options = board.head(40)
        labels = {r.player_id: f"{r.name} ({r.position}, {r.team})" for r in options.itertuples()}
        pid = st.selectbox("Player", list(labels), format_func=labels.get,
                           label_visibility="collapsed")
        pdf = get_weekly(season)
        pdf = pdf[pdf["player_id"] == pid].sort_values("week")
        x = alt.X("week:Q", title="Week", axis=alt.Axis(tickMinStep=1, format="d"))
        tips = [alt.Tooltip("week:Q", title="Week"),
                alt.Tooltip("half_ppr:Q", title="Points", format=".1f"),
                alt.Tooltip("xfp:Q", title="xFP", format=".1f")]
        actual = alt.Chart(pdf).mark_area(
            interpolate="monotone", line={"color": theme.PINK, "strokeWidth": 2.5},
            color=theme.gradient_fill()).encode(
            x=x, y=alt.Y("half_ppr:Q", title="Half-PPR points"), tooltip=tips)
        expected = alt.Chart(pdf).mark_line(
            interpolate="monotone", strokeDash=[5, 4], color=theme.VIOLET, strokeWidth=2).encode(
            x=x, y="xfp:Q", tooltip=tips)
        dots = alt.Chart(pdf).mark_circle(size=40, color=theme.PINK).encode(
            x=x, y="half_ppr:Q", tooltip=tips)
        st.altair_chart(theme.style(actual + expected + dots, 260), theme=None)
        st.caption("Pink = actual points · dashed violet = expected points (xFP) from volume")

with right_col:
    with st.container(border=True):
        st.markdown("#### Top Targets")
        theme.ranked_list([(r.name, f"{r.position} · {r.team} · {r.ppg:.1f} PPG", r.score)
                           for r in board.head(8).itertuples()])

# full board
with st.container(border=True):
    st.markdown("#### Player Efficiency Board")
    tabs = st.tabs(["All"] + positions)
    cols = [c for c in wm.DISPLAY_COLS if c in board.columns]
    colcfg = {
        "score": st.column_config.ProgressColumn("Score", min_value=-1.5, max_value=1.5,
                                                 format="%.2f"),
        "ppg": st.column_config.NumberColumn("PPG", format="%.1f"),
        "xfp_pg": st.column_config.NumberColumn("xFP/G", format="%.1f",
                                                help="Points this volume is usually worth"),
        "fpoe_pg": st.column_config.NumberColumn("FPOE/G", format="%+.1f",
                                                 help="Actual minus expected. Negative = unlucky"),
        "snap_pct": st.column_config.NumberColumn("Snap %", format="percent"),
        "snap_trend": st.column_config.NumberColumn("Snap Δ", format="percent",
                                                    help="Recent window vs. earlier weeks"),
        "target_share": st.column_config.NumberColumn("Tgt share", format="percent"),
        "opp_share": st.column_config.NumberColumn("Opp share", format="percent",
                                                   help="Share of team carries + targets"),
        "wopr": st.column_config.NumberColumn("WOPR", format="%.2f"),
        "playoff_matchup": st.column_config.NumberColumn(
            "Playoff SOS", format="%.1f", help="Avg pts the playoff opponents allow to the position"),
        "volatility": st.column_config.NumberColumn("Std dev", format="%.1f"),
        "buy_low": st.column_config.CheckboxColumn(
            "Buy low", help="Above-median xFP but scoring 2+ pts/game under it"),
        "trending_adds": st.column_config.NumberColumn("Adds 48h"),
        "owner": st.column_config.TextColumn(
            "Fantasy team", help="Who has the player in your league (blank = on waivers)"),
        "injury_status": "Injury",
    }
    for tab, pos in zip(tabs, ["All"] + positions):
        with tab:
            view = board if pos == "All" else board[board["position"] == pos]
            st.dataframe(view[cols].head(40), column_config=colcfg, hide_index=True,
                         width="stretch")

# volume vs results
with st.container(border=True):
    st.markdown("#### Volume vs. Results")
    st.caption("Players above the line are outscoring their volume; below it, they're due. "
               "Tap or click a bubble for details.")
    chart_df = board.head(60).copy()
    chart_df["owner"] = chart_df["owner"].fillna("Available") if "owner" in chart_df else "—"
    hi = float(max(chart_df["xfp_pg"].max(), chart_df["ppg"].max(), 1)) * 1.05
    diag = pd.DataFrame({"x": [0, hi], "y": [0, hi]})
    x_title, y_title = "Expected points per game (xFP)", "Actual points per game"
    line = alt.Chart(diag).mark_line(strokeDash=[6, 4], color=theme.MUTED, opacity=0.7).encode(
        x=alt.X("x:Q", title=x_title), y=alt.Y("y:Q", title=y_title))
    pos_domain = [p for p in wm.SKILL if p in theme.POSITION_COLORS]
    # tap/click to pick a player (nearest so small bubbles are easy to hit on a phone)
    pick = alt.selection_point(name="pick", fields=["player_id"], on="click", nearest=True)
    points = alt.Chart(chart_df).mark_circle(size=110, stroke="#0B0B0F",
                                             strokeWidth=1).encode(
        x=alt.X("xfp_pg:Q", title=x_title, scale=alt.Scale(domain=[0, hi])),
        y=alt.Y("ppg:Q", title=y_title, scale=alt.Scale(domain=[0, hi])),
        color=alt.Color("position:N", title="Position",
                        scale=alt.Scale(domain=pos_domain,
                                        range=[theme.POSITION_COLORS[p] for p in pos_domain])),
        tooltip=[
            alt.Tooltip("name:N", title="Player"),
            alt.Tooltip("position:N", title="Pos"),
            alt.Tooltip("team:N", title="Team"),
            alt.Tooltip("owner:N", title="Fantasy team"),
            alt.Tooltip("ppg:Q", title="PPG", format=".1f"),
            alt.Tooltip("xfp_pg:Q", title="xFP/G", format=".1f"),
            alt.Tooltip("fpoe_pg:Q", title="Over/under expected", format="+.1f"),
            alt.Tooltip("score:Q", title="Score", format=".2f"),
        ],
        opacity=alt.condition(pick, alt.value(0.9), alt.value(0.25)),
    ).add_params(pick)
    # no zoom/pan here, it eats taps on phones
    event = st.altair_chart(theme.style(line + points, 380), theme=None,
                            on_select="rerun", selection_mode="pick", key="volume_chart")

    # selected player card
    picked = (event.selection.get("pick") or []) if event else []
    if picked:
        sel = chart_df[chart_df["player_id"] == picked[0].get("player_id")]
        if not sel.empty:
            r = sel.iloc[0]
            theme.kpis([
                ("Player", r["name"], f"{r['position']} · {r['team']} · {r['owner']}", theme.PINK),
                ("PPG vs. xFP", f"{r['ppg']:.1f} / {r['xfp_pg']:.1f}",
                 f"{r['fpoe_pg']:+.1f} vs. expected", theme.VIOLET),
                ("Score", f"{r['score']:+.2f}", "buy low" if r["buy_low"] else "z-score blend",
                 theme.CYAN),
                ("Snap %", f"{r['snap_pct']:.0%}" if pd.notna(r["snap_pct"]) else "—",
                 f"{r['snap_trend']:+.0%} vs. earlier weeks", theme.AMBER),
            ])

with st.expander("How the score works"):
    st.markdown("""
Every metric is z-scored **within position** over the look-back window, grouped, and weighted:

- **Opportunity:** snap %, target share, air-yards share, WOPR (WR/TE); carry share and
  total opportunity share (RB); rushing share (QB)
- **Expected points:** what the player's volume is usually worth in half-PPR, from a
  regression fit on the prior two seasons
- **Trend:** change in snap % and expected points vs. earlier weeks
- **Efficiency:** EPA per opportunity
- **Matchups:** points the fantasy-playoff opponents allow to the position

**Who's available:** connect your league with your Sleeper username (or a league ID) and the
app uses its real rosters. Without a league, the top *league size × typical rostered players
per team* at each position by season points are assumed taken.

**Show players:** *Available* is your waiver wire. *On other teams* turns the board into trade
targets and shows who owns each player (your own players are left out when you log in with
your username). *All players* shows everyone.

**Buy low:** above-median expected points for the position, but scoring 2+ points per game
under them.
""")
