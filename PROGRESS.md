# Project Progress: HBase-Based Real-Time IoT Sensor Data Store for Smart Agriculture (Pure Hadoop Ecosystem)

## Environment & Versions
- **Deployment:** Docker Compose on Ubuntu 22.04 (`eclipse-temurin:17-jdk-jammy` infrastructure JDK)
- **Apache Hadoop:** `3.3.6` (HDFS, YARN, MapReduce, Hadoop Streaming)
- **Apache HBase:** `2.6.0-hadoop3` (backed by HDFS `hdfs://namenode:9000/hbase`)
- **Apache Hive:** `4.0.1`
- **Preprocessing & Streaming:** Python 3

---

## Phases
- [x] **Step 0: Clean Repository** — Removed all Java/Spring Boot/Maven files and references.
- [x] **Phase 1: HDFS Foundation** — Apache Hadoop 3.3.6 pseudo-distributed (`NameNode`, `DataNode`, `SecondaryNameNode`, `ResourceManager`, `NodeManager`, `64 MB` block size, `dfs.replication=1`, NameNode UI `http://localhost:9870`).
- [x] **Phase 2: Data Lake** — Created `/iot/{raw,staging,hfiles,analytics,archive}` in HDFS; generated 1,000,000-row synthetic CSV (`scripts/generate_synthetic_csv.py`, `60.80 MB`) and uploaded both 50k (`2.8 M`) and 1M (`60.8 M`) CSVs to `/iot/raw`; verified blocks and locations via `hdfs fsck`.
- [x] **Phase 3: Preprocessing (Python)** — Built `scripts/preprocess_iot.py` (`sensorId_reversedTimestamp` row key, `%06.2f`/`%07.2f` zero-padding, deterministic `soil_moisture`, dropout flagging). Validated 50k (`822` dropouts, `2,500` anomalies) and 1M (`16,084` dropouts, `50,098` anomalies), and staged TSVs in `/iot/staging`.
- [x] **Phase 4: HBase on HDFS** — Started HBase `2.6.0-hadoop3` (`HMaster`, `HRegionServer`, `HQuorumPeer`) on HDFS `hdfs://namenode:9000/hbase`. Created `sensor_readings` & `sensor_readings_direct` (16 pre-split regions, `GZ`, `FAST_DIFF`, `ROW` bloom). Measured `ImportTsv` direct (`31,234 ms` @ 50k, `68,638 ms` @ 1M) vs. HFile + `completebulkload` (`79,324 ms` @ 50k, `79,430 ms` @ 1M). Verified HFiles & WALs in HDFS and HBase Shell `get`, range `scan`, and filter queries.
- [x] **Phase 5: Hive & Hadoop Streaming Analytics** — Ran Hive `4.0.1` (`hive/analytics.hql`, `213,632 ms`) over `/iot/staging/poultry_50k_hive` and Python Hadoop Streaming (`scripts/mr_daily_avg_mapper.py` + `reducer.py`) on 50k (`20,508 ms`) and 1M (`23,147 ms`), verifying identical daily averages and exact dropout/anomaly/ventilation/gas counts.
- [x] **Phase 6: Benchmarks (`hbase pe` + `ImportTsv`)** — Measured `hbase pe` (`sequentialWrite` 41,148/s, `randomWrite` 34,895/s, `randomRead` 4,821/s, `scanRange100` 987/s) + `ImportTsv` timings on Hadoop `3.3.6` / HBase `2.6.0-hadoop3` (1 node); saved to `benchmark-results/benchmarks.csv`.
- [x] **Phase 7: Documentation & 5-Minute Demo** — Updated `README.md`, `docs/PROJECT_REPORT.md` (architecture diagram, Hadoop components table, measured results, limitations), and wrote `DEMO.md`.
- [ ] **Phase 2: Data Lake**
- [ ] **Phase 3: Preprocessing (Python)**
- [ ] **Phase 4: HBase on HDFS**
- [ ] **Phase 5: Hive & Hadoop Streaming Analytics**
- [ ] **Phase 6: Benchmarks (`hbase pe` + `ImportTsv`)**
- [ ] **Phase 7: Documentation & 5-Minute Demo**
