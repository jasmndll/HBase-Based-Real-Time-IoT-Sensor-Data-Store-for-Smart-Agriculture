#!/usr/bin/env bash
set -e

ROLE="${NODE_ROLE:-pseudo}"

if [ "$ROLE" = "pseudo" ]; then
  if [ ! -d "/hadoop/dfs/name/current" ]; then
    echo "Formatting HDFS NameNode..."
    hdfs namenode -format -force -nonInteractive
  fi

  hdfs --daemon start namenode
  hdfs --daemon start secondarynamenode
  hdfs --daemon start datanode
  yarn --daemon start resourcemanager
  yarn --daemon start nodemanager

  # Ensure HBase has HDFS & site configs, then start ZK, HMaster, HRegionServer, and Thrift (9090)
  cp /opt/hadoop/etc/hadoop/core-site.xml /opt/hbase/conf/core-site.xml
  cp /opt/hadoop/etc/hadoop/hdfs-site.xml /opt/hbase/conf/hdfs-site.xml
  if [ -f "/workspace/docker/hbase/hbase-site.xml" ]; then
    cp /workspace/docker/hbase/hbase-site.xml /opt/hbase/conf/hbase-site.xml
  fi

  hbase-daemon.sh start zookeeper || true
  sleep 3
  hbase-daemon.sh start master || true
  sleep 5
  hbase-daemon.sh start regionserver || true
  sleep 3
  hbase-daemon.sh start thrift -p 9090 || true

  echo "HDFS, YARN, HBase, and HBase Thrift (9090) daemons started."
elif [ "$ROLE" = "namenode-only" ]; then
  if [ ! -d "/hadoop/dfs/name/current" ]; then
    hdfs namenode -format -force -nonInteractive
  fi
  hdfs --daemon start namenode
  yarn --daemon start resourcemanager
elif [ "$ROLE" = "datanode-only" ]; then
  hdfs --daemon start datanode
  yarn --daemon start nodemanager
fi

tail -f /dev/null
