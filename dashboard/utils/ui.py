import json
from pathlib import Path
import streamlit as st

SNAPSHOT_DIR = Path(__file__).resolve().parent.parent / "snapshots"


def apply_projector_theme() -> None:
    """High-contrast, large-font styling using local system fonts only (no external CDNs)."""
    st.markdown(
        """
        <style>
        html, body, [class*="css"] {
            font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
            font-size: 17px;
        }
        h1 { font-size: 2.1rem !important; font-weight: 700 !important; }
        h2 { font-size: 1.55rem !important; font-weight: 600 !important; }
        h3 { font-size: 1.25rem !important; font-weight: 600 !important; }
        [data-testid="stMetricValue"] {
            font-size: 1.9rem !important;
            font-weight: 700 !important;
        }
        [data-testid="stMetricLabel"] {
            font-size: 1.05rem !important;
            font-weight: 600 !important;
        }
        .snapshot-banner {
            background-color: #FFF3CD;
            color: #664D03;
            border: 2px solid #FFCA2C;
            border-radius: 8px;
            padding: 12px 16px;
            font-weight: 700;
            font-size: 1.1rem;
            margin-bottom: 16px;
        }
        .arch-box {
            border: 2px solid #1F4E78;
            border-radius: 10px;
            padding: 14px;
            background-color: #F4F8FB;
            color: #0F172A;
            text-align: center;
            font-weight: 600;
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
