import json
import socket
from pathlib import Path
import streamlit as st

SNAPSHOT_DIR = Path(__file__).resolve().parent.parent / "snapshots"
LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo.svg"

CHART_PALETTE = [
    "#38BDF8",  # sky blue
    "#34D399",  # emerald
    "#FB923C",  # coral orange
    "#A78BFA",  # violet
    "#F472B6",  # rose pink
    "#FACC15",  # amber gold
]


def style_plotly(fig, height: int = 390):
    """Apply clean, colourful, transparent styling to any Plotly figure."""
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=20, r=20, t=56, b=76),
        font=dict(size=14),
        title=dict(font=dict(size=17), x=0.0, xanchor="left", y=0.97, yanchor="top"),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.24,
            xanchor="center",
            x=0.5,
            title_text="",
        ),
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor="rgba(148, 163, 184, 0.18)", zeroline=False)
    return fig


def apply_projector_theme() -> None:
    """Minimal, attractive, high-contrast styling using local system fonts only (no external CDNs)."""
    if LOGO_PATH.exists():
        st.logo(str(LOGO_PATH), size="large")

    st.markdown(
        """
        <style>
        html, body, [class*="css"] {
            font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
            font-size: 16px;
        }
        .block-container {
            padding-top: 3.2rem !important;
            padding-bottom: 2rem !important;
        }
        h1 { font-size: 1.95rem !important; font-weight: 700 !important; letter-spacing: -0.02em; margin-bottom: 0.2rem !important; }
        h2 { font-size: 1.35rem !important; font-weight: 600 !important; margin-top: 0.6rem !important; }
        h3 { font-size: 1.15rem !important; font-weight: 600 !important; }
        [data-testid="stMetric"] {
            background: rgba(148, 163, 184, 0.07);
            border: 1px solid rgba(148, 163, 184, 0.20);
            border-top: 3px solid #38BDF8;
            border-radius: 12px;
            padding: 12px 14px;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.55rem !important;
            font-weight: 700 !important;
            line-height: 1.2 !important;
        }
        [data-testid="stMetricLabel"] {
            font-size: 0.95rem !important;
            font-weight: 600 !important;
            opacity: 0.85;
        }
        .snapshot-banner {
            background-color: #FFF3CD;
            color: #664D03;
            border: 2px solid #FFCA2C;
            border-radius: 10px;
            padding: 10px 14px;
            font-weight: 700;
            font-size: 1.0rem;
            margin-bottom: 14px;
        }
        .arch-box {
            border-radius: 12px;
            padding: 14px;
            background: rgba(148, 163, 184, 0.07);
            border: 1px solid rgba(148, 163, 184, 0.20);
            text-align: left;
            min-height: 112px;
        }
        .arch-title {
            font-weight: 700;
            font-size: 0.96rem;
            margin-bottom: 6px;
        }
        .arch-desc {
            font-size: 0.84rem;
            opacity: 0.86;
            line-height: 1.35;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _local_cluster_reachable() -> bool:
    import os
    from urllib.parse import urlsplit

    nn_url = os.environ.get("NAMENODE_HTTP", "http://localhost:9870")
    parsed = urlsplit(nn_url)
    host = parsed.hostname or "localhost"
    port = parsed.port or 9870
    try:
        with socket.create_connection((host, port), timeout=0.35):
            return True
    except OSError:
        return False


def sidebar_data_mode() -> str:
    """Renders the Live cluster / Saved snapshot toggle and shows the snapshot banner when active."""
    reachable = _local_cluster_reachable()
    has_snap = (SNAPSHOT_DIR / "cluster_overview.json").exists()

    if "global_data_mode" not in st.session_state:
        st.session_state["global_data_mode"] = "Live cluster" if (reachable or not has_snap) else "Saved snapshot"

    with st.sidebar:
        st.header("Data Source Mode")
        mode = st.radio(
            "Select source",
            options=["Live cluster", "Saved snapshot"],
            key="global_data_mode",
        )
        if not reachable and mode == "Live cluster":
            st.warning(
                "Cluster `localhost:9870/9090` is not reachable from this host. "
                "Live mode only works when running locally with Docker (or with `NAMENODE_HTTP` / `THRIFT_HOST` configured)."
            )
            if has_snap and st.button("Switch to Saved snapshot", use_container_width=True):
                st.session_state["global_data_mode"] = "Saved snapshot"
                st.rerun()
        else:
            st.caption("Auto-selects **Saved snapshot** when a local cluster isn't reachable (e.g. Streamlit Cloud).")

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
