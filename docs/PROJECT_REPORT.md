# Project Report Material: HBase-Based Real-Time IoT Sensor Data Store for Smart Agriculture

## 1. Problem Statement
Modern precision agriculture deploys hundreds to thousands of IoT soil-moisture, temperature, and humidity sensors across large farm fields. These sensors emit continuous time-series telemetry at sub-minute intervals. Traditional relational databases struggle under sustained high-velocity append workloads, growing index sizes, and multi-terabyte retention windows. This project designs and implements a low-latency, horizontally scalable time-series data store on **Apache HBase** (backed by **HDFS**), paired with a **Spring Boot** REST API for ingestion, real-time monitoring, aggregations, and threshold alerting.

---

## 2. Why Apache HBase over an RDBMS for This Workload?

| Dimension | RDBMS (e.g., PostgreSQL / MySQL) | Apache HBase |
| :--- | :--- | :--- |
| **Write Path** | B-Tree in-place updates; random disk I/O increases as indexes grow past RAM | **LSM-Tree** append-only MemStore + WAL -> sequential HFile flushes; sustained high write throughput |
| **Horizontal Scaling** | Vertical scaling or complex manual sharding | Automatic **region splitting** and horizontal distribution across RegionServers on HDFS |
| **Schema Flexibility** | Fixed DDL `ALTER TABLE` locks for new sensor attributes | Sparse column-family model; new qualifiers can be added per-row with zero downtime |
| **Retention / Expiry** | Expensive `DELETE FROM ... WHERE ts < ...` + `VACUUM` | Native **TTL** (`2592000` s) automatically drops expired cells during major compactions |
| **Time-Series Lookups** | Requires composite B-Tree index `(sensor_id, ts DESC)` | Encoded directly into the **lexicographically sorted Row Key**, giving O(1) latest-reading scans |

---

## 3. System Architecture
1. **Sensor Simulator (`SensorSimulator`)**: Generates realistic readings for *N* sensors across *M* fields with diurnal temperature/humidity cycles, gradual soil drying, irrigation recovery, and configurable anomalies.
2. **Ingestion Layer (`SensorIngestionRepository`)**: Uses a singleton thread-safe HBase `Connection` and `BufferedMutator` (4 MB write buffer) to batch `Put` operations, reducing RPC overhead and handling retries/exceptions.
3. **Storage Layer (`sensor_readings` on HBase + HDFS)**: 16 pre-split regions backed by HDFS `NameNode`/`DataNode`.
4. **Query Layer (`SensorQueryRepository`)**: Supports O(1) latest-reading prefix scans, sequential per-sensor time-range scans, field-level scans, hourly/daily aggregations, and server-side `SingleColumnValueFilter` threshold alerts.
5. **REST API (`ReadingController`, `SimulatorController`, `BenchmarkController`)**: Spring Boot 3 with DTO validation, `@RestControllerAdvice` global exception handling, and OpenAPI/Swagger UI.

---

## 4. Schema & Row-Key Justification
- **Row Key:** `<2-digit-salt>_<sensorId>_<19-digit-reversedTimestamp>` (e.g., `07_S0001_9223370300123456789`).
  - **Why Salted?** Sequential sensor IDs (`S0001`, `S0002`, ...) would otherwise land on the same region, causing write hotspotting. Hashing `sensorId % 16` spreads writes evenly across 16 pre-split regions while remaining deterministic for single-sensor reads.
  - **Why Reversed Timestamp?** `Long.MAX_VALUE - epochMs` orders newest readings first so fetching the latest reading is an O(1) `Scan` with `limit=1`.
- **Column Families:** `m` (`soil_moisture`, `temperature`, `humidity`) and `meta` (`field_id`, `location`, `battery`). Kept to 2 families to avoid cross-family flush amplification.
- **Encoding & Compression:** Fixed-width `%06.2f` numeric strings enable accurate server-side `SingleColumnValueFilter` comparisons (`LESS` / `GREATER`); `GZ` compression + `FAST_DIFF` block encoding reduce HDFS footprint.

---

## 5. Implementation Summary
- **Language & Build:** Java 17, Spring Boot 3.4.3, Apache Maven, `hbase-client` 2.6.0.
- **API Documentation:** OpenAPI 3 / Swagger UI at `/swagger-ui.html`.
- **Verification:** Unit tests (`RowKeyUtilTest`, `SensorSimulatorTest`) verify deterministic row-key ordering and realistic sensor bounds.

---

## 6. Results & Analysis (Fill After Running Phase 7 on Ubuntu)
Run `java -jar target/hbase-smart-agri-1.0.0.jar --benchmark` and `python3 scripts/plot_benchmarks.py` on Ubuntu, then insert your observed numbers from `benchmark-results/benchmark_results.csv`:

| Variant | Rows | Write Throughput (rows/s) | Point Read p50 / p95 / p99 (ms) | Range Scan p50 / p95 / p99 (ms) |
| :--- | :---: | :---: | :---: | :---: |
| Salted (16 regions) | 10,000 | *TBD* | *TBD* | *TBD* |
| Salted (16 regions) | 100,000 | *TBD* | *TBD* | *TBD* |
| Salted (16 regions) | 1,000,000 | *TBD* | *TBD* | *TBD* |
| Unsalted (1 region) | 100,000 | *TBD* | *TBD* | *TBD* |

*(Embed `benchmark-results/write_throughput.png` and `benchmark-results/read_latency_percentiles.png` in your final submission.)*

---

## 7. Limitations
1. **Field-wide & Global Alert Queries:** Because `field_id` and metric values are not in the primary row key, field-wide and threshold-alert queries scan across all 16 regions (mitigated by `SingleColumnValueFilter` on RegionServers, but still O(N) at multi-million-row scale).
2. **Pseudo-Distributed Single Node:** Benchmarking on a single Ubuntu node shares disk/CPU between `HMaster`, `HRegionServer`, `DataNode`, and the Spring Boot client.
3. **Client-Side Aggregations:** Hourly/daily `avg/min/max` is computed in Java after scanning raw rows rather than via HBase Coprocessors.

---

## 8. Future Work
- **Apache Kafka:** Decouple IoT MQTT/HTTP edge gateways from HBase ingestion for burst buffering and replayability.
- **Apache Spark Structured Streaming:** Compute rolling window aggregations and anomaly detection in real time, writing pre-aggregated rollups back to HBase.
- **Secondary Index Table:** Maintain an inverted `field_readings` table (`<fieldId>_<revTs>_<sensorId>`) for O(1) field-level queries.
- **Grafana Dashboard:** Visualize live soil moisture, temperature trends, and irrigation alerts via a Grafana JSON/Infinity data source connected to the Spring Boot API.
