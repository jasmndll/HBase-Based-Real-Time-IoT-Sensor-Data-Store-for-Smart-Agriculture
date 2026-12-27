"""Batch Analytics page: reads Hive and MapReduce outputs from HDFS /iot/analytics."""

from __future__ import annotations

import io
from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from utils.hdfs_client import ServiceUnavailableError, list_hdfs_dir, read_hdfs_text
from utils.ui import CHART_PALETTE, apply_projector_theme, load_snapshot_json, sidebar_data_mode, style_plotly


st.set_page_config(page_title="Batch Analytics", page_icon="📊", layout="wide")
apply_projector_theme()

mode = sidebar_data_mode()
st.title("Batch Analytics (`/iot/analytics`)")
st.caption("Reads pre-computed Hive and Hadoop Streaming outputs from HDFS via WebHDFS (never runs Hive from the UI).")


def _read_hdfs_tsv(hdfs_dir: str, columns: List[str]) -> pd.DataFrame:
    entries = list_hdfs_dir(hdfs_dir)
    chunks: List[str] = []
    for entry in entries:
        size_val = entry.get("size_bytes", entry.get("length", 0))
        if entry.get("type") == "FILE" and size_val > 0:
            name = entry.get("name") or entry.get("pathSuffix", "")
            if name.startswith("_") or name.startswith("."):
                continue
            text = read_hdfs_text(f"{hdfs_dir.rstrip('/')}/{name}", max_bytes=2 * 1024 * 1024)
            if text:
                chunks.append(text)
    if not chunks:
        return pd.DataFrame(columns=columns)
    raw = "\n".join(chunks)
    df = pd.read_csv(io.StringIO(raw), sep="\t", header=None, names=columns, na_values=["\\N", "NULL", ""])
    return df


def _load_analytics(data_mode: str) -> Dict[str, pd.DataFrame]:
    if data_mode == "Saved snapshot":
        snap = load_snapshot_json("analytics.json")
        if not snap:
            raise ServiceUnavailableError("Saved snapshot dashboard/snapshots/analytics.json not found.")
        return {k: pd.DataFrame(v) for k, v in snap.items()}

    return {
        "hive_daily_avg_50k": _read_hdfs_tsv(
            "/iot/analytics/hive_daily_avg_50k",
            ["sensor_id", "event_date", "valid_readings", "avg_temp_c", "avg_humidity_pct", "avg_gas_ppm"],
        ),
        "hive_anomalies_50k": _read_hdfs_tsv(
            "/iot/analytics/hive_anomalies_50k",
            ["sensor_id", "total_readings", "total_anomalies", "sensor_dropouts"],
        ),
        "hive_vent_off_50k": _read_hdfs_tsv(
            "/iot/analytics/hive_vent_off_50k",
            ["sensor_id", "vent_off_readings", "vent_off_minutes", "vent_off_hours"],
        ),
        "hive_gas_events_50k": _read_hdfs_tsv(
            "/iot/analytics/hive_gas_events_50k",
            ["sensor_id", "gas_above_250_count", "max_gas_ppm"],
        ),
        "mr_daily_avg_50k": _read_hdfs_tsv(
            "/iot/analytics/mr_daily_avg_50k",
            ["sensor_id", "event_date", "valid_readings", "avg_temp_c", "avg_humidity_pct", "avg_gas_ppm"],
        ),
    }


try:
    tables = _load_analytics(mode)
except ServiceUnavailableError as exc:
    st.error(f"Could not load batch analytics: {exc}")
    st.stop()
except Exception as exc:
    st.error(f"Unexpected error loading analytics: {exc}")
    st.stop()

daily_df = tables.get("hive_daily_avg_50k", pd.DataFrame())
anom_df = tables.get("hive_anomalies_50k", pd.DataFrame())
vent_df = tables.get("hive_vent_off_50k", pd.DataFrame())
gas_df = tables.get("hive_gas_events_50k", pd.DataFrame())
mr_df = tables.get("mr_daily_avg_50k", pd.DataFrame())

sensor_set = set()
if "sensor_id" in daily_df.columns:
    sensor_set |= set(daily_df["sensor_id"].dropna().astype(str).tolist())
if "sensor_id" in anom_df.columns:
    sensor_set |= set(anom_df["sensor_id"].dropna().astype(str).tolist())
sensors = sorted(sensor_set)

selected_sensor = st.selectbox("Filter by Sensor", options=["All sensors"] + sensors, index=0)


def _filter_sensor(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or selected_sensor == "All sensors":
        return df
    return df[df["sensor_id"].astype(str) == selected_sensor]


st.subheader("Daily Averages (Dropouts Excluded)")
f_daily = _filter_sensor(daily_df)
if f_daily.empty:
    st.info("No rows found in `/iot/analytics/hive_daily_avg_50k`.")
else:
    f_daily = f_daily.copy()
    for col in ["valid_readings", "avg_temp_c", "avg_humidity_pct", "avg_gas_ppm"]:
        f_daily[col] = pd.to_numeric(f_daily[col], errors="coerce")
    f_daily = f_daily.sort_values(["event_date", "sensor_id"])

    c1, c2 = st.columns(2)
    with c1:
        fig_t = px.line(
            f_daily,
            x="event_date",
            y="avg_temp_c",
            color="sensor_id",
            markers=True,
            color_discrete_sequence=CHART_PALETTE,
            title="Daily Avg Temperature (°C)",
        )
        style_plotly(fig_t, height=360)
        fig_t.update_layout(legend_title_text="Sensor")
        st.plotly_chart(fig_t, use_container_width=True)
    with c2:
        fig_g = px.line(
            f_daily,
            x="event_date",
            y="avg_gas_ppm",
            color="sensor_id",
            markers=True,
            color_discrete_sequence=CHART_PALETTE[2:] + CHART_PALETTE[:2],
            title="Daily Avg Gas (ppm)",
        )
        style_plotly(fig_g, height=360)
        fig_g.update_layout(legend_title_text="Sensor")
        st.plotly_chart(fig_g, use_container_width=True)

    with st.expander("Daily Averages Table (Hive vs MapReduce Streaming)", expanded=False):
        st.write("**Hive (`/iot/analytics/hive_daily_avg_50k`)**")
        st.dataframe(f_daily, use_container_width=True, hide_index=True)
        f_mr = _filter_sensor(mr_df)
        if not f_mr.empty:
            st.write("**Hadoop Streaming (`/iot/analytics/mr_daily_avg_50k`)**")
            st.dataframe(f_mr, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Anomalies, Dropouts, Ventilation-OFF & Gas Thresholds")

f_anom = _filter_sensor(anom_df)
f_vent = _filter_sensor(vent_df)
f_gas = _filter_sensor(gas_df)

col_a, col_b = st.columns(2)
with col_a:
    if f_anom.empty:
        st.info("No rows found in `/iot/analytics/hive_anomalies_50k`.")
    else:
        a_plot = f_anom.copy()
        for col in ["total_readings", "total_anomalies", "sensor_dropouts"]:
            a_plot[col] = pd.to_numeric(a_plot[col], errors="coerce")
        melted = a_plot.melt(
            id_vars=["sensor_id"],
            value_vars=["total_anomalies", "sensor_dropouts"],
            var_name="Metric",
            value_name="Count",
        )
        fig_a = px.bar(
            melted,
            x="sensor_id",
            y="Count",
            color="Metric",
            barmode="group",
            color_discrete_sequence=["#EF4444", "#FACC15"],
            title="Anomaly Flags vs Sensor Dropouts per Sensor",
        )
        style_plotly(fig_a, height=360)
        st.plotly_chart(fig_a, use_container_width=True)
        st.dataframe(a_plot, use_container_width=True, hide_index=True)

with col_b:
    if f_vent.empty and f_gas.empty:
        st.info("No ventilation or gas event rows found in `/iot/analytics`.")
    else:
        if not f_vent.empty and not f_gas.empty:
            v_plot = f_vent.copy()
            g_plot = f_gas.copy()
            v_plot["vent_off_hours"] = pd.to_numeric(v_plot["vent_off_hours"], errors="coerce")
            g_plot["gas_above_250_count"] = pd.to_numeric(g_plot["gas_above_250_count"], errors="coerce")
            merged_vg = pd.merge(
                v_plot[["sensor_id", "vent_off_hours"]],
                g_plot[["sensor_id", "gas_above_250_count"]],
                on="sensor_id",
                how="outer",
            ).melt(id_vars=["sensor_id"], var_name="Metric", value_name="Value")
            fig_vg = px.bar(
                merged_vg,
                x="sensor_id",
                y="Value",
                color="Metric",
                barmode="group",
                color_discrete_sequence=["#A78BFA", "#34D399"],
                title="Ventilation-OFF Hours & Gas > 250 ppm Events",
            )
            style_plotly(fig_vg, height=360)
            st.plotly_chart(fig_vg, use_container_width=True)
        if not f_vent.empty:
            st.markdown("**Ventilation-OFF Duration (`/iot/analytics/hive_vent_off_50k`)**")
            st.dataframe(f_vent, use_container_width=True, hide_index=True)
        if not f_gas.empty:
            st.markdown("**Gas > 250 ppm Events (`/iot/analytics/hive_gas_events_50k`)**")
            st.dataframe(f_gas, use_container_width=True, hide_index=True)

dataset_profile = load_snapshot_json("dataset_profile.json")
if dataset_profile:
    st.divider()
    st.subheader("Dataset Profile & 24-Hour Diurnal Cycle (`smart_poultry_iot_sensor_data.csv`)")
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Total Rows", f"{dataset_profile['total_rows']:,}")
    p2.metric("Sensors", f"{len(dataset_profile['sensors'])}")
    p3.metric("Anomalies", f"{dataset_profile['anomalies']:,}")
    p4.metric("Sensor Dropouts", f"{dataset_profile['dropouts']:,}")

    dc1, dc2 = st.columns(2)
    with dc1:
        hdf = pd.DataFrame(dataset_profile.get("hourly_cycle", []))
        if not hdf.empty:
            fig_h = make_subplots(specs=[[{"secondary_y": True}]])
            fig_h.add_trace(
                go.Scatter(
                    x=hdf["hour"],
                    y=hdf["Temperature_C"],
                    name="Avg Temp (°C)",
                    mode="lines+markers",
                    line=dict(color="#FB923C", width=3),
                ),
                secondary_y=False,
            )
            fig_h.add_trace(
                go.Scatter(
                    x=hdf["hour"],
                    y=hdf["Humidity_Percent"],
                    name="Avg Humidity (%)",
                    mode="lines+markers",
                    line=dict(color="#38BDF8", width=3),
                ),
                secondary_y=True,
            )
            style_plotly(fig_h, height=360)
            fig_h.update_layout(title="24-Hour Diurnal Cycle (Dropouts Excluded)")
            fig_h.update_xaxes(title_text="Hour of Day (0–23)")
            fig_h.update_yaxes(title_text="Temp (°C)", secondary_y=False)
            fig_h.update_yaxes(title_text="Humidity (%)", secondary_y=True)
            st.plotly_chart(fig_h, use_container_width=True)
    with dc2:
        sdf = pd.DataFrame(dataset_profile.get("per_sensor", []))
        if not sdf.empty:
            if selected_sensor != "All sensors":
                sdf = sdf[sdf["sensor_id"].astype(str) == selected_sensor]
            if not sdf.empty:
                melted_s = sdf.melt(
                    id_vars=["sensor_id"],
                    value_vars=["anomalies", "dropouts", "vent_off"],
                    var_name="Category",
                    value_name="Rows",
                )
                fig_s = px.bar(
                    melted_s,
                    x="sensor_id",
                    y="Rows",
                    color="Category",
                    barmode="group",
                    color_discrete_sequence=[CHART_PALETTE[4], CHART_PALETTE[5], CHART_PALETTE[3]],
                    title="Dataset Events by Sensor",
                )
                style_plotly(fig_s, height=360)
                st.plotly_chart(fig_s, use_container_width=True)
