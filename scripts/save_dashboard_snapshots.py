"""Save JSON snapshots of live Hadoop/HBase/Analytics/Benchmark data for demo-day offline safety."""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DIR = REPO_ROOT / "dashboard"
SNAPSHOT_DIR = DASHBOARD_DIR / "snapshots"
BENCH_CSV = REPO_ROOT / "benchmark-results" / "benchmarks.csv"

sys.path.insert(0, str(DASHBOARD_DIR))


def _write_json(name: str, data: Any) -> None:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = SNAPSHOT_DIR / name
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Saved {out_path.relative_to(REPO_ROOT)}")


def save_benchmarks_snapshot() -> None:
    if not BENCH_CSV.exists():
        print(f"Skipping benchmarks.json ({BENCH_CSV} not found)")
        return
    df = pd.read_csv(BENCH_CSV)
    _write_json("benchmarks.json", {"benchmarks": df.where(pd.notnull(df), None).to_dict(orient="records")})


def save_live_snapshots() -> None:
    from utils.hbase_client import (
        get_latest_for_sensors,
        get_table_metadata,
        scan_filtered,
        scan_sensor_range,
    )
    from utils.hdfs_client import get_cluster_overview, list_hdfs_dir, read_hdfs_text

    overview = get_cluster_overview()
    _write_json("cluster_overview.json", overview)

    hdfs_dirs = ["/iot", "/iot/raw", "/iot/staging", "/iot/hfiles", "/iot/analytics", "/iot/archive"]
    hdfs_snap: Dict[str, List[Dict[str, Any]]] = {}
    for d in hdfs_dirs:
        try:
            hdfs_snap[d] = list_hdfs_dir(d)
        except Exception as exc:
            print(f"Warning listing {d}: {exc}")
    _write_json("hdfs_explorer.json", hdfs_snap)

    def _read_tsv(hdfs_dir: str, cols: List[str]) -> List[Dict[str, Any]]:
        entries = list_hdfs_dir(hdfs_dir)
        chunks = []
        for entry in entries:
            size_val = entry.get("size_bytes", entry.get("length", 0))
            if entry.get("type") == "FILE" and size_val > 0:
                name = entry.get("name") or entry.get("pathSuffix", "")
                if not name.startswith("_") and not name.startswith("."):
                    chunks.append(read_hdfs_text(f"{hdfs_dir}/{name}", max_bytes=2 * 1024 * 1024))
        if not chunks:
            return []
        df = pd.read_csv(io.StringIO("\n".join(chunks)), sep="\t", header=None, names=cols, na_values=["\\N", "NULL", ""])
        return df.where(pd.notnull(df), None).to_dict(orient="records")

    analytics_snap = {
        "hive_daily_avg_50k": _read_tsv(
            "/iot/analytics/hive_daily_avg_50k",
            ["sensor_id", "event_date", "valid_readings", "avg_temp_c", "avg_humidity_pct", "avg_gas_ppm"],
        ),
        "hive_anomalies_50k": _read_tsv(
            "/iot/analytics/hive_anomalies_50k",
            ["sensor_id", "total_readings", "total_anomalies", "sensor_dropouts"],
        ),
        "hive_vent_off_50k": _read_tsv(
            "/iot/analytics/hive_vent_off_50k",
            ["sensor_id", "vent_off_readings", "vent_off_minutes", "vent_off_hours"],
        ),
        "hive_gas_events_50k": _read_tsv(
            "/iot/analytics/hive_gas_events_50k",
            ["sensor_id", "gas_above_250_count", "max_gas_ppm"],
        ),
        "mr_daily_avg_50k": _read_tsv(
            "/iot/analytics/mr_daily_avg_50k",
            ["sensor_id", "event_date", "valid_readings", "avg_temp_c", "avg_humidity_pct", "avg_gas_ppm"],
        ),
    }
    _write_json("analytics.json", analytics_snap)

    _write_json("hbase_metadata.json", get_table_metadata("sensor_readings"))
    sensors = ["ESP32-S3-ZoneA", "ESP32-S3-ZoneB", "ESP32-S3-ZoneC"]
    _write_json("hbase_latest.json", get_latest_for_sensors(sensors, "sensor_readings"))
    _write_json("hbase_range_sample.json", scan_sensor_range("ESP32-S3-ZoneA", 0, 9223372036854775807, limit=300))
    _write_json(
        "hbase_anomalies.json",
        scan_filtered("SingleColumnValueFilter('meta','anomaly_flag',=,'binary:1')", 0, 9223372036854775807, limit=150),
    )
    _write_json(
        "hbase_gas_alerts.json",
        scan_filtered("SingleColumnValueFilter('m','gas_ppm',>,'binary:0250.00')", 0, 9223372036854775807, limit=150),
    )

    # Capture real Thrift write latencies on separate sensor_readings_demo table
    import hashlib
    import time
    from datetime import datetime, timezone
    import happybase
    from utils.hbase_client import MAX_LONG, THRIFT_HOST, THRIFT_PORT, THRIFT_TIMEOUT_MS

    conn = happybase.Connection(host=THRIFT_HOST, port=THRIFT_PORT, timeout=THRIFT_TIMEOUT_MS)
    conn.open()
    try:
        demo_table = "sensor_readings_demo"
        existing = {t.decode("utf-8", errors="replace") for t in conn.tables()}
        if demo_table not in existing:
            conn.create_table(demo_table, {"m": {"max_versions": 1}, "meta": {"max_versions": 1}})
        tbl = conn.table(demo_table)
        sensors = ["ESP32-S3-ZoneA", "ESP32-S3-ZoneB", "ESP32-S3-ZoneC"]
        base_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        latencies_ms: List[float] = []
        for i in range(200):
            sid = sensors[i % len(sensors)]
            ts_ms = base_ms + i * 1000
            rev = MAX_LONG - ts_ms
            rk = f"{sid}_{rev:019d}".encode("utf-8")
            digest = hashlib.sha256(f"{sid}:{ts_ms}".encode("utf-8")).hexdigest()
            soil_sim = 30.0 + (int(digest[:8], 16) % 2500) / 100.0
            gas_ppm = 120.0 + (i % 35) * 4.5
            payload = {
                b"m:temperature": f"{25.0 + (i % 15) * 0.3:06.2f}".encode("utf-8"),
                b"m:humidity": f"{55.0 + (i % 20) * 0.4:06.2f}".encode("utf-8"),
                b"m:gas_ppm": f"{gas_ppm:07.2f}".encode("utf-8"),
                b"m:soil_moisture": f"{soil_sim:06.2f}".encode("utf-8"),
                b"meta:ventilation_status": b"ON" if i % 5 != 0 else b"OFF",
                b"meta:anomaly_flag": b"1" if gas_ppm > 250.0 else b"0",
                b"meta:sensor_dropout": b"0",
                b"meta:zone": sid.split("-")[-1].encode("utf-8"),
                b"meta:source": b"live_demo_simulated",
            }
            t0 = time.perf_counter()
            tbl.put(rk, payload)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        s_lat = sorted(latencies_ms)
        _write_json(
            "live_ingest_demo.json",
            {
                "latencies_ms": [round(x, 3) for x in latencies_ms],
                "p50_ms": round(s_lat[int(round(0.50 * (len(s_lat) - 1)))], 3),
                "p95_ms": round(s_lat[int(round(0.95 * (len(s_lat) - 1)))], 3),
                "p99_ms": round(s_lat[int(round(0.99 * (len(s_lat) - 1)))], 3),
            },
        )
    finally:
        conn.close()


def save_dataset_profile() -> None:
    csv_path = REPO_ROOT / "data" / "smart_poultry_iot_sensor_data.csv"
    if not csv_path.exists():
        print(f"Skipping dataset_profile.json ({csv_path} not found)")
        return
    df = pd.read_csv(csv_path)
    df["Timestamp"] = pd.to_datetime(df["Timestamp"], errors="coerce")
    df["is_dropout"] = (df["Temperature_C"] == 0.0) & (df["Humidity_Percent"] == 0.0)
    df["hour"] = df["Timestamp"].dt.hour

    valid = df[~df["is_dropout"]].copy()
    hourly = (
        valid.groupby("hour", as_index=False)[["Temperature_C", "Humidity_Percent", "MQ2_Gas_ppm"]]
        .mean()
        .round(2)
        .sort_values("hour")
    )

    per_sensor = []
    for sid, grp in df.groupby("Sensor_ID"):
        drop_cnt = int(grp["is_dropout"].sum())
        anom_cnt = int((grp["Anomaly_Flag"] == 1).sum())
        vent_off = int((grp["Ventilation_Status"] == "OFF").sum())
        total_cnt = int(len(grp))
        per_sensor.append(
            {
                "sensor_id": str(sid),
                "total_rows": total_cnt,
                "normal_rows": max(0, total_cnt - anom_cnt),
                "anomalies": anom_cnt,
                "dropouts": drop_cnt,
                "vent_off": vent_off,
            }
        )

    profile = {
        "total_rows": int(len(df)),
        "sensors": sorted(df["Sensor_ID"].dropna().astype(str).unique().tolist()),
        "start_time": str(df["Timestamp"].min()),
        "end_time": str(df["Timestamp"].max()),
        "dropouts": int(df["is_dropout"].sum()),
        "anomalies": int((df["Anomaly_Flag"] == 1).sum()),
        "vent_off_rows": int((df["Ventilation_Status"] == "OFF").sum()),
        "per_sensor": per_sensor,
        "hourly_cycle": hourly.to_dict(orient="records"),
    }
    _write_json("dataset_profile.json", profile)


def main() -> None:
    parser = argparse.ArgumentParser(description="Save dashboard snapshots from live Hadoop/HBase services.")
    parser.add_argument("--benchmarks-only", action="store_true", help="Only save benchmarks.json from CSV.")
    args = parser.parse_args()

    save_benchmarks_snapshot()
    save_dataset_profile()
    if not args.benchmarks_only:
        save_live_snapshots()


if __name__ == "__main__":
    main()
