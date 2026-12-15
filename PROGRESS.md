# Project Progress: HBase Real-Time IoT Sensor Data Store for Smart Agriculture

## Environment & Key Decisions
- **Target OS:** Ubuntu (with existing Apache Hadoop / HDFS installation)
- **JDK:** System has Java 21; **OpenJDK 17** recommended for HBase (`JAVA_HOME` in `hbase-env.sh`) and Maven (`<maven.compiler.release>17</maven.compiler.release>`).
- **HBase Version:** Apache HBase **2.6.x** (`-hadoop3-bin.tar.gz`) — supports Hadoop 3.3.5+ / 3.4.x and JDK 17.
- **Deployment Mode:** **Pseudo-distributed mode on top of existing HDFS** (`hbase.cluster.distributed = true`, `hbase.rootdir` pointing to HDFS `fs.defaultFS`).
- **Row Key:** `<2-digit-salt>_<sensorId>_<19-digit-reversedTimestamp>` (`salt = hash(sensorId) % 16`). Prevents write hotspotting across 16 pre-split regions while keeping O(1) latest-reading and sequential per-sensor range scans.
- **Column Families:** `m` (`soil_moisture`, `temperature`, `humidity`) and `meta` (`field_id`, `location`, `battery`). Numeric metrics stored as fixed-width `%06.2f` strings for accurate server-side `SingleColumnValueFilter` comparisons and human readability.

---

## Phases
- [x] **Phase 1: HBase Setup** — Compatibility matrix, JDK 17 guidance, pseudo-distributed HDFS config, HBase Shell verification commands.
- [x] **Phase 2: Schema Design** — `hbase/schema.hbase` (16 pre-split regions, `TTL=2592000`, `VERSIONS=1`, `GZ` compression, `FAST_DIFF`, `ROW` bloom filter) and `docs/SCHEMA_DESIGN.md`.
- [x] **Phase 3: Sensor Simulator** — `SensorSimulator.java` with N sensors across M fields, diurnal temperature/humidity cycles, drying soil moisture, irrigation recovery, and anomalies.
- [x] **Phase 4: Ingestion** — `HBaseConfig.java` pooled `Connection` + `SensorIngestionRepository.java` using `BufferedMutator`, retry/exception handling, and throughput logging.
- [x] **Phase 5: Query Layer** — `SensorQueryRepository.java` supporting latest reading, time-range scan, field scan, hourly/daily aggregations, and server-side threshold alert filters.
- [x] **Phase 6: Spring Boot REST API** — `ReadingController`, `SimulatorController`, `BenchmarkController`, DTO validation, `GlobalExceptionHandler`, `application.yaml`, and Swagger/OpenAPI.
- [x] **Phase 7: Benchmarking** — `BenchmarkService.java` (10k/100k/1M rows, salted vs. unsalted, write throughput + p50/p95/p99 read/scan latency, CSV export) + `scripts/plot_benchmarks.py`.
- [x] **Phase 8: Documentation & Report** — `README.md` (with Mermaid architecture diagram) and `docs/PROJECT_REPORT.md`.
