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
3. **Show measured `hbase pe` & `ImportTsv` benchmark results:**
   ```bash
   cat benchmark-results/benchmarks.csv
   ```
