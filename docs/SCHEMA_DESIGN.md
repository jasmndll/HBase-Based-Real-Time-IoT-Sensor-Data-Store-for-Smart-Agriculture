# Phase 2: HBase Schema Design & Justification

## 1. Table Overview
- **Table Name:** `sensor_readings` (and `sensor_readings_unsalted` for benchmark comparison)
- **Column Families:** `m` (measurements) and `meta` (metadata & flags)

---

## 2. Row Key Design (`rowkey.mode=salted|unsalted`)

Two modes are implemented behind `rowkey.mode` in `application.yaml`:

1. **`unsalted` (Default for 3-sensor real replay):** `<sensorId>_<19-digit-reversedTimestamp>`
   - Example: `ESP32-S3-ZoneA_9223370300123456789`
   - **Why default for real replay?** With only 3 real sensors (`ESP32-S3-ZoneA/B/C`), `hash(sensorId) % 16` can collide across buckets and **does not spread a single sensor's writes** across regions. Keeping the simpler `sensorId_reversedTimestamp` key avoids unnecessary prefix overhead while still giving O(1) latest-reading lookups and fast per-sensor range scans.
2. **`salted` (For high-cardinality synthetic scale benchmarks, 500–1,000 sensors):** `<2-digit-salt>_<sensorId>_<19-digit-reversedTimestamp>`
   - Example: `07_ESP32-S3-ZoneA-0001_9223370300123456789`
   - **`salt`:** `String.format("%02d", (sensorId.hashCode() & Integer.MAX_VALUE) % 16)`
   - **When salting pays off:** When hundreds or thousands of sensors write concurrently, sequential sensor IDs would otherwise hotspot on a single region. Deterministic salting distributes those 500–1,000 sensors across all 16 pre-split regions while still allowing O(1) prefix lookups for any known sensor.

---

## 3. Column Family & Qualifier Design

| Family | Qualifier | Format / Values | Notes |
| :--- | :--- | :--- | :--- |
| `m` | `temperature` | `%06.2f` | °C (`000.00` on dropout rows) |
| `m` | `humidity` | `%06.2f` | % (`000.00` on dropout rows) |
| `m` | `gas_ppm` | `%07.2f` | 7-char width so values ≥ `1000.00` in synthetic data sort lexicographically |
| `m` | `soil_moisture` | `%06.2f` | Simulated in `source=replay` (slow drying + loose humidity correlation) |
| `meta` | `ventilation_status` | `ON` / `OFF` | Real ventilation state |
| `meta` | `anomaly_flag` | `0` / `1` | Real anomaly flag |
| `meta` | `zone` | `ZoneA` / `ZoneB` / `ZoneC` | Parsed from `Sensor_ID` |
| `meta` | `sensor_dropout` | `true` / `false` | `true` when `temperature == 0.0 && humidity == 0.0` (kept separate from `anomaly_flag`) |
| `meta` | `source` | `replay` / `synthetic` | `replay` implies `soil_moisture` is simulated |

**Why keep column families to 2?**
In HBase, each column family has its own MemStore and StoreFiles (HFiles). Flushing one MemStore flushes all column families in that region, creating small HFiles if families are sparse. Keeping 2 compact families (`m` and `meta`) follows HBase best practices.

---

## 4. Table Properties & Justification

| Property | Value | Justification |
| :--- | :--- | :--- |
| **`TTL`** | `FOREVER` (`2147483647`, configurable via `HBASE_TTL`) | Default for replay/demo tables so historical CSV data (`2026-01-01..2026-06-23`) is never expired. In production real-time deployments, set `HBASE_TTL=2592000` (30 days) so raw telemetry ages out automatically during major compactions. |
| **`VERSIONS`** | `1` | Each `(rowKey, column)` is an immutable point-in-time reading; 1 version avoids cell bloat. |
| **`COMPRESSION`** | `'GZ'` *(or `'SNAPPY'`)* | Numeric IoT payloads compress 3–5×. `GZ` works out-of-the-box on every JVM/Hadoop build; `SNAPPY` is recommended with native `libsnappy`. |
| **`DATA_BLOCK_ENCODING`** | `'FAST_DIFF'` | Compresses repeated row-key prefixes inside HFile data blocks. |
| **`BLOOMFILTER`** | `'ROW'` | Speeds up point lookups by skipping HFiles that cannot contain the target row key. |
| **`SPLITS`** | `01_` through `15_` (16 regions) | Pre-splits `sensor_readings` for 16-bucket salted scale benchmarks. |

---

## 5. Event-Time vs. HBase Cell-Timestamp Decision
- **Event Time** (when the sensor took the reading) is encoded into the **Row Key** (`reversedTimestamp = Long.MAX_VALUE - epochMs`).
- **HBase Cell Timestamp** (`Put.addColumn` without an explicit timestamp) uses **ingestion wall-clock time**.
- **Why?** HBase's `TTL` compares RegionServer wall-clock time against the cell timestamp. If historical event timestamps (e.g., `2026-01-01`) were written as HBase cell timestamps, any 30-day TTL would immediately expire those cells on write/scan. Keeping ingestion time as the cell timestamp preserves TTL for *storage retention* while row-key `reversedTimestamp` drives all time-series ordering and event-window queries.

---

## 6. Verification Environment Note
- **Verified locally against:** **Apache HBase `2.1.2` in Docker (`dajobe/hbase`)**, running in **single-node standalone mode on the container's local filesystem** (HDFS is **not** involved in this Docker verification environment).
- **Target Ubuntu deployment:** HBase `2.6.x` in pseudo-distributed mode backed by HDFS.
- **Single-RegionServer caveat:** Because the Docker verification instance runs 1 RegionServer, salting across 16 pre-split regions cannot demonstrate multi-RegionServer hotspot relief there.
