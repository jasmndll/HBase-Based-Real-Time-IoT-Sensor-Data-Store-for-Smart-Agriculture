#!/usr/bin/env python3
"""
Phase 2: Synthetic 1,000,000-row IoT Sensor Dataset Generator
Generates a CSV matching the exact schema of smart_poultry_iot_sensor_data.csv
across 500 sensors (ESP32-S3-ZoneA-0001 .. ESP32-S3-ZoneJ-0500) for HDFS data-lake,
HBase bulk-load, and MapReduce/Hive scale experiments.

Usage:
    python3 scripts/generate_synthetic_csv.py [--rows 1000000] [--out data/synthetic_1m_iot_sensor_data.csv]
"""
import argparse
import datetime
import math
import os
import random


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=1_000_000)
    parser.add_argument("--sensors", type=int, default=500)
    parser.add_argument("--zones", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="data/synthetic_1m_iot_sensor_data.csv")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    rng = random.Random(args.seed)
    start_dt = datetime.datetime(2026, 1, 1, 0, 0, 0, tzinfo=datetime.timezone.utc)

    zones = [f"Zone{chr(ord('A') + i)}" for i in range(args.zones)]
    sensor_ids = [
        f"ESP32-S3-{zones[i % args.zones]}-{i + 1:04d}"
        for i in range(args.sensors)
    ]

    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("Timestamp,Sensor_ID,Temperature_C,Humidity_Percent,MQ2_Gas_ppm,Ventilation_Status,Anomaly_Flag\n")
        for i in range(args.rows):
            ts_dt = start_dt + datetime.timedelta(seconds=i * 15)
            ts_str = ts_dt.strftime("%Y-%m-%d %H:%M:%S")
            sensor_id = sensor_ids[i % args.sensors]

            hour = ts_dt.hour + ts_dt.minute / 60.0
            temp = round(max(5.0, min(50.0, 26.5 + 8.5 * math.sin((hour - 8.0) * math.pi / 12.0) + rng.gauss(0, 0.8))), 2)
            hum = round(max(15.0, min(98.0, 62.0 - 20.0 * math.sin((hour - 8.0) * math.pi / 12.0) + rng.gauss(0, 2.5))), 2)
            gas = round(max(50.0, min(350.0, 150.0 + rng.gauss(0, 25.0))), 2)
            vent = "ON" if (temp > 28.0 or gas > 220.0 or rng.random() < 0.78) else "OFF"
            anomaly = 0

            r = rng.random()
            if r < 0.016:
                # Sensor dropout (0.0 temp and 0.0 humidity)
                temp = 0.0
                hum = 0.0
                anomaly = 1
            elif r < 0.05:
                # Gas spike anomaly
                gas = round(450.0 + rng.random() * 850.0, 2)
                anomaly = 1

            f.write(f"{ts_str},{sensor_id},{temp},{hum},{gas},{vent},{anomaly}\n")

    size_mb = os.path.getsize(args.out) / (1024 * 1024)
    print(f"Generated {args.rows} rows -> {args.out} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
