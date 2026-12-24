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

  echo "HDFS + YARN daemons started."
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
