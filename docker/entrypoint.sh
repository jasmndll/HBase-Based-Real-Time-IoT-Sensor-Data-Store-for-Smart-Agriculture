#!/usr/bin/env bash
set -e

ROLE="${NODE_ROLE:-pseudo}"

wait_port() {
  local port="$1"
  local name="$2"
  local tries=0
  until python3 -c "import socket
for h in ('127.0.0.1', 'namenode'):
    try:
        s = socket.create_connection((h, ${port}), 1); s.close(); raise SystemExit(0)
    except OSError:
        pass
raise SystemExit(1)" 2>/dev/null; do
    tries=$((tries + 1))
    if [ "$tries" -ge 60 ]; then
      echo "Timed out waiting for ${name} on port ${port}"
      return 1
    fi
    sleep 1
  done
  echo "${name} is ready on port ${port}."
}

if [ "$ROLE" = "pseudo" ]; then
  # Always remove stale PID files so restarts never skip starting daemons
  rm -f /tmp/hadoop-*.pid /tmp/hbase-*.pid

  if [ ! -d "/hadoop/dfs/name/current" ]; then
    echo "Formatting HDFS NameNode..."
    hdfs namenode -format -force -nonInteractive
  fi

  hdfs --daemon start namenode
  hdfs --daemon start secondarynamenode
  hdfs --daemon start datanode
  yarn --daemon start resourcemanager
  yarn --daemon start nodemanager

  wait_port 9000 "HDFS NameNode"
  hdfs dfsadmin -safemode wait || true

  # Ensure HBase has HDFS & site configs, then start ZK -> HMaster -> HRegionServer -> Thrift (9090)
  cp /opt/hadoop/etc/hadoop/core-site.xml /opt/hbase/conf/core-site.xml
  cp /opt/hadoop/etc/hadoop/hdfs-site.xml /opt/hbase/conf/hdfs-site.xml
  if [ -f "/workspace/docker/hbase/hbase-site.xml" ]; then
    cp /workspace/docker/hbase/hbase-site.xml /opt/hbase/conf/hbase-site.xml
  fi

  hbase-daemon.sh start zookeeper
  wait_port 2181 "ZooKeeper"

  hbase-daemon.sh start master
  wait_port 16000 "HBase Master"

  hbase-daemon.sh start regionserver
  wait_port 16020 "HBase RegionServer"

  hbase-daemon.sh start thrift -p 9090
  wait_port 9090 "HBase Thrift"

  echo "All 9 daemons (HDFS, YARN, ZooKeeper, HBase, Thrift 9090) are UP and ready."
elif [ "$ROLE" = "namenode-only" ]; then
  rm -f /tmp/hadoop-*.pid
  if [ ! -d "/hadoop/dfs/name/current" ]; then
    hdfs namenode -format -force -nonInteractive
  fi
  hdfs --daemon start namenode
  yarn --daemon start resourcemanager
elif [ "$ROLE" = "datanode-only" ]; then
  rm -f /tmp/hadoop-*.pid
  hdfs --daemon start datanode
  yarn --daemon start nodemanager
fi

tail -f /dev/null
