# HBase-Based Real-Time IoT Sensor Data Store for Smart Agriculture

A B.Tech CSE Big Data (Hadoop Ecosystem) project implementing a low-latency, horizontally scalable time-series store on **Apache HBase** (backed by **HDFS**) with a **Spring Boot 3 (Java 17, Maven)** REST API, realistic IoT sensor simulator, and benchmarking suite.

---

## Architecture

```mermaid
flowchart LR
    Sim["IoT Sensor Simulator<br/>(N Sensors x M Fields)"] -->|Batch Readings| Ing["Ingestion Layer<br/>(BufferedMutator 4MB)"]
    API["Spring Boot REST API<br/>(Port 8080 + Swagger)"] -->|POST /readings| Ing
    Ing -->|Put| HBase[("Apache HBase<br/>sensor_readings<br/>16 Pre-Split Regions")]
    HBase -->|HFiles & WAL| HDFS[("Hadoop HDFS")]
    API -->|Scan / Get / Filter| Qry["Query Layer<br/>(Prefix & Range Scans)"]
    Qry --> HBase
    Bench["Benchmark Suite<br/>(10k / 100k / 1M)"] --> Ing
    Bench --> Qry
    Bench -->|CSV| Plot["scripts/plot_benchmarks.py<br/>(PNG Charts)"]
```

---

## Project Structure

- `hbase/schema.hbase` — HBase Shell script to create `sensor_readings` (16 pre-split regions, GZ compression, 30-day TTL, `VERSIONS => 1`) and `sensor_readings_unsalted`
- `docs/SCHEMA_DESIGN.md` — Row-key comparison & full justification of every schema decision
- `docs/PROJECT_REPORT.md` — Report-ready sections (Problem Statement, HBase vs. RDBMS, Architecture, Implementation, Results, Limitations, Future Work)
- `src/main/java/com/agri/iot/` — Spring Boot application:
  - `simulator/SensorSimulator.java` — Diurnal temperature/humidity cycles, drying soil moisture, irrigation & anomalies
  - `repository/SensorIngestionRepository.java` — Pooled `Connection` + `BufferedMutator` batched writes & retries
  - `repository/SensorQueryRepository.java` — Point-get latest, range scan, field scan, hourly/daily aggregations, threshold alerts
  - `service/BenchmarkService.java` — Write throughput & p50/p95/p99 read/scan latency benchmarks + CSV export
  - `controller/` — REST endpoints + Swagger UI
- `scripts/plot_benchmarks.py` — Generates PNG charts from `benchmark-results/benchmark_results.csv`

---

## Quick Start (Ubuntu)

### 1. Start Hadoop HDFS & HBase
*(See Phase 1 setup in `PROGRESS.md` if HBase is not yet installed.)*
```bash
start-dfs.sh
start-hbase.sh
jps   # Verify NameNode, DataNode, HMaster, HRegionServer, HQuorumPeer
```

### 2. Create the HBase Schema
```bash
hbase shell hbase/schema.hbase
```

### 3. Build & Run the Spring Boot Application
```bash
mvn clean package -DskipTests
java -jar target/hbase-smart-agri-1.0.0.jar
```
Open **Swagger UI**: `http://localhost:8080/swagger-ui.html`

---

## Key REST Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/readings` | Ingest a single sensor reading |
| `POST` | `/api/v1/readings/batch` | Ingest a batch of readings via `BufferedMutator` |
| `GET` | `/api/v1/readings/{sensorId}/latest` | Latest reading for a sensor (O(1) prefix scan) |
| `GET` | `/api/v1/readings/{sensorId}?startMs=...&endMs=...` | Time-range scan for a sensor |
| `GET` | `/api/v1/readings/field/{fieldId}?startMs=...&endMs=...` | All sensors in a field over a time window |
| `GET` | `/api/v1/readings/{sensorId}/stats?startMs=...&endMs=...&granularity=HOUR` | Hourly/daily `avg`, `min`, `max` aggregations |
| `GET` | `/api/v1/readings/alerts?moistureBelow=20&tempAbove=38&startMs=...&endMs=...` | Threshold alerts via server-side HBase filters |
| `POST` | `/api/v1/simulator/run?count=5000&sensors=50&fields=5` | Generate & ingest simulated readings |
| `POST` | `/api/v1/benchmark/run?rowCounts=10000,100000` | Run benchmark suite & export CSV |

---

## Running Benchmarks & Generating Charts

Via CLI (runs 10k, 100k, 1M salted vs. unsalted):
```bash
java -jar target/hbase-smart-agri-1.0.0.jar --benchmark
python3 scripts/plot_benchmarks.py
```
Outputs:
- `benchmark-results/benchmark_results.csv`
- `benchmark-results/write_throughput.png`
- `benchmark-results/read_latency_percentiles.png`
