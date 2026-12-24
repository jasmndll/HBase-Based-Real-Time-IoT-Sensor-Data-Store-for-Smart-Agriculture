# HBase Schema Design & Justification

## 1. Table Overview
- **Table Name:** `sensor_readings`
- **Column Families:** `m` (measurements) and `meta` (metadata & flags)
- **Storage Backend:** HDFS (`hdfs://namenode:9000/hbase`)

## 2. Row Key Design
- **Format:** `<sensorId>_<19-digit-reversedTimestamp>` (e.g., `ESP32-S3-ZoneA_9223370254630675807`)
- **Reversed Timestamp:** `9223372036854775807 - epochMillis` (`sys.maxsize - epoch_ms` in Python) sorts newest readings first so the latest reading for a sensor is the first row under `sensorId_`.
- **Pre-splits:** Pre-split on sensor-ID boundaries so regions distribute cleanly without waiting for automatic splits.

## 3. Column Families & Qualifiers
| Family | Qualifier | Format / Values | Notes |
| :--- | :--- | :--- | :--- |
| `m` | `temperature` | `%06.2f` | °C (`000.00` on dropout rows) |
| `m` | `humidity` | `%06.2f` | % (`000.00` on dropout rows) |
| `m` | `gas_ppm` | `%07.2f` | 7-char zero-padded for lexicographical filter accuracy |
| `m` | `soil_moisture` | `%06.2f` | Deterministic simulated column (`source=replay`) |
| `meta` | `ventilation_status` | `ON` / `OFF` | Real ventilation state |
| `meta` | `anomaly_flag` | `0` / `1` | Real anomaly flag |
| `meta` | `zone` | `ZoneA` / `ZoneB` / `ZoneC` | Parsed from `Sensor_ID` |
| `meta` | `sensor_dropout` | `true` / `false` | `true` when `temperature == 0.0 && humidity == 0.0` |
| `meta` | `source` | `replay` / `synthetic` | Data provenance |

## 4. Table Properties
- **`TTL => FOREVER`** (`HBASE_TTL` configurable; `2592000` / 30 days in real-time production) — event time is in the row key, while HBase cell timestamps use ingestion wall-clock time so historical CSV data is never expired on load.
- **`VERSIONS => 1`**, **`COMPRESSION => 'GZ'`**, **`DATA_BLOCK_ENCODING => 'FAST_DIFF'`**, **`BLOOMFILTER => 'ROW'`**.
