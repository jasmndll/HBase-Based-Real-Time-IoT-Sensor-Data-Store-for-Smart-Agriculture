from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from utils.hbase_client import (
    get_latest_for_sensors,
    get_table_metadata,
    scan_filtered,
    scan_sensor_range,
)
from utils.hdfs_client import ServiceUnavailableError
from utils.ui import apply_projector_theme, load_snapshot_json, sidebar_data_mode, style_plotly

st.set_page_config(page_title="HBase Explorer", layout="wide")
apply_projector_theme()
mode = sidebar_data_mode()

st.title("HBase Serving Store Explorer (`sensor_readings`)")
st.caption("Low-latency queries via `happybase` -> HBase Thrift (9090). Note: `soil_moisture` is simulated.")

DEFAULT_SENSORS = [
    "ESP32-S3-ZoneA-0001",
    "ESP32-S3-ZoneB-0002",
    "ESP32-S3-ZoneC-0003",
    "ESP32-S3-ZoneA",
    "ESP32-S3-ZoneB",
    "ESP32-S3-ZoneC",
]

# 1. Table Metadata (Column Families & Regions)
with st.expander("Table Schema: Column Families & Pre-Split Regions", expanded=False):
    meta = None
    if mode == "Saved snapshot":
        meta = load_snapshot_json("hbase_metadata.json")
    else:
        try:
            meta = get_table_metadata("sensor_readings")
        except ServiceUnavailableError as exc:
            st.error(str(exc))
    if meta:
        c1, c2 = st.columns(2)
        c1.write("**Column Families**")
        c1.json(meta["families"])
        c2.write(f"**Regions ({len(meta['regions'])})**")
        c2.dataframe(pd.DataFrame(meta["regions"]), use_container_width=True, hide_index=True)

# 2. Latest Reading per Sensor
st.subheader("Latest Reading per Sensor")
latest_rows = None
if mode == "Saved snapshot":
    latest_rows = load_snapshot_json("hbase_latest.json")
else:
    try:
        latest_rows = get_latest_for_sensors(DEFAULT_SENSORS[:3], "sensor_readings")
        if not latest_rows:
            latest_rows = get_latest_for_sensors(DEFAULT_SENSORS[3:], "sensor_readings")
    except ServiceUnavailableError as exc:
        st.error(str(exc))

if latest_rows:
    st.dataframe(pd.DataFrame(latest_rows), use_container_width=True, hide_index=True)
elif latest_rows is not None:
    st.info("No rows found for default sensors in `sensor_readings`.")

st.divider()

# 3. Time-Range Scan & Sensor Chart
st.subheader("Time-Range Scan & Telemetry Chart")
col_a, col_b, col_c, col_d = st.columns(4)
chosen_sensor = col_a.text_input("Sensor ID", value="ESP32-S3-ZoneA-0001")
start_date = col_b.date_input("Start Date (UTC)", value=datetime(2026, 1, 1).date())
end_date = col_c.date_input("End Date (UTC)", value=datetime(2026, 6, 30).date())
row_limit = col_d.slider("Row Limit", min_value=50, max_value=2000, value=300, step=50)

start_ms = int(datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000)
end_ms = int(datetime.combine(end_date, datetime.max.time(), tzinfo=timezone.utc).timestamp() * 1000)

range_rows = None
if mode == "Saved snapshot":
    range_rows = load_snapshot_json("hbase_range_sample.json")
else:
    try:
        range_rows = scan_sensor_range(chosen_sensor.strip(), start_ms, end_ms, limit=row_limit)
    except ServiceUnavailableError as exc:
        st.error(str(exc))

if range_rows:
    df = pd.DataFrame(range_rows).sort_values("timestamp_ms")
    df["ts"] = pd.to_datetime(df["timestamp_ms"], unit="ms", utc=True)

    # Exclude dropouts from temp & humidity lines; keep gas line; mark dropouts grey & anomalies red
    temp_line = df["temperature"].where(~df["sensor_dropout"], None)
    hum_line = df["humidity"].where(~df["sensor_dropout"], None)

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=df["ts"], y=temp_line, name="Temperature (°C)", mode="lines",
            line=dict(color="#FB923C", width=2.5), fill="tozeroy", fillcolor="rgba(251, 146, 60, 0.10)",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["ts"], y=hum_line, name="Humidity (%)", mode="lines",
            line=dict(color="#38BDF8", width=2.5), fill="tozeroy", fillcolor="rgba(56, 189, 248, 0.10)",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["ts"], y=df["gas_ppm"], name="MQ2 Gas (ppm)", mode="lines",
            line=dict(color="#A78BFA", width=2),
        ),
        secondary_y=True,
    )

    drop_df = df[df["sensor_dropout"]]
    if not drop_df.empty:
        fig.add_trace(
            go.Scatter(
                x=drop_df["ts"],
                y=drop_df["temperature"],
                name="Sensor Dropout (excluded from lines)",
                mode="markers",
                marker=dict(color="#94A3B8", size=10, symbol="x"),
            ),
            secondary_y=False,
        )

    anom_df = df[df["anomaly_flag"] == 1]
    if not anom_df.empty:
        fig.add_trace(
            go.Scatter(
                x=anom_df["ts"],
                y=anom_df["gas_ppm"],
                name="Anomaly (anomaly_flag=1)",
                mode="markers",
                marker=dict(color="#EF4444", size=9, symbol="diamond"),
            ),
            secondary_y=True,
        )

    style_plotly(fig, height=450)
    fig.update_layout(title=f"Sensor Telemetry: {chosen_sensor} (soil_moisture is simulated)")
    fig.update_yaxes(title_text="Temp (°C) / Humidity (%)", secondary_y=False)
    fig.update_yaxes(title_text="Gas (ppm)", secondary_y=True)
    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(df.drop(columns=["ts"]), use_container_width=True, hide_index=True)
elif range_rows is not None:
    st.info("No rows returned for this sensor and time window.")

st.divider()

# 4. Anomaly View & Gas Threshold View
st.subheader("Filtered Views (Anomalies & Gas Threshold)")
tab_anom, tab_gas = st.tabs(["Anomalies (anomaly_flag = 1)", "Gas Above Threshold (m:gas_ppm > X)"])

with tab_anom:
    anom_limit = st.number_input("Max anomaly rows", min_value=10, max_value=500, value=100, key="anom_limit")
    anom_rows = None
    if mode == "Saved snapshot":
        anom_rows = load_snapshot_json("hbase_anomalies.json")
    else:
        try:
            anom_rows = scan_filtered(
                "SingleColumnValueFilter('meta', 'anomaly_flag', =, 'binary:1')",
                start_ms,
                end_ms,
                limit=int(anom_limit),
                sensor_id=chosen_sensor.strip() or None,
            )
        except ServiceUnavailableError as exc:
            st.error(str(exc))
    if anom_rows:
        st.dataframe(pd.DataFrame(anom_rows), use_container_width=True, hide_index=True)
    elif anom_rows is not None:
        st.info("No anomaly rows matched.")

with tab_gas:
    g1, g2 = st.columns(2)
    gas_thresh = g1.number_input("Gas Threshold (ppm)", min_value=50.0, max_value=2000.0, value=250.0, step=25.0)
    gas_limit = g2.number_input("Max gas alert rows", min_value=10, max_value=500, value=100, key="gas_limit")
    gas_rows = None
    if mode == "Saved snapshot":
        gas_rows = load_snapshot_json("hbase_gas_alerts.json")
    else:
        try:
            thresh_str = f"{gas_thresh:07.2f}"
            gas_rows = scan_filtered(
                f"SingleColumnValueFilter('m', 'gas_ppm', >, 'binary:{thresh_str}')",
                start_ms,
                end_ms,
                limit=int(gas_limit),
                sensor_id=chosen_sensor.strip() or None,
            )
        except ServiceUnavailableError as exc:
            st.error(str(exc))
    if gas_rows:
        st.dataframe(pd.DataFrame(gas_rows), use_container_width=True, hide_index=True)
    elif gas_rows is not None:
        st.info("No rows exceeded the gas threshold.")
