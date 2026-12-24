#!/usr/bin/env bash
set -e

echo "=== Running HBase PerformanceEvaluation (hbase pe) on HBase 2.6.0-hadoop3 + HDFS 3.3.6 ==="
for CMD in sequentialWrite randomWrite randomRead scanRange100; do
  echo ">>> hbase pe --nomapred --rows=25000 $CMD 4 (100,000 total ops)"
  hbase pe --nomapred --rows=25000 "$CMD" 4 2>&1 | grep -E "Summary|Finished|Avg|95th|99th|50th|Latency|rows/sec|Min|Max" || true
done
