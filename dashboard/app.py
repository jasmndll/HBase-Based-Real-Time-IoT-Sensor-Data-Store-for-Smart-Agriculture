import streamlit as st

from utils.hdfs_client import (
    HMASTER_HTTP,
    NAMENODE_HTTP,
    ServiceUnavailableError,
    get_cluster_overview,
    human_bytes,
)
from utils.ui import apply_projector_theme, load_snapshot_json, sidebar_data_mode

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
        st.warning("No saved cluster snapshot found (`dashboard/snapshots/cluster_overview.json`). Run the snapshot script in Step 5 or switch to Live cluster.")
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
    b1, b2, b3, b4 = st.columns(4)
    b1.metric("HDFS Used", human_bytes(overview["capacity_used"]))
    b2.metric("HDFS Remaining", human_bytes(overview["capacity_remaining"]))
    b3.metric("Total Files", f"{overview['files_total']:,}")
    b4.metric(
        "Total Blocks",
        f"{overview['blocks_total']:,}",
        delta=f"Missing: {overview['missing_blocks']} | Under-repl: {overview['under_replicated_blocks']}",
        delta_color="off",
    )

st.divider()
st.subheader("Web UIs & Architecture")
u1, u2 = st.columns(2)
u1.markdown(f"- **HDFS NameNode Web UI:** [{NAMENODE_HTTP}]({NAMENODE_HTTP})")
u2.markdown(f"- **HBase HMaster Web UI:** [{HMASTER_HTTP}]({HMASTER_HTTP})")

cols = st.columns(5)
boxes = [
    ("1. Raw Ingestion", "50k Poultry CSV + 1M/5M Synthetic CSVs -> /iot/raw"),
    ("2. HDFS Data Lake", "64 MB blocks, /iot/staging, /iot/hfiles, /iot/analytics"),
    ("3. HBase Serving", "HBase 2.6.0 on HDFS + ZooKeeper (16 regions, Thrift 9090)"),
    ("4. Batch Analytics", "Hive 4.0.1 External Tables + Python Hadoop Streaming"),
    ("5. Streamlit Viewer", "WebHDFS + happybase + Saved CSV/JSON Snapshots"),
]
for col, (title, desc) in zip(cols, boxes):
    col.markdown(f'<div class="arch-box"><div>{title}</div><hr style="margin:6px 0;"><small>{desc}</small></div>', unsafe_allow_html=True)
