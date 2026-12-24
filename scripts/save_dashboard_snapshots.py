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
            if entry.get("type") == "FILE" and entry.get("length", 0) > 0:
                name = entry.get("pathSuffix", "")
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Save dashboard snapshots from live Hadoop/HBase services.")
    parser.add_argument("--benchmarks-only", action="store_true", help="Only save benchmarks.json from CSV.")
    args = parser.parse_args()

    save_benchmarks_snapshot()
    if not args.benchmarks_only:
        save_live_snapshots()


if __name__ == "__main__":
    main()
