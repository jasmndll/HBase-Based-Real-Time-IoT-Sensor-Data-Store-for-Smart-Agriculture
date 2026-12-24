#!/usr/bin/env bash
set -e

cp /workspace/docker/hive/hive-site.xml /opt/hive/conf/hive-site.xml
export JAVA_TOOL_OPTIONS="--add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.lang.reflect=ALL-UNNAMED --add-opens=java.base/java.lang.invoke=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED --add-opens=java.base/java.util.concurrent=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens=java.base/java.nio=ALL-UNNAMED --add-opens=java.base/java.time=ALL-UNNAMED --add-opens=java.base/java.io=ALL-UNNAMED --add-opens=java.base/java.net=ALL-UNNAMED --add-opens=java.base/java.text=ALL-UNNAMED --add-opens=java.base/java.security=ALL-UNNAMED --add-opens=java.base/java.math=ALL-UNNAMED"
export HADOOP_OPTS="$HADOOP_OPTS $JAVA_TOOL_OPTIONS"

if [ ! -d "/opt/hive/metastore_db" ]; then
  echo "=== Initializing Hive Derby Metastore ==="
  schematool -dbType derby -initSchema
fi

echo "=== 1. Running Hive Analytics (/workspace/hive/analytics.hql) ==="
H0=$(date +%s%3N)
beeline -u "jdbc:hive2://" -f /workspace/hive/analytics.hql
H1=$(date +%s%3N)
echo "HIVE_TOTAL_MS=$((H1 - H0))"

echo "=== Hive Results: Daily Avg (first 5 rows) ==="
hdfs dfs -cat /iot/analytics/hive_daily_avg_50k/* | head -n 5
echo "=== Hive Results: Anomalies per Sensor ==="
hdfs dfs -cat /iot/analytics/hive_anomalies_50k/*
echo "=== Hive Results: Ventilation OFF Duration ==="
hdfs dfs -cat /iot/analytics/hive_vent_off_50k/*
echo "=== Hive Results: Gas > 250 ppm Events ==="
hdfs dfs -cat /iot/analytics/hive_gas_events_50k/*

echo "=== 2. Running Hadoop Streaming MapReduce (50k) ==="
tr -d '\r' < /workspace/scripts/mr_daily_avg_mapper.py > /tmp/mr_mapper.py
tr -d '\r' < /workspace/scripts/mr_daily_avg_reducer.py > /tmp/mr_reducer.py
chmod +x /tmp/mr_mapper.py /tmp/mr_reducer.py

STREAMING_JAR="/opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.3.6.jar"

hdfs dfs -rm -r -f /iot/analytics/mr_daily_avg_50k >/dev/null 2>&1 || true
M0=$(date +%s%3N)
hadoop jar "$STREAMING_JAR" \
  -D mapreduce.job.name="IoT_Daily_Avg_50k" \
  -D stream.num.map.output.key.fields=2 \
  -files /tmp/mr_mapper.py,/tmp/mr_reducer.py \
  -mapper "python3 mr_mapper.py" \
  -reducer "python3 mr_reducer.py" \
  -input /iot/staging/poultry_50k_hive \
  -output /iot/analytics/mr_daily_avg_50k
M1=$(date +%s%3N)
echo "MR_STREAMING_50K_MS=$((M1 - M0))"
echo "=== MR 50k Output (first 5 rows) ==="
hdfs dfs -cat /iot/analytics/mr_daily_avg_50k/part-* | head -n 5

echo "=== 3. Running Hadoop Streaming MapReduce (1M) ==="
hdfs dfs -rm -r -f /iot/analytics/mr_daily_avg_1m >/dev/null 2>&1 || true
M2=$(date +%s%3N)
hadoop jar "$STREAMING_JAR" \
  -D mapreduce.job.name="IoT_Daily_Avg_1M" \
  -D stream.num.map.output.key.fields=2 \
  -files /tmp/mr_mapper.py,/tmp/mr_reducer.py \
  -mapper "python3 mr_mapper.py" \
  -reducer "python3 mr_reducer.py" \
  -input /iot/staging/synthetic_1m_hive \
  -output /iot/analytics/mr_daily_avg_1m
M3=$(date +%s%3N)
echo "MR_STREAMING_1M_MS=$((M3 - M2))"
echo "=== MR 1M Output (first 5 rows) ==="
hdfs dfs -cat /iot/analytics/mr_daily_avg_1m/part-* | head -n 5
