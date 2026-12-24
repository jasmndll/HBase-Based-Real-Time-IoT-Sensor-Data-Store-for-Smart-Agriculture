import json
from pathlib import Path
import streamlit as st

SNAPSHOT_DIR = Path(__file__).resolve().parent.parent / "snapshots"

CHART_PALETTE = [
    "#38BDF8",  # sky blue
    "#34D399",  # emerald
    "#FB923C",  # coral orange
    "#A78BFA",  # violet
    "#F472B6",  # rose pink
    "#FACC15",  # amber gold
]


def style_plotly(fig, height: int = 380):
    """Apply clean, colourful, transparent styling to any Plotly figure."""
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=24, r=24, t=52, b=28),
        font=dict(size=14),
        title_font=dict(size=18),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor="rgba(148, 163, 184, 0.18)", zeroline=False)
    return fig


def apply_projector_theme() -> None:
    """Minimal, attractive, high-contrast styling using local system fonts only (no external CDNs)."""
    st.markdown(
        """
        <style>
        html, body, [class*="css"] {
            font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
            font-size: 17px;
        }
        h1 { font-size: 2.1rem !important; font-weight: 700 !important; letter-spacing: -0.02em; }
        h2 { font-size: 1.5rem !important; font-weight: 600 !important; }
        h3 { font-size: 1.2rem !important; font-weight: 600 !important; }
        [data-testid="stMetric"] {
            background: rgba(148, 163, 184, 0.08);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-top: 3px solid #38BDF8;
            border-radius: 12px;
            padding: 14px 16px;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.85rem !important;
            font-weight: 700 !important;
        }
        [data-testid="stMetricLabel"] {
            font-size: 1.0rem !important;
            font-weight: 600 !important;
            opacity: 0.85;
        }
        .snapshot-banner {
            background-color: #FFF3CD;
            color: #664D03;
            border: 2px solid #FFCA2C;
            border-radius: 10px;
            padding: 12px 16px;
            font-weight: 700;
            font-size: 1.05rem;
            margin-bottom: 16px;
        }
        .arch-box {
            border-radius: 12px;
            padding: 14px 14px 16px 14px;
            background: rgba(148, 163, 184, 0.08);
            border: 1px solid rgba(148, 163, 184, 0.22);
            text-align: left;
            min-height: 118px;
        }
        .arch-title {
            font-weight: 700;
            font-size: 1.0rem;
            margin-bottom: 6px;
        }
        .arch-desc {
            font-size: 0.88rem;
            opacity: 0.88;
            line-height: 1.35;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def sidebar_data_mode() -> str:
    """Renders the Live cluster / Saved snapshot toggle and shows the snapshot banner when active."""
    with st.sidebar:
        st.header("Data Source Mode")
        mode = st.radio(
            "Select source",
            options=["Live cluster", "Saved snapshot"],
            index=0,
            key="global_data_mode",
        )
        st.caption("Switch to **Saved snapshot** for offline/demo-day safety.")

    if mode == "Saved snapshot":
        st.markdown(
            '<div class="snapshot-banner">Showing saved snapshot, not live data.</div>',
            unsafe_allow_html=True,
        )
    return mode


def load_snapshot_json(filename: str):
    path = SNAPSHOT_DIR / filename
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
