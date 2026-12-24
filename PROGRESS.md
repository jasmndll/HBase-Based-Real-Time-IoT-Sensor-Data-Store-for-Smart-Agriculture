# Project Progress: HBase Real-Time IoT Sensor Data Store for Smart Agriculture

## Environment & Key Decisions
- **Target OS:** Ubuntu (with existing Apache Hadoop / HDFS installation) — HBase `2.6.x` pseudo-distributed on HDFS with OpenJDK 17.
- **Local Verification Environment:** **Apache HBase `2.1.2` in Docker (`dajobe/hbase`)**, running in **single-node standalone mode on the container's local filesystem (HDFS is NOT involved in this Docker setup)**. Application & tests run on **JDK 17** (`maven:3.9-eclipse-temurin-17`).
- **TTL & Timestamps:** `hbase/schema.hbase` defaults to `TTL => FOREVER` (`HBASE_TTL` configurable; 30 days `2592000` documented for production). Event time is stored in the row key; HBase cell timestamps use ingestion wall-clock time.
- **Row Key (`rowkey.mode=salted|unsalted`):**
  - Default `unsalted` (`<sensorId>_<reversedTimestamp>`) for 3-sensor real replay (`hash(sensorId)%16` can collide for 3 sensors and doesn't spread a single sensor's writes).
  - `salted` (`<salt>_<sensorId>_<reversedTimestamp>`) for 500–1,000 sensor synthetic scale benchmarks across 16 pre-split regions.
- **Column Families:** `m` (`temperature`, `humidity`, `soil_moisture` as `%06.2f`; `gas_ppm` as `%07.2f`) and `meta` (`ventilation_status`, `anomaly_flag`, `zone`, `sensor_dropout`, `source`).
- **Dataset:** `data/smart_poultry_iot_sensor_data.csv` (50,000 rows, 822 dropouts, 2,500 anomalies, 3 sensors). Dropouts excluded from aggregates only; alerts return both anomalies and dropouts.

---

## Phases
- [x] **Phase 1: HBase Setup** — Compatibility matrix, JDK 17 guidance, pseudo-distributed HDFS config.
- [x] **Phase 2: Schema Design** — `hbase/schema.hbase` & `docs/SCHEMA_DESIGN.md`.
- [x] **Phase 3: Sensor Simulator & CSV Replay** — `PoultryCsvLoader` + `SensorSimulator` (`replay` at `1x/10x/100x/max` + `synthetic` for 500–1,000 sensors).
- [x] **Phase 4: Ingestion** — Pooled `Connection` + `BufferedMutator` with `source=replay|synthetic` & `rowkey.mode`.
- [x] **Phase 5: Query Layer** — Latest, range, zone, dropout-excluding stats, anomalies, ventilation-off, gas-alerts.
- [x] **Phase 6: Spring Boot REST API** — Controllers, DTO validation, global exception handling, Swagger UI.
- [x] **Phase 7: Benchmarking** — `BenchmarkService` (separating `source=replay` vs `source=synthetic`) & `plot_benchmarks.py`.
- [x] **Phase 8: Documentation & Report** — `README.md` & `docs/PROJECT_REPORT.md` (with Dataset section).
