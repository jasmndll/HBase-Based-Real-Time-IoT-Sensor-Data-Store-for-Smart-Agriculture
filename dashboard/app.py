import plotly.graph_objects as go
import streamlit as st

from utils.hdfs_client import (
    HMASTER_HTTP,
    NAMENODE_HTTP,
    ServiceUnavailableError,
    get_cluster_overview,
    human_bytes,
)
from utils.ui import apply_projector_theme, load_snapshot_json, sidebar_data_mode, style_plotly

st.set_page_config(
    page_title="Smart Agri Hadoop & HBase Monitor",
    layout="wide",
)

apply_projector_theme()
mode = sidebar_data_mode()

st.title("Smart Agriculture IoT — Hadoop & HBase Monitor")
st.caption("Cluster Overview (HDFS 3.3.6 • HBase 2.6.0 • ZooKeeper 3.8.4 • Hive 4.0.1 • MapReduce)")

overview = None
if mode == "Saved snapshot":
    overview = load_snapshot_json("cluster_overview.json")
    if overview is None:
        st.warning("No saved cluster snapshot found (`dashboard/snapshots/cluster_overview.json`). Run `scripts/save_dashboard_snapshots.py` or switch to Live cluster.")
else:
    try:
        overview = get_cluster_overview()
    except ServiceUnavailableError as exc:
        st.error(f"Cluster unreachable: {exc}")
        st.info("Verify Docker Desktop and `docker compose up -d` are running, or switch the sidebar to **Saved snapshot**.")

if overview:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("NameNode State", str(overview["namenode_state"]).upper())
    c2.metric("Live DataNodes", f"{overview['live_datanodes']} (Dead: {overview['dead_datanodes']})")
    c3.metric("HBase Master (16010)", "ONLINE" if overview["hbase_up"] else "OFFLINE")
    c4.metric("HBase Thrift (9090)", "ONLINE" if overview["thrift_up"] else "OFFLINE")

    st.divider()
    st.subheader("HDFS Capacity & Blocks")
    left, right = st.columns([2, 1])
    with left:
        b1, b2 = st.columns(2)
        b1.metric("HDFS Used", human_bytes(overview["capacity_used"]))
        b2.metric("HDFS Remaining", human_bytes(overview["capacity_remaining"]))
        b3, b4 = st.columns(2)
        b3.metric("Total Files", f"{overview['files_total']:,}")
        b4.metric(
            "Total Blocks",
            f"{overview['blocks_total']:,}",
            delta=f"Missing: {overview['missing_blocks']} | Under-repl: {overview['under_replicated_blocks']}",
            delta_color="off",
        )
    with right:
        used_b = max(0, int(overview["capacity_used"]))
        rem_b = max(0, int(overview["capacity_remaining"]))
        if used_b + rem_b > 0:
            fig_cap = go.Figure(
                data=[
                    go.Pie(
                        labels=["HDFS Used", "HDFS Remaining"],
                        values=[used_b, rem_b],
                        hole=0.58,
                        marker=dict(colors=["#FB923C", "#38BDF8"]),
                        textinfo="label+percent",
                    )
                ]
            )
            style_plotly(fig_cap, height=270)
            fig_cap.update_layout(title="HDFS Storage Split", showlegend=False, hovermode="closest")
            st.plotly_chart(fig_cap, use_container_width=True)

st.divider()
st.subheader("Web UIs & Architecture")
u1, u2 = st.columns(2)
u1.markdown(f"- **HDFS NameNode Web UI:** [{NAMENODE_HTTP}]({NAMENODE_HTTP})")
u2.markdown(f"- **HBase HMaster Web UI:** [{HMASTER_HTTP}]({HMASTER_HTTP})")

cols = st.columns(5)
boxes = [
    ("1. Raw Ingestion", "50k Poultry CSV + 1M/5M Synthetic CSVs -> /iot/raw", "#38BDF8"),
    ("2. HDFS Data Lake", "64 MB blocks, /iot/staging, /iot/hfiles, /iot/analytics", "#2DD4BF"),
    ("3. HBase Serving", "HBase 2.6.0 on HDFS + ZooKeeper (16 regions, Thrift 9090)", "#A78BFA"),
    ("4. Batch Analytics", "Hive 4.0.1 External Tables + Python Hadoop Streaming", "#FB923C"),
    ("5. Streamlit Viewer", "WebHDFS + happybase + Saved CSV/JSON Snapshots", "#34D399"),
]
for col, (title, desc, accent) in zip(cols, boxes):
    col.markdown(
        f'<div class="arch-box" style="border-top: 4px solid {accent};">'
        f'<div class="arch-title" style="color: {accent};">{title}</div>'
        f'<div class="arch-desc">{desc}</div></div>',
        unsafe_allow_html=True,
    )
