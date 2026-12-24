import pandas as pd
import streamlit as st

from utils.hdfs_client import ServiceUnavailableError, list_hdfs_dir, read_hdfs_text
from utils.ui import apply_projector_theme, load_snapshot_json, sidebar_data_mode

st.set_page_config(page_title="HDFS Explorer", layout="wide")
apply_projector_theme()
mode = sidebar_data_mode()

st.title("HDFS Data Lake Explorer")
st.caption("Browse `/iot/*` directories via WebHDFS (`LISTSTATUS`, `OPEN`)")

IOT_ROOTS = ["/iot/raw", "/iot/staging", "/iot/hfiles", "/iot/analytics", "/iot/archive"]
selected_root = st.selectbox("Select HDFS directory", IOT_ROOTS, index=0)
custom_subpath = st.text_input("Or enter any HDFS path", value=selected_root)
target_path = custom_subpath.strip() or selected_root

rows = None
if mode == "Saved snapshot":
    snap = load_snapshot_json("hdfs_explorer.json")
    if snap and target_path in snap:
        rows = snap[target_path]
    elif snap:
        st.info(f"Path `{target_path}` not in saved snapshot. Available snapshot paths: {', '.join(snap.keys())}")
    else:
        st.warning("No saved HDFS snapshot found (`dashboard/snapshots/hdfs_explorer.json`).")
else:
    try:
        rows = list_hdfs_dir(target_path)
    except ServiceUnavailableError as exc:
        st.error(f"WebHDFS unreachable or path not found: {exc}")

if rows is not None:
    if not rows:
        st.info(f"`{target_path}` is empty.")
    else:
        df = pd.DataFrame(rows)
        display_cols = ["name", "type", "size_human", "size_bytes", "block_size_human", "replication", "block_count", "modified"]
        st.dataframe(df[display_cols], use_container_width=True, hide_index=True)

        files = [r for r in rows if r["type"] == "FILE" and r["size_bytes"] > 0]
        if files and mode == "Live cluster":
            file_choices = [f["path"] for f in files]
            preview_path = st.selectbox("Preview file head (first 4 KB via WebHDFS OPEN)", file_choices)
            if st.button("Load preview"):
                try:
                    content = read_hdfs_text(preview_path, max_bytes=4096)
                    st.code(content, language="text")
                except ServiceUnavailableError as exc:
                    st.error(str(exc))
