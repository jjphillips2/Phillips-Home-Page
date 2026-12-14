"""
Dark "glass" look for the waiver app: CSS, KPI tiles, a ranked list panel,
and shared Altair styling. Palette: magenta -> violet gradients on near-black.
"""

from __future__ import annotations

import html

import altair as alt
import streamlit as st

PINK, VIOLET, CYAN, AMBER = "#EC4899", "#8B5CF6", "#22D3EE", "#F59E0B"
MUTED, GRID = "#8A8A99", "#26262F"
POSITION_COLORS = {"RB": PINK, "WR": VIOLET, "TE": CYAN, "QB": AMBER}

CSS = f"""
<style>
.stApp {{
  background:
    radial-gradient(900px 500px at 85% -10%, rgba(139,92,246,.16), transparent 60%),
    radial-gradient(700px 400px at -10% 110%, rgba(236,72,153,.10), transparent 60%),
    #0B0B0F;
}}
.block-container {{ padding-top: 2.2rem; }}
h1, h2, h3 {{ letter-spacing: -.02em; }}

/* Sidebar: frosted panel */
[data-testid="stSidebar"] > div:first-child {{
  background: linear-gradient(180deg, rgba(28,28,36,.92), rgba(16,16,22,.92));
  border-right: 1px solid rgba(255,255,255,.06);
}}
.brand {{ display:flex; align-items:center; gap:.6rem; margin:.2rem 0 1.2rem; }}
.brand-mark {{ width:30px; height:30px; border-radius:9px;
  background: linear-gradient(135deg, {PINK}, {VIOLET});
  box-shadow: 0 0 18px rgba(236,72,153,.45); }}
.brand-name {{ font-weight:700; font-size:1.15rem; }}

/* Bordered containers become glass cards */
[data-testid="stVerticalBlockBorderWrapper"],
div[data-testid="stVerticalBlock"]:has(> div > .card-anchor) {{
  background: linear-gradient(160deg, rgba(255,255,255,.045), rgba(255,255,255,.015));
  border: 1px solid rgba(255,255,255,.07) !important;
  border-radius: 18px !important;
  box-shadow: 0 10px 30px rgba(0,0,0,.35);
  backdrop-filter: blur(10px);
}}

/* Page header */
.page-sub {{ color:{MUTED}; margin-top:-.6rem; margin-bottom:1.2rem; font-size:.92rem; }}

/* KPI tiles */
.kpi-row {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 14px; margin-bottom: 1.1rem; }}
.kpi {{ padding: 14px 18px; border-radius: 16px;
  background: linear-gradient(160deg, rgba(255,255,255,.06), rgba(255,255,255,.02));
  border: 1px solid rgba(255,255,255,.08); }}
.kpi-label {{ display:flex; align-items:center; gap:.45rem; color:{MUTED}; font-size:.82rem; }}
.kpi-dot {{ width:9px; height:9px; border-radius:50%; }}
.kpi-value {{ font-size:1.55rem; font-weight:700; margin-top:.25rem; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; }}
.kpi-sub {{ color:{MUTED}; font-size:.78rem; margin-top:.1rem; }}

/* Ranked list panel */
.rank-row {{ display:grid; grid-template-columns: 22px 1fr auto; gap:.6rem; align-items:center;
  padding:.55rem 0; border-bottom:1px solid rgba(255,255,255,.05); }}
.rank-row:last-child {{ border-bottom:none; }}
.rank-n {{ color:{MUTED}; font-size:.8rem; }}
.rank-name {{ font-weight:600; font-size:.92rem; }}
.rank-meta {{ color:{MUTED}; font-size:.76rem; }}
.rank-bar {{ height:5px; border-radius:4px; margin-top:.35rem;
  background: linear-gradient(90deg, {PINK}, {VIOLET}); }}
.rank-score {{ font-weight:700; font-size:.9rem; }}

/* Tabs as pills */
.stTabs [data-baseweb="tab-list"] {{ gap:.4rem; }}
.stTabs [data-baseweb="tab"] {{ background: rgba(255,255,255,.04); border-radius: 10px;
  padding: .35rem .9rem; }}
.stTabs [aria-selected="true"] {{ background: linear-gradient(135deg, rgba(236,72,153,.25),
  rgba(139,92,246,.25)); }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display:none; }}

[data-testid="stDataFrame"] {{ border-radius: 12px; overflow:hidden; }}
</style>
"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)


def brand(name: str):
    st.sidebar.markdown(f'<div class="brand"><div class="brand-mark"></div>'
                        f'<div class="brand-name">{html.escape(name)}</div></div>',
                        unsafe_allow_html=True)


def header(title: str, subtitle: str):
    st.markdown(f"# {title}")
    st.markdown(f'<div class="page-sub">{html.escape(subtitle)}</div>', unsafe_allow_html=True)


def kpis(tiles: list[tuple[str, str, str, str]]):
    """tiles: (label, value, sub, color)"""
    cells = "".join(
        f'<div class="kpi"><div class="kpi-label"><span class="kpi-dot" '
        f'style="background:{c};box-shadow:0 0 10px {c}"></span>{html.escape(label)}</div>'
        f'<div class="kpi-value">{html.escape(value)}</div>'
        f'<div class="kpi-sub">{html.escape(sub)}</div></div>'
        for label, value, sub, c in tiles)
    st.markdown(f'<div class="kpi-row">{cells}</div>', unsafe_allow_html=True)


def ranked_list(rows: list[tuple[str, str, float]], lo: float = -1.5, hi: float = 1.5):
    """rows: (name, meta, score). Bar length scales the score into [lo, hi]."""
    out = []
    for i, (name, meta, score) in enumerate(rows, 1):
        pct = max(4, min(100, (score - lo) / (hi - lo) * 100))
        out.append(f'<div class="rank-row"><div class="rank-n">{i}</div><div>'
                   f'<div class="rank-name">{html.escape(name)}</div>'
                   f'<div class="rank-meta">{html.escape(meta)}</div>'
                   f'<div class="rank-bar" style="width:{pct:.0f}%"></div></div>'
                   f'<div class="rank-score">{score:+.2f}</div></div>')
    st.markdown("".join(out), unsafe_allow_html=True)


def gradient_fill(top: str = PINK, bottom: str = "rgba(139,92,246,0.02)") -> alt.Gradient:
    return alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                        stops=[alt.GradientStop(color=bottom, offset=0),
                               alt.GradientStop(color=top, offset=1)])


def style(chart: alt.TopLevelMixin, height: int = 300):
    """Transparent background, faint grid, muted labels, to sit inside a glass card."""
    return (chart.properties(height=height, background="transparent")
            .configure_view(strokeWidth=0)
            .configure_axis(gridColor=GRID, domainColor=GRID, tickColor=GRID,
                            labelColor=MUTED, titleColor=MUTED, labelFontSize=11,
                            titleFontSize=11, titleFontWeight="normal")
            .configure_legend(labelColor=MUTED, titleColor=MUTED, orient="top")
            .configure_text(color=MUTED))
