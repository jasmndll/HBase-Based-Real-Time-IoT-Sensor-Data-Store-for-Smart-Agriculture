# HBase-Based Real-Time IoT Sensor Data Store for Smart Agriculture

A pure **Apache Hadoop ecosystem** project (**HDFS**, **HBase**, **ZooKeeper**, **Hive**, **YARN / MapReduce / Hadoop Streaming**, and **Python 3**) implementing an HDFS data lake, low-latency HBase serving store, and batch analytics pipeline for smart-agriculture IoT sensor telemetry.

---

## Architecture

```mermaid
flowchart LR
    Raw["Raw CSVs<br/>50k Poultry + 1M Synthetic"] -->|"hdfs dfs -put"| Lake[("HDFS Data Lake<br/>/iot/raw (64 MB blocks)")]
    Lake -->|"scripts/preprocess_iot.py<br/>(Row keys, dropouts, TSV)"| Stage[("/iot/staging<br/>HBase & Hive TSVs")]
    Stage -->|"ImportTsv + completebulkload"| HBase[("Apache HBase 2.6.0<br/>sensor_readings (16 regions)<br/>Managed by ZooKeeper")]
    HBase -->|"HFiles & WALs"| HDFSStore[("HDFS Storage<br/>/hbase/data & /hbase/WALs")]
    Stage -->|"Hive 4.0.1 External Tables<br/>hive/analytics.hql"| Analytics[("/iot/analytics<br/>Daily Avg, Anomalies, Vent-OFF, Gas")]
    Stage -->|"Hadoop Streaming (Python)<br/>mr_daily_avg_*.py"| Analytics
```

---

## Verified Stack Versions
- **Infrastructure JDK:** OpenJDK 17 (`eclipse-temurin:17-jdk-jammy`)
- **Apache Hadoop:** `3.3.6` (HDFS, YARN, MapReduce, Hadoop Streaming)
- **Apache HBase:** `2.6.0-hadoop3` (`hbase.rootdir = hdfs://namenode:9000/hbase`, managed ZooKeeper `3.8.4`)
- **Apache Hive:** `4.0.1` (Derby metastore, MapReduce engine)
- **Preprocessing & Streaming:** Python 3

---

## Step-by-Step Setup & Execution

### 1. Start Pseudo-Distributed HDFS & YARN (Docker Compose)
```bash
docker compose up -d --build
docker exec agri-hadoop jps
docker exec agri-hadoop hdfs dfsadmin -report
```
- **NameNode Web UI:** `http://localhost:9870`
- **YARN ResourceManager UI:** `http://localhost:8088`

### 2. Create HDFS Data Lake & Upload Datasets
```bash
docker exec agri-hadoop bash -c "
  python3 scripts/generate_synthetic_csv.py --rows 1000000 --out data/synthetic_1m_iot_sensor_data.csv
  hdfs dfs -mkdir -p /iot/raw /iot/staging /iot/hfiles /iot/analytics /iot/archive /tmp/hive /user/hive/warehouse
  hdfs dfs -chmod 777 /tmp/hive /user/hive/warehouse
  hdfs dfs -put -f data/smart_poultry_iot_sensor_data.csv /iot/raw/
  hdfs dfs -put -f data/synthetic_1m_iot_sensor_data.csv /iot/raw/
  hdfs dfs -ls -h /iot/raw
  hdfs fsck /iot/raw -files -blocks -locations
"
```

### 3. Preprocess CSVs to HBase & Hive TSVs (Python)
```bash
docker exec agri-hadoop bash -c "
  python3 scripts/preprocess_iot.py --input data/smart_poultry_iot_sensor_data.csv --hbase-tsv data/poultry_50k_hbase.tsv --hive-tsv data/poultry_50k_hive.tsv --source replay
  python3 scripts/preprocess_iot.py --input data/synthetic_1m_iot_sensor_data.csv --hbase-tsv data/synthetic_1m_hbase.tsv --hive-tsv data/synthetic_1m_hive.tsv --source synthetic
  hdfs dfs -mkdir -p /iot/staging/poultry_50k_hive /iot/staging/synthetic_1m_hive
  hdfs dfs -put -f data/poultry_50k_hbase.tsv data/synthetic_1m_hbase.tsv /iot/staging/
  hdfs dfs -put -f data/poultry_50k_hive.tsv /iot/staging/poultry_50k_hive/
  hdfs dfs -put -f data/synthetic_1m_hive.tsv /iot/staging/synthetic_1m_hive/
"
```

### 4. Start HBase on HDFS, Create Tables & Load Data
```bash
docker exec agri-hadoop bash -c "
  cp /workspace/docker/hbase/hbase-site.xml /opt/hbase/conf/hbase-site.xml
  cp /opt/hadoop/etc/hadoop/core-site.xml /opt/hbase/conf/core-site.xml
  cp /opt/hadoop/etc/hadoop/hdfs-site.xml /opt/hbase/conf/hdfs-site.xml
  hbase-daemon.sh start zookeeper && hbase-daemon.sh start master && hbase-daemon.sh start regionserver
  sleep 5
  hbase shell /workspace/hbase/schema.hbase
"
docker exec agri-hadoop bash -c "tr -d '\r' < /workspace/scripts/phase4_hbase_load.sh | bash"
```
- **HBase Master Web UI:** `http://localhost:16010`

### 5. Real-Time Path (HBase Thrift + Python `happybase`)
```bash
docker exec agri-hadoop bash -c "
  pip3 install -q happybase
  hbase-daemon.sh start thrift
  sleep 15
  python3 /workspace/scripts/thrift_benchmark.py --ops 1000
"
```

### 6. Run Hive & Hadoop Streaming Batch Analytics
```bash
docker exec agri-hadoop bash -c "tr -d '\r' < /workspace/scripts/phase5_analytics.sh | bash"
```

### 7. Additional Experiments (Multi-Block 5M, Small Files, Hive Parquet, 3-DataNode Replication)
- **5M Multi-Block Streaming & 5M Bulk Load:**
  ```bash
  docker exec agri-hadoop bash -c "tr -d '\r' < /workspace/scripts/exp1_6_parallel_and_bulk5m.sh | bash"
  ```
- **Small Files (4,999 files vs. 1 file):**
  ```bash
  docker exec agri-hadoop bash -c "tr -d '\r' < /workspace/scripts/exp3_small_files.sh | bash"
  ```
- **Hive Format Comparison (`TEXTFILE` vs. `PARQUET`):**
  ```bash
  docker exec agri-hadoop bash -c "tr -d '\r' < /workspace/scripts/exp4_hive_formats.sh | bash"
  ```
- **Simulated 3-DataNode Replication (`dfs.replication=3`):**
  ```bash
  docker compose -p sim3dn -f docker-compose.3dn.yml up -d
  ```

### 8. Run `hbase pe` Benchmarks
```bash
docker exec agri-hadoop bash -c "tr -d '\r' < /workspace/scripts/phase6_benchmarks.sh | bash"
```
Measured results are saved in [benchmark-results/benchmarks.csv](file:///c:/Users/avika/OneDrive/Desktop/Hadoop%20project%20End%20term/benchmark-results/benchmarks.csv).

See [DEMO.md](file:///c:/Users/avika/OneDrive/Desktop/Hadoop%20project%20End%20term/DEMO.md) for a 5-minute presentation walkthrough.

### 9. Run the Streamlit Dashboard
1. Install dashboard dependencies on your host:
   ```bash
   pip install -r dashboard/requirements.txt
   ```
2. Ensure the Hadoop/HBase container is running with Thrift port `9090` exposed:
   ```bash
   docker compose up -d
   ```
3. Launch the dashboard:
   ```bash
   streamlit run dashboard/app.py
   ```
4. **Required Ports:**
   - `9870`: HDFS NameNode Web UI & WebHDFS REST (`/webhdfs/v1`, `/jmx`)
   - `16010`: HBase Master Web UI
   - `9090`: HBase Thrift Server (used by `happybase`)
   - `8501`: Streamlit Dashboard
5. **Snapshot Mode (Demo-Day Safety):**
   - Run `python scripts/save_dashboard_snapshots.py` while the cluster is live to save JSON snapshots into `dashboard/snapshots/`.
   - Toggle **Saved snapshot** in the dashboard sidebar to present without a live cluster.
6. **Troubleshooting:**
   - *Connection refused on `9090`:* confirm `hbase-daemon.sh start thrift -p 9090` is running inside `agri-hadoop` (`docker exec agri-hadoop jps` should list `ThriftServer`).
   - *WebHDFS unreachable on `9870`:* confirm Docker Desktop and `docker compose up -d` are active, or switch to **Saved snapshot**.
