# HBase-Based Real-Time IoT Sensor Data Store for Smart Agriculture

A pure **Apache Hadoop ecosystem** project (**HDFS**, **HBase**, **Hive**, **MapReduce / Hadoop Streaming**, and **Python** preprocessing) for storing and analyzing smart-agriculture IoT sensor telemetry.

- **Data Lake (HDFS):** Raw ingestion (`/iot/raw`), preprocessed TSVs (`/iot/staging`), HFiles (`/iot/hfiles`), batch analytics (`/iot/analytics`), and archival (`/iot/archive`).
- **Low-Latency Serving Store (HBase on HDFS):** Stores time-series readings in `sensor_readings` (`m` and `meta` column families) backed by HDFS HFiles and WALs.
- **Batch Analytics (Hive & Hadoop Streaming):** External Hive tables and Python MapReduce streaming jobs over HDFS data.

*(Setup, phase-by-phase runbook, and benchmark results are being populated across Phases 1–7.)*
