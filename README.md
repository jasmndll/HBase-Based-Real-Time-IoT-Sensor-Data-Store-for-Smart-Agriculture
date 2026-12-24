# HBase-Based Real-Time IoT Sensor Data Store for Smart Agriculture

A B.Tech CSE Big Data (Hadoop Ecosystem) project implementing a low-latency, horizontally scalable time-series store on **Apache HBase** (backed by **HDFS**) with a **Spring Boot 3 (Java 17, Maven)** REST API, real-world IoT CSV replay (`smart_poultry_iot_sensor_data.csv`), synthetic scale generator, and benchmarking suite.

---

## Architecture

```mermaid
flowchart LR
    CSV["Real Dataset<br/>smart_poultry_iot_sensor_data.csv<br/>(50,000 rows, 3 sensors)"] -->|CSV Replay 1x/10x/100x/max<br/>source=replay| Ing["Ingestion Layer<br/>(BufferedMutator 4MB)"]
    Sim["Synthetic Generator<br/>(500-1000 sensors)<br/>source=synthetic"] -->|Scale Benchmarks| Ing
    API["Spring Boot REST API<br/>(Port 8080 + Swagger)"] -->|POST /readings| Ing
    Ing -->|Put| HBase[("Apache HBase<br/>sensor_readings<br/>unsalted / salted")]
    HBase -->|HFiles & WAL| HDFS[("Hadoop HDFS")]
    API -->|Scan / Get / Filter| Qry["Query Layer<br/>(Dropouts excluded in stats)"]
    Qry --> HBase
    Bench["Benchmark Suite<br/>(Replay + 10k/100k/1M)"] --> Ing
    Bench --> Qry
    Bench -->|CSV| Plot["scripts/plot_benchmarks.py<br/>(PNG Charts)"]
```

---

## Dataset & Provenance

- **Real Replay Dataset (`data/smart_poultry_iot_sensor_data.csv`):** `50,000` rows at 5-minute intervals (`2026-01-01 00:00:00` → `2026-06-23 14:35:00`) across 3 ESP32-S3 sensors (`ESP32-S3-ZoneA`: 16,753; `ESP32-S3-ZoneB`: 16,636; `ESP32-S3-ZoneC`: 16,611).
  - Contains `2,500` flagged anomalies (`Anomaly_Flag=1`) and `822` sensor dropouts (`Temperature_C=0.0, Humidity_Percent=0.0`).
  - Dropouts are kept in HBase with `meta:sensor_dropout=true` (separate from `meta:anomaly_flag`), **excluded from averages/aggregates**, and **included in alert queries**.
  - `m:soil_moisture` is not present in the poultry CSV; during `source=replay`, it is generated as a clearly flagged simulated column (slow drying trend + loose humidity correlation; implied by `meta:source=replay`).
- **Synthetic Scale Data (`source=synthetic`):** Used for `10k / 100k / 1M` row benchmarks across `500–1,000` sensors to evaluate `rowkey.mode=salted` vs. `unsalted`.

---

## Quick Start (Ubuntu)

### 1. Start Hadoop HDFS & HBase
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
| `POST` | `/api/v1/simulator/replay?speed=max` | Replay `smart_poultry_iot_sensor_data.csv` (`1x`, `10x`, `100x`, `max`) with pre-ingestion validation report |
| `POST` | `/api/v1/simulator/run?count=5000&sensors=500` | Generate & ingest synthetic readings (`source=synthetic`) |
| `POST` | `/api/v1/readings` / `/batch` | Ingest single or batched readings via `BufferedMutator` |
| `GET` | `/api/v1/readings/{sensorId}/latest` | Latest reading for a sensor |
| `GET` | `/api/v1/readings/{sensorId}?startMs=...&endMs=...` | Time-range scan for a sensor |
| `GET` | `/api/v1/readings/zone/{zone}?startMs=...&endMs=...` | All sensors in a zone over a time window |
| `GET` | `/api/v1/readings/{sensorId}/stats?startMs=...&endMs=...&granularity=HOUR` | Hourly/daily `avg/min/max` (excludes `sensor_dropout=true` only) |
| `GET` | `/api/v1/readings/{sensorId}/anomalies?startMs=...&endMs=...` | All `Anomaly_Flag=1` and `sensor_dropout=true` rows for a sensor |
| `GET` | `/api/v1/readings/ventilation-off?startMs=...&endMs=...` | Readings recorded while `Ventilation_Status=OFF` |
| `GET` | `/api/v1/readings/gas-alerts?gasAbovePpm=300&startMs=...&endMs=...` | Readings where `MQ2_Gas_ppm > threshold` |
| `GET` | `/api/v1/readings/alerts?moistureBelow=20&tempAbove=38&gasAbove=400&startMs=...&endMs=...` | Combined threshold breaches + anomalies + dropouts |
| `POST` | `/api/v1/benchmark/run?rowCounts=10000,100000` | Run real replay + synthetic scale benchmarks & export CSV |

---

## Running Benchmarks & Generating Charts

```bash
java -jar target/hbase-smart-agri-1.0.0.jar --benchmark
python3 scripts/plot_benchmarks.py
```
Outputs in `benchmark-results/benchmark_results.csv` clearly tag each row with `source=replay` (real 50k CSV, 3 sensors, `unsalted`) vs. `source=synthetic` (10k/100k/1M rows, 500 sensors, `salted` vs. `unsalted`).
