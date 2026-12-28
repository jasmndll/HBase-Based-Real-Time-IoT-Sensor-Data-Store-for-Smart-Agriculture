"""Live Ingest Demo: inserts N readings one-by-one into a SEPARATE sensor_readings_demo table."""

from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone
from typing import Dict, List

import happybase
import pandas as pd
import plotly.express as px
import streamlit as st

from utils.hbase_client import MAX_LONG, THRIFT_HOST, THRIFT_PORT, THRIFT_TIMEOUT_MS
from utils.hdfs_client import ServiceUnavailableError
from utils.ui import apply_projector_theme, load_snapshot_json, sidebar_data_mode, style_plotly


DEMO_TABLE = "sensor_readings_demo"
DEMO_SENSORS = ["ESP32-S3-ZoneA", "ESP32-S3-ZoneB", "ESP32-S3-ZoneC"]

st.set_page_config(page_title="Live Ingest Demo", page_icon="🚀", layout="wide")
apply_projector_theme()

mode = sidebar_data_mode()
st.title("Live Ingest Demo (`sensor_readings_demo`)")
st.caption(
    "Writes synthetic sensor readings one-by-one via HBase Thrift (`happybase`) into a **separate** demo table "
    "(`sensor_readings_demo`), leaving `sensor_readings` untouched."
)

if mode == "Saved snapshot":
    snap = load_snapshot_json("live_ingest_demo.json")
    st.info("Snapshot mode is active. Switch sidebar to **Live cluster** to run new live writes against HBase Thrift.")
    if snap and snap.get("latencies_ms"):
        lats = snap["latencies_ms"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Captured Writes", f"{len(lats):,}")
        m2.metric("p50 Write Latency", f"{snap.get('p50_ms', 0):.2f} ms")
        m3.metric("p95 Write Latency", f"{snap.get('p95_ms', 0):.2f} ms")
        m4.metric("p99 Write Latency", f"{snap.get('p99_ms', 0):.2f} ms")

        lat_df = pd.DataFrame({"Write #": list(range(1, len(lats) + 1)), "Latency (ms)": lats})
        fig = px.area(
            lat_df,
            x="Write #",
            y="Latency (ms)",
            color_discrete_sequence=["#34D399"],
            title="Saved Per-Write Latency (ms) via HBase Thrift (`sensor_readings_demo`)",
        )
        p95_val = float(snap.get("p95_ms", 0))
        fig.add_hline(y=p95_val, line_dash="dash", line_color="#FB923C", annotation_text=f"p95 = {p95_val:.2f} ms")
        style_plotly(fig, height=360)
        fig.update_layout(yaxis_rangemode="tozero")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("No saved Live Ingest snapshot (`dashboard/snapshots/live_ingest_demo.json`) found.")
    st.stop()


def _get_conn() -> happybase.Connection:
    try:
        conn = happybase.Connection(host=THRIFT_HOST, port=THRIFT_PORT, timeout=THRIFT_TIMEOUT_MS)
        conn.open()
        return conn
    except Exception as exc:
        raise ServiceUnavailableError(f"HBase Thrift ({THRIFT_HOST}:{THRIFT_PORT}) unreachable: {exc}") from exc


def _ensure_demo_table(conn: happybase.Connection) -> None:
    tables = {t.decode("utf-8", errors="replace") for t in conn.tables()}
    if DEMO_TABLE not in tables:
        conn.create_table(DEMO_TABLE, {"m": {"max_versions": 1}, "meta": {"max_versions": 1}})


def _count_rows(conn: happybase.Connection) -> int:
    tables = {t.decode("utf-8", errors="replace") for t in conn.tables()}
    if DEMO_TABLE not in tables:
        return 0
    table = conn.table(DEMO_TABLE)
    return sum(1 for _ in table.scan(limit=10000))


def _reset_demo_table() -> None:
    conn = _get_conn()
    try:
        tables = {t.decode("utf-8", errors="replace") for t in conn.tables()}
        if DEMO_TABLE in tables:
            conn.disable_table(DEMO_TABLE)
            conn.delete_table(DEMO_TABLE)
        conn.create_table(DEMO_TABLE, {"m": {"max_versions": 1}, "meta": {"max_versions": 1}})
    finally:
        conn.close()


def _deterministic_soil_moisture(sensor_id: str, ts_ms: int) -> float:
    digest = hashlib.sha256(f"{sensor_id}:{ts_ms}".encode("utf-8")).hexdigest()
    return 30.0 + (int(digest[:8], 16) % 2500) / 100.0


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = int(round((p / 100.0) * (len(sorted_vals) - 1)))
    return sorted_vals[max(0, min(idx, len(sorted_vals) - 1))]


c_ctrl1, c_ctrl2, c_ctrl3 = st.columns([2, 1, 1])
with c_ctrl1:
    num_rows = st.number_input("Readings to insert (`N`)", min_value=10, max_value=2000, value=200, step=50)
with c_ctrl2:
    run_clicked = st.button("Insert N Readings", type="primary", use_container_width=True)
with c_ctrl3:
    reset_clicked = st.button("Reset demo table", use_container_width=True)

if reset_clicked:
    try:
        _reset_demo_table()
        st.success(f"`{DEMO_TABLE}` was dropped and recreated empty.")
    except ServiceUnavailableError as exc:
        st.error(str(exc))

try:
    conn = _get_conn()
    try:
        _ensure_demo_table(conn)
        initial_count = _count_rows(conn)
    finally:
        conn.close()
except Exception as exc:
    st.error(
        f"Could not connect to HBase Thrift ({THRIFT_HOST}:{THRIFT_PORT}): {exc}. "
        "Confirm HBase + Thrift are running inside `agri-hadoop`, or switch to **Saved snapshot**."
    )
    st.stop()

count_placeholder = st.empty()
count_placeholder.metric(f"Rows in `{DEMO_TABLE}` (capped scan @ 10k)", f"{initial_count:,}")

if run_clicked:
    progress = st.progress(0, text="Starting live Thrift writes...")
    latencies_ms: List[float] = []
    base_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    try:
        conn = _get_conn()
        _ensure_demo_table(conn)
        table = conn.table(DEMO_TABLE)
        for i in range(int(num_rows)):
            sensor_id = DEMO_SENSORS[i % len(DEMO_SENSORS)]
            ts_ms = base_ms + i * 1000
            rev = MAX_LONG - ts_ms
            row_key = f"{sensor_id}_{rev:019d}".encode("utf-8")

            temp_c = 25.0 + (i % 15) * 0.3
            hum_pct = 55.0 + (i % 20) * 0.4
            gas_ppm = 120.0 + (i % 35) * 4.5
            soil_sim = _deterministic_soil_moisture(sensor_id, ts_ms)
            anomaly = "1" if gas_ppm > 250.0 else "0"

            payload: Dict[bytes, bytes] = {
                b"m:temperature": f"{temp_c:06.2f}".encode("utf-8"),
                b"m:humidity": f"{hum_pct:06.2f}".encode("utf-8"),
                b"m:gas_ppm": f"{gas_ppm:07.2f}".encode("utf-8"),
                b"m:soil_moisture": f"{soil_sim:06.2f}".encode("utf-8"),
                b"meta:ventilation_status": b"ON" if i % 5 != 0 else b"OFF",
                b"meta:anomaly_flag": anomaly.encode("utf-8"),
                b"meta:sensor_dropout": b"0",
                b"meta:zone": sensor_id.split("-")[-1].encode("utf-8"),
                b"meta:source": b"live_demo_simulated",
            }
            t0 = time.perf_counter()
            table.put(row_key, payload)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            if (i + 1) % 20 == 0 or i + 1 == int(num_rows):
                progress.progress((i + 1) / int(num_rows), text=f"Inserted {i + 1}/{int(num_rows)} rows...")
                count_placeholder.metric(f"Rows in `{DEMO_TABLE}` (growing)", f"{initial_count + i + 1:,}")
        conn.close()
    except Exception as exc:
        st.error(f"Live ingest stopped with error: {exc}")
        st.stop()

    sorted_lat = sorted(latencies_ms)
    p50 = _percentile(sorted_lat, 50)
    p95 = _percentile(sorted_lat, 95)
    p99 = _percentile(sorted_lat, 99)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Inserted", f"{len(latencies_ms):,}")
    m2.metric("p50 Write Latency", f"{p50:.2f} ms")
    m3.metric("p95 Write Latency", f"{p95:.2f} ms")
    m4.metric("p99 Write Latency", f"{p99:.2f} ms")

    lat_df = pd.DataFrame({"Write #": list(range(1, len(latencies_ms) + 1)), "Latency (ms)": latencies_ms})
    fig = px.area(
        lat_df,
        x="Write #",
        y="Latency (ms)",
        color_discrete_sequence=["#34D399"],
        title="Per-Write Latency (ms) via HBase Thrift",
    )
    fig.add_hline(y=p95, line_dash="dash", line_color="#FB923C", annotation_text=f"p95 = {p95:.2f} ms")
    style_plotly(fig, height=360)
    fig.update_layout(yaxis_rangemode="tozero")
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        "Note: `soil_moisture` values written here are simulated. Measured latency reflects single-node Docker "
        "Thrift -> RegionServer round-trips on one machine."
    )
