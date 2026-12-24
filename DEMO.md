# 5-Minute Terminal & Web UI Demo Script

## Minute 0:00 – 1:30 | HDFS Data Lake & Web UI (9870)
1. **Open NameNode Web UI:** `http://localhost:9870` (Overview -> Datanodes -> Utilities -> Browse `/iot`).
2. **Verify running Hadoop & HBase daemons + HDFS health:**
   ```bash
   docker exec agri-hadoop jps
   docker exec agri-hadoop hdfs dfsadmin -report
   docker exec agri-hadoop hdfs dfs -ls -h /iot /iot/raw /iot/staging
   docker exec agri-hadoop hdfs fsck /iot/raw -files -blocks -locations
   ```
   *Talking point:* Point out the 64 MB block size, block IDs (`blk_...`), and how `/iot/raw` separates immutable raw ingestion from `/iot/staging` TSVs.

---

## Minute 1:30 – 3:30 | HBase on HDFS & Web UI (16010)
1. **Open HBase Master Web UI:** `http://localhost:16010` (show `sensor_readings` with 16 pre-split regions and `HRegionServer` metrics).
2. **Show HBase HFiles & WALs stored inside HDFS:**
   ```bash
   docker exec agri-hadoop hdfs dfs -ls -R /hbase/data/default/sensor_readings | head -n 20
   docker exec agri-hadoop hdfs dfs -ls -h /hbase/WALs/namenode*
   ```
3. **Run live HBase Shell queries (point get, time-range scan, anomaly & gas filters):**
   ```bash
   docker exec -it agri-hadoop hbase shell
   ```
   ```ruby
   describe 'sensor_readings'
   get 'sensor_readings', 'ESP32-S3-ZoneA-0001_9223370269629175807'
   scan 'sensor_readings', {STARTROW => 'ESP32-S3-ZoneA-0001_', STOPROW => 'ESP32-S3-ZoneA-0001_~', LIMIT => 3}
   scan 'sensor_readings', {FILTER => "SingleColumnValueFilter('m', 'gas_ppm', >, 'binary:0250.00')", LIMIT => 3}
   exit
   ```

---

## Minute 3:30 – 5:00 | Batch Analytics (Hive + Hadoop Streaming) & Benchmarks
1. **Show Hive SQL batch analytics results written to HDFS (`/iot/analytics`):**
   ```bash
   docker exec agri-hadoop hdfs dfs -cat /iot/analytics/hive_anomalies_50k/*
   docker exec agri-hadoop hdfs dfs -cat /iot/analytics/hive_vent_off_50k/*
   docker exec agri-hadoop hdfs dfs -cat /iot/analytics/hive_gas_events_50k/*
   ```
2. **Show Python Hadoop Streaming MapReduce output (1M rows -> 87,000 daily sensor-day groups):**
   ```bash
   docker exec agri-hadoop hdfs dfs -cat /iot/analytics/mr_daily_avg_1m/part-* | head -n 5
   ```
3. **Show real-time Python (`happybase` -> Thrift) latency & measured `hbase pe` benchmarks:**
   ```bash
   docker exec agri-hadoop python3 /workspace/scripts/thrift_benchmark.py --ops 1000
   cat benchmark-results/benchmarks.csv
   ```

---

## Streamlit Dashboard 5-Minute Walkthrough (`streamlit run dashboard/app.py`)
1. **Cluster Overview (`0:00 – 0:45`):** Show NameNode/DataNode/HBase/Thrift status cards, HDFS capacity, block count, links to `9870`/`16010`, and the Hadoop architecture diagram.
2. **HDFS Explorer (`0:45 – 1:30`):** Browse `/iot/raw`, `/iot/staging`, `/iot/analytics` to show file sizes, 64 MB block sizes, replication, and block counts.
3. **HBase Explorer (`1:30 – 2:30`):** Show `sensor_readings` column families/regions, latest reading per sensor, time-range scan chart (dropouts excluded from lines and marked grey; anomalies marked red), and `anomaly_flag=1` / `gas_ppm > threshold` filters.
4. **Batch Analytics (`2:30 – 3:15`):** Show `/iot/analytics` Hive daily averages, anomaly vs dropout counts, ventilation-OFF duration, and gas events with the sensor selector.
5. **Benchmarks (`3:15 – 4:00`):** Show `hbase pe` throughput/latency and `ImportTsv` direct vs HFile bulk load charts, pointing out the single-node and `TestTable` caveats beneath each chart.
6. **Live Ingest Demo (`4:00 – 5:00`):** Insert `200` readings one-by-one into `sensor_readings_demo`, show growing row count and `p50`/`p95`/`p99` Thrift write latency, then click **Reset demo table**. (If Docker is unavailable, toggle **Saved snapshot** in the sidebar.)
