#!/usr/bin/env python3
"""
Phase 3: IoT Sensor CSV Preprocessor (Pure Python)
Reads raw CSV (smart_poultry_iot_sensor_data.csv or synthetic_1m_iot_sensor_data.csv),
validates every row, flags sensor dropouts (temp == 0.0 and humidity == 0.0),
computes deterministic simulated soil_moisture, formats zero-padded numeric strings
(%06.2f for temp/hum/soil_moisture, %07.2f for gas_ppm), builds HBase row key
<sensorId>_<19-digit-reversedTimestamp>, and emits:
  1) Headerless HBase ImportTsv TSV
  2) Headerless Hive/MapReduce analytics TSV
Prints a full validation report.
"""
import argparse
import datetime
import os
import zlib

MAX_LONG = 9223372036854775807


def deterministic_soil_moisture(sensor_id: str, epoch_ms: int, humidity: float, dropout: bool) -> float:
    """Pure deterministic function of (sensor_id, epoch_ms, humidity, dropout)."""
    sensor_hash = zlib.crc32(sensor_id.encode("utf-8")) & 0x7FFFFFFF
    base = 52.0 + (sensor_hash % 12)
    hours_in_cycle = ((epoch_ms / 3_600_000.0) + (sensor_hash % 24)) % 72.0
    drying = hours_in_cycle * 0.35
    humidity_corr = 0.0 if dropout else (humidity - 60.0) * 0.08
    row_seed = zlib.crc32(f"{sensor_id}:{epoch_ms}".encode("utf-8")) & 0xFF
    micro_noise = (row_seed / 255.0 - 0.5) * 0.6
    val = max(10.0, min(85.0, base - drying + humidity_corr + micro_noise))
    return round(val, 2)


def extract_zone(sensor_id: str) -> str:
    parts = sensor_id.split("-")
    for p in parts:
        if p.startswith("Zone"):
            return p
    return parts[-1] if parts else "Unknown"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--hbase-tsv", required=True)
    parser.add_argument("--hive-tsv", required=True)
    parser.add_argument("--source", choices=["replay", "synthetic"], required=True)
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.hbase_tsv), exist_ok=True)
    os.makedirs(os.path.dirname(args.hive_tsv), exist_ok=True)

    total_rows = 0
    valid_rows = 0
    malformed_rows = 0
    dropout_rows = 0
    anomaly_rows = 0
    vent_off_rows = 0
    sensor_counts = {}

    with (
        open(args.input, "r", encoding="utf-8") as fin,
        open(args.hbase_tsv, "w", encoding="utf-8", newline="\n") as fhbase,
        open(args.hive_tsv, "w", encoding="utf-8", newline="\n") as fhive,
    ):
        header = fin.readline().strip()
        expected = "Timestamp,Sensor_ID,Temperature_C,Humidity_Percent,MQ2_Gas_ppm,Ventilation_Status,Anomaly_Flag"
        if header != expected:
            raise ValueError(f"Unexpected header: {header}")

        for line in fin:
            line = line.strip()
            if not line:
                continue
            total_rows += 1
            parts = line.split(",")
            if len(parts) != 7:
                malformed_rows += 1
                continue

            try:
                ts_raw, sensor_id, temp_s, hum_s, gas_s, vent, anom_s = [p.strip() for p in parts]
                dt = datetime.datetime.strptime(ts_raw, "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc)
                epoch_ms = int(dt.timestamp() * 1000)
                event_date = ts_raw[:10]

                temp = float(temp_s)
                hum = float(hum_s)
                gas = float(gas_s)
                vent_u = vent.upper()
                if vent_u not in ("ON", "OFF"):
                    raise ValueError("Invalid ventilation")
                anom = int(anom_s)
                if anom not in (0, 1):
                    raise ValueError("Invalid anomaly flag")
            except ValueError:
                malformed_rows += 1
                continue

            valid_rows += 1
            dropout = (temp == 0.0 and hum == 0.0)
            if dropout:
                dropout_rows += 1
            if anom == 1:
                anomaly_rows += 1
            if vent_u == "OFF":
                vent_off_rows += 1
            sensor_counts[sensor_id] = sensor_counts.get(sensor_id, 0) + 1

            zone = extract_zone(sensor_id)
            soil_moisture = deterministic_soil_moisture(sensor_id, epoch_ms, hum, dropout)
            rev_ts = f"{MAX_LONG - epoch_ms:019d}"
            row_key = f"{sensor_id}_{rev_ts}"

            temp_fmt = f"{max(0.0, temp):06.2f}"
            hum_fmt = f"{max(0.0, hum):06.2f}"
            gas_fmt = f"{max(0.0, gas):07.2f}"
            moist_fmt = f"{soil_moisture:06.2f}"
            dropout_str = "true" if dropout else "false"

            fhbase.write(
                f"{row_key}\t{temp_fmt}\t{hum_fmt}\t{gas_fmt}\t{moist_fmt}\t"
                f"{vent_u}\t{anom}\t{zone}\t{dropout_str}\t{args.source}\n"
            )
            fhive.write(
                f"{epoch_ms}\t{event_date}\t{ts_raw}\t{sensor_id}\t{zone}\t"
                f"{temp:.2f}\t{hum:.2f}\t{gas:.2f}\t{soil_moisture:.2f}\t"
                f"{vent_u}\t{anom}\t{dropout_str}\t{args.source}\n"
            )

    print(f"=== Validation Report ({args.source}: {args.input}) ===")
    print(f"Total rows      : {total_rows}")
    print(f"Valid rows      : {valid_rows}")
    print(f"Malformed rows  : {malformed_rows}")
    print(f"Dropout count   : {dropout_rows}")
    print(f"Anomaly count   : {anomaly_rows}")
    print(f"Ventilation OFF : {vent_off_rows}")
    print(f"Distinct sensors: {len(sensor_counts)}")
    if len(sensor_counts) <= 10:
        print(f"Per-sensor rows : {sensor_counts}")


if __name__ == "__main__":
    main()
