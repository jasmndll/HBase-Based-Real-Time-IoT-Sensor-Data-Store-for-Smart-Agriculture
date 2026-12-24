"""Benchmarks page: reads saved benchmark CSVs and displays caveats under every chart."""

from __future__ import annotations

from pathlib import Path
from typing import List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.ui import CHART_PALETTE, apply_projector_theme, load_snapshot_json, sidebar_data_mode, style_plotly


st.set_page_config(page_title="Benchmarks", page_icon="⚡", layout="wide")
apply_projector_theme()

mode = sidebar_data_mode()
st.title("Hadoop & HBase Benchmarks")
st.caption("Reads saved measurement CSVs from `benchmark-results/` (never hard-coded estimates).")

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_DIR = REPO_ROOT / "benchmark-results"
MAIN_CSV = BENCH_DIR / "benchmarks.csv"


@st.cache_data(ttl=30)
def _load_main_benchmarks(path_str: str) -> pd.DataFrame:
    return pd.read_csv(path_str)


@st.cache_data(ttl=30)
def _list_extra_csvs(dir_str: str) -> List[str]:
    d = Path(dir_str)
    if not d.exists():
        return []
    return sorted([p.name for p in d.glob("*.csv") if p.name != "benchmarks.csv"])


if mode == "Saved snapshot":
    snap = load_snapshot_json("benchmarks.json")
    if not snap:
        st.error("Saved snapshot dashboard/snapshots/benchmarks.json not found.")
        st.stop()
    df = pd.DataFrame(snap.get("benchmarks", []))
    extra_csvs: List[str] = []
else:
    if not MAIN_CSV.exists():
        st.error(f"Benchmark file not found: {MAIN_CSV}")
        st.stop()
    df = _load_main_benchmarks(str(MAIN_CSV))
    extra_csvs = _list_extra_csvs(str(BENCH_DIR))

if df.empty:
    st.info("No benchmark rows found.")
    st.stop()

for col in ["rows", "avg_duration_ms", "throughput_rows_per_sec", "avg_latency_us", "p50_us", "p95_us", "p99_us"]:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

has_minmax = {"min_throughput", "max_throughput"}.issubset(df.columns)

st.subheader("1. Write & Read Throughput (`hbase pe` and `ImportTsv`)")
if has_minmax:
    fig_tp = go.Figure(
        data=[
            go.Bar(
                x=df["benchmark"] + " | " + df["workload"],
                y=df["throughput_rows_per_sec"],
                error_y=dict(
                    type="data",
                    symmetric=False,
                    array=(df["max_throughput"] - df["throughput_rows_per_sec"]).tolist(),
                    arrayminus=(df["throughput_rows_per_sec"] - df["min_throughput"]).tolist(),
                ),
            )
        ]
    )
    fig_tp.update_layout(title="Throughput (rows/sec) with Min/Max Error Bars", yaxis_title="Rows / sec", yaxis_rangemode="tozero", height=420)
else:
    fig_tp = px.bar(
        df,
        x="workload",
        y="throughput_rows_per_sec",
        color="benchmark",
        text_auto=".0f",
        color_discrete_sequence=CHART_PALETTE,
        title="Measured Throughput (rows/sec)",
    )
    style_plotly(fig_tp, height=420)
    fig_tp.update_layout(yaxis_title="Rows / sec", yaxis_rangemode="tozero")

st.plotly_chart(fig_tp, use_container_width=True)
st.caption(
    "What this chart does NOT show: single-node Docker setup (1 RegionServer, 1 DataNode, 1 NodeManager); "
    "does not show multi-node network shuffle, cross-rack replication, or multi-RegionServer hotspot relief. "
    "`hbase pe` writes/reads its own `TestTable` rather than `sensor_readings`. "
    + ("Min/max error bars are omitted because `benchmarks.csv` stores single-value averages." if not has_minmax else "")
)

st.divider()
st.subheader("2. ImportTsv Direct vs HFile Bulk Load (`50k` and `1M` rows)")
imp_df = df[df["benchmark"] == "ImportTsv"].copy()
if imp_df.empty:
    st.info("No `ImportTsv` rows found in `benchmarks.csv`.")
else:
    c1, c2 = st.columns(2)
    with c1:
        fig_dur = px.bar(
            imp_df,
            x="workload",
            y="avg_duration_ms",
            color="workload",
            text_auto=".0f",
            color_discrete_sequence=CHART_PALETTE,
            title="ImportTsv Total Duration (ms, lower is faster)",
        )
        style_plotly(fig_dur, height=360)
        fig_dur.update_layout(yaxis_rangemode="tozero", showlegend=False)
        st.plotly_chart(fig_dur, use_container_width=True)
    with c2:
        fig_imp_tp = px.bar(
            imp_df,
            x="workload",
            y="throughput_rows_per_sec",
            color="workload",
            text_auto=".1f",
            color_discrete_sequence=CHART_PALETTE,
            title="ImportTsv Throughput (rows/sec, higher is faster)",
        )
        style_plotly(fig_imp_tp, height=360)
        fig_imp_tp.update_layout(yaxis_rangemode="tozero", showlegend=False)
        st.plotly_chart(fig_imp_tp, use_container_width=True)
    st.caption(
        "What this chart does NOT show: HFile bulk load showed NO advantage over direct ImportTsv at 50k and 1M rows "
        "on a single NodeManager because YARN container startup and sequential reducer execution dominate small/medium jobs."
    )

st.divider()
st.subheader("3. `hbase pe` Latency Percentiles (`p50` / `p95` / `p99`)")
pe_df = df[df["benchmark"] == "hbase_pe"].copy()
if pe_df.empty:
    st.info("No `hbase_pe` rows found in `benchmarks.csv`.")
else:
    pe_melt = pe_df.melt(
        id_vars=["workload"],
        value_vars=["p50_us", "p95_us", "p99_us"],
        var_name="Percentile",
        value_name="Latency (µs)",
    )
    fig_lat = px.bar(
        pe_melt,
        x="workload",
        y="Latency (µs)",
        color="Percentile",
        barmode="group",
        color_discrete_sequence=["#34D399", "#FACC15", "#F472B6"],
        title="HBase PerformanceEvaluation Latency (µs)",
    )
    style_plotly(fig_lat, height=380)
    fig_lat.update_layout(yaxis_rangemode="tozero")
    st.plotly_chart(fig_lat, use_container_width=True)
    st.caption(
        "What this chart does NOT show: `hbase pe` benchmarks HBase's built-in `TestTable` on a single RegionServer "
        "with simulated single-machine storage; it does not measure real network hops or `sensor_readings` schema filters."
    )

st.divider()
st.subheader("4. Additional Saved Benchmark Files (Streaming / Client Latency)")
if not extra_csvs:
    st.info(
        "No additional CSV files found in `benchmark-results/` beyond `benchmarks.csv`. "
        "Add Streaming job or happybase client latency CSVs to `benchmark-results/` to chart them here automatically."
    )
else:
    for fname in extra_csvs:
        st.markdown(f"**`{fname}`**")
        st.dataframe(pd.read_csv(BENCH_DIR / fname), use_container_width=True, hide_index=True)

with st.expander("Raw `benchmark-results/benchmarks.csv`", expanded=False):
    st.dataframe(df, use_container_width=True, hide_index=True)
