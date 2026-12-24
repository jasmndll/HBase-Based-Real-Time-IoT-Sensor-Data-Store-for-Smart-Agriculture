# Project Report Material: HBase-Based Real-Time IoT Sensor Data Store for Smart Agriculture

## 1. Problem Statement
Precision agriculture and smart livestock/greenhouse facilities deploy IoT sensor nodes emitting continuous time-series telemetry (temperature, humidity, gas concentration, soil moisture, and actuator status). Traditional relational databases struggle under sustained high-velocity append workloads, growing B-tree indexes, and multi-month retention windows. This project implements a low-latency, horizontally scalable time-series store on **Apache HBase** (backed by **HDFS**) with a **Spring Boot** REST API for real-dataset replay, synthetic scale testing, aggregations, and threshold alerting.

---

## 2. Dataset
- **Source & File:** `data/smart_poultry_iot_sensor_data.csv` (real ESP32-S3 smart poultry environmental IoT telemetry).
- **Size & Cadence:** `50,000` data rows at 5-minute intervals spanning `2026-01-01 00:00:00` to `2026-06-23 14:35:00` UTC across 3 sensors:
  - `ESP32-S3-ZoneA`: `16,753` rows
  - `ESP32-S3-ZoneB`: `16,636` rows
  - `ESP32-S3-ZoneC`: `16,611` rows
- **Real Fields:** `Timestamp`, `Sensor_ID`, `Temperature_C` (`15.93–43.42 °C` excl. dropouts), `Humidity_Percent` (`25.84–83.17 %` excl. dropouts), `MQ2_Gas_ppm` (`63.81–792.54 ppm`), `Ventilation_Status` (`ON`/`OFF`; `10,611` `OFF` rows), `Anomaly_Flag` (`0`/`1`; `2,500` anomaly rows).
- **Cleaning & Validation Steps:**
  - `PoultryCsvLoader` validates all 7 columns, timestamp format (`yyyy-MM-dd HH:mm:ss`), and enum values (`0` malformed rows).
  - **Sensor dropouts (`822` rows):** Rows where `Temperature_C == 0.0 && Humidity_Percent == 0.0` are **retained** and flagged with `meta:sensor_dropout=true` (kept separate from `meta:anomaly_flag`). Hourly/daily aggregates exclude **dropouts only** (non-dropout gas-spike anomalies remain included), while alert queries return both.
- **Simulated Column (`soil_moisture`):** The real poultry dataset has no soil moisture sensor. During CSV replay (`meta:source=replay`), `m:soil_moisture` is generated as a clearly flagged simulated column (slow drying trend + loose humidity correlation + periodic irrigation) and is never presented as real measured data.
- **Limitations:** Only 3 distinct physical sensors exist in the real dataset, which is too few to demonstrate multi-region write hotspotting; therefore, high-cardinality scaling (500–1,000 sensors) is evaluated separately using `meta:source=synthetic`.

---

## 3. Why Apache HBase over an RDBMS?

| Dimension | RDBMS (PostgreSQL / MySQL) | Apache HBase |
| :--- | :--- | :--- |
| **Write Path** | B-Tree random I/O as indexes exceed RAM | **LSM-Tree** MemStore + WAL -> sequential HFile flushes |
| **Scaling** | Vertical or manual sharding | Automatic **region splitting** across RegionServers on HDFS |
| **Retention** | Expensive `DELETE` + `VACUUM` | Native **TTL** (`2592000` s) expires cells during major compaction |
| **Time-Series Lookups** | Composite B-Tree `(sensor_id, ts DESC)` | Encoded in sorted Row Key for O(1) latest-reading scans |

---

## 4. Schema & Row-Key Justification
- **Configurable `rowkey.mode=salted|unsalted`:**
  - **`unsalted` (`<sensorId>_<reversedTimestamp>`):** Default for the 3-sensor real replay. With only 3 sensors, `hash(sensorId) % 16` can collide across buckets and does **not** spread a single sensor's writes across regions, so salting adds prefix complexity without benefit.
  - **`salted` (`<2-digit-salt>_<sensorId>_<reversedTimestamp>`):** Used for 500–1,000 sensor synthetic scale benchmarks, where hashing `sensorId % 16` prevents sequential sensor IDs from hotspotting a single region across 16 pre-split regions.
- **Column Families:** `m` (`temperature`, `humidity`, `gas_ppm`, `soil_moisture`) and `meta` (`ventilation_status`, `anomaly_flag`, `zone`, `sensor_dropout`, `source`).
- **Numeric Formatting:** `%07.2f` for `m:gas_ppm` (supports synthetic values ≥ `1000.00`) and `%06.2f` for `temperature`, `humidity`, `soil_moisture` so lexicographical `SingleColumnValueFilter` comparisons match numerical order.

---

## 5. Results & Analysis (Run Phase 7 on Ubuntu)
Run `java -jar target/hbase-smart-agri-1.0.0.jar --benchmark` and `python3 scripts/plot_benchmarks.py`, then fill in `benchmark-results/benchmark_results.csv`:

| Source | Variant | Sensors | Rows | Write Throughput (rows/s) | Point Read p50 / p95 / p99 (ms) | Range Scan p50 / p95 / p99 (ms) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `replay` (real CSV) | `unsalted_real_3_sensors` | 3 | 50,000 | *TBD* | *TBD* | *TBD* |
| `synthetic` | `salted_16_regions` | 500 | 10,000 | *TBD* | *TBD* | *TBD* |
| `synthetic` | `salted_16_regions` | 500 | 100,000 | *TBD* | *TBD* | *TBD* |
| `synthetic` | `salted_16_regions` | 500 | 1,000,000 | *TBD* | *TBD* | *TBD* |
| `synthetic` | `unsalted_single_region` | 500 | 100,000 | *TBD* | *TBD* | *TBD* |

---

## 6. Limitations
1. **Single-Node Standalone HBase (No HDFS, No Multi-Server):** Local verification and benchmarks ran on Apache HBase `2.1.2` in Docker (`dajobe/hbase`), operating in single-node standalone mode on the container's local filesystem without HDFS or multiple RegionServers.
2. **No Hotspot Relief on One RegionServer:** Because all 16 pre-split regions in the verification environment live on a single RegionServer JVM and disk, salting cannot demonstrate multi-server write hotspot relief.
3. **Simulated `soil_moisture` Column:** The poultry CSV contains no soil moisture measurements; `m:soil_moisture` during `source=replay` is generated deterministically as a simulated column and does not represent physical sensor readings.
4. **Synthetic Origin of the Poultry Dataset:** Although `smart_poultry_iot_sensor_data.csv` provides realistic 5-minute intervals, dropouts, and gas spikes, its uniform statistical structure indicates it is a synthetic/generated dataset rather than raw field hardware telemetry, and it contains only 3 distinct sensor IDs.
5. **Cross-Region Scan Cost & Client-Side Aggregations:** Queries without `sensorId` in the row key (`/ventilation-off`, `/zone/{zone}`, `/gas-alerts`, `/alerts`) scan across all regions using server-side `SingleColumnValueFilter`s, and hourly/daily aggregations are computed in Java rather than HBase Coprocessors.

## 7. Future Work
- **Apache Kafka:** Decouple IoT MQTT/HTTP edge gateways from HBase ingestion for burst buffering and replayability.
- **Apache Spark Structured Streaming:** Compute rolling window aggregations and anomaly detection in real time, writing pre-aggregated rollups back to HBase.
- **Secondary Index Table:** Maintain an inverted `field_readings` table (`<zone>_<revTs>_<sensorId>`) for O(1) zone/ventilation queries.
- **Grafana Dashboard:** Visualize live soil moisture, temperature trends, and irrigation alerts via a Grafana JSON/Infinity data source connected to the Spring Boot API.
