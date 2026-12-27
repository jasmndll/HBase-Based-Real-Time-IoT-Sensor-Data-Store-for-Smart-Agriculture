#!/usr/bin/env bash
set -e

COLS="HBASE_ROW_KEY,m:temperature,m:humidity,m:gas_ppm,m:soil_moisture,meta:ventilation_status,meta:anomaly_flag,meta:zone,meta:sensor_dropout,meta:source"

echo "=== 1. 50k ImportTsv Direct Mode -> sensor_readings_direct ==="
T0=$(date +%s%3N)
hbase org.apache.hadoop.hbase.mapreduce.ImportTsv -Dimporttsv.columns="$COLS" sensor_readings_direct /iot/staging/poultry_50k_hbase.tsv
T1=$(date +%s%3N)
echo "50K_DIRECT_MS=$((T1 - T0))"

echo "=== 2. 50k ImportTsv Bulk Load (HFile + completebulkload) -> sensor_readings ==="
hdfs dfs -rm -r -f /iot/hfiles/poultry_50k >/dev/null 2>&1 || true
T2=$(date +%s%3N)
hbase org.apache.hadoop.hbase.mapreduce.ImportTsv -Dimporttsv.columns="$COLS" -Dimporttsv.bulk.output=/iot/hfiles/poultry_50k sensor_readings /iot/staging/poultry_50k_hbase.tsv
T3=$(date +%s%3N)
hbase completebulkload /iot/hfiles/poultry_50k sensor_readings
T4=$(date +%s%3N)
echo "50K_HFILE_GEN_MS=$((T3 - T2))"
echo "50K_COMPLETEBULKLOAD_MS=$((T4 - T3))"
echo "50K_BULK_TOTAL_MS=$((T4 - T2))"

echo "=== 3. Truncate both tables (preserving 16 pre-split regions) before 1M comparison ==="
hbase shell << 'EOF'
disable 'sensor_readings'
truncate_preserve 'sensor_readings'
disable 'sensor_readings_direct'
truncate_preserve 'sensor_readings_direct'
exit
EOF

echo "=== 4. 1M ImportTsv Direct Mode -> sensor_readings_direct ==="
T5=$(date +%s%3N)
hbase org.apache.hadoop.hbase.mapreduce.ImportTsv -Dimporttsv.columns="$COLS" sensor_readings_direct /iot/staging/synthetic_1m_hbase.tsv
T6=$(date +%s%3N)
echo "1M_DIRECT_MS=$((T6 - T5))"

echo "=== 5. 1M ImportTsv Bulk Load (HFile + completebulkload) -> sensor_readings ==="
hdfs dfs -rm -r -f /iot/hfiles/synthetic_1m >/dev/null 2>&1 || true
T7=$(date +%s%3N)
hbase org.apache.hadoop.hbase.mapreduce.ImportTsv -Dimporttsv.columns="$COLS" -Dimporttsv.bulk.output=/iot/hfiles/synthetic_1m sensor_readings /iot/staging/synthetic_1m_hbase.tsv
T8=$(date +%s%3N)
hbase completebulkload /iot/hfiles/synthetic_1m sensor_readings
T9=$(date +%s%3N)
echo "1M_HFILE_GEN_MS=$((T8 - T7))"
echo "1M_COMPLETEBULKLOAD_MS=$((T9 - T8))"
echo "1M_BULK_TOTAL_MS=$((T9 - T7))"

echo "=== 6. Flush & Compact sensor_readings, then run HBase Shell queries ==="
hbase shell << 'EOF'
flush 'sensor_readings'
major_compact 'sensor_readings'
sleep 5
get 'sensor_readings', 'ESP32-S3-ZoneA-0001_9223370269629175807'
scan 'sensor_readings', {STARTROW => 'ESP32-S3-ZoneA-0001_', STOPROW => 'ESP32-S3-ZoneA-0001_~', LIMIT => 3}
scan 'sensor_readings', {FILTER => "SingleColumnValueFilter('meta', 'anomaly_flag', =, 'binary:1')", LIMIT => 3}
scan 'sensor_readings', {FILTER => "SingleColumnValueFilter('m', 'gas_ppm', >, 'binary:0250.00')", LIMIT => 3}
exit
EOF

echo "=== 7. HFiles in HDFS (/hbase/data/default/sensor_readings) ==="
hdfs dfs -ls -R /hbase/data/default/sensor_readings | head -n 45
echo "=== 8. WALs in HDFS (/hbase/WALs) ==="
hdfs dfs -ls -R /hbase/WALs
