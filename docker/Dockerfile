FROM eclipse-temurin:17-jdk-jammy

ENV DEBIAN_FRONTEND=noninteractive
ENV HADOOP_VERSION=3.3.6
ENV HBASE_VERSION=2.6.0
ENV HIVE_VERSION=4.0.1
ENV HADOOP_HOME=/opt/hadoop
ENV HBASE_HOME=/opt/hbase
ENV HIVE_HOME=/opt/hive
ENV HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop
ENV HBASE_CONF_DIR=/opt/hbase/conf
ENV HIVE_CONF_DIR=/opt/hive/conf
ENV PATH=$PATH:/opt/hadoop/bin:/opt/hadoop/sbin:/opt/hbase/bin:/opt/hive/bin

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl wget ca-certificates tar gzip procps net-tools python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL "https://archive.apache.org/dist/hadoop/common/hadoop-${HADOOP_VERSION}/hadoop-${HADOOP_VERSION}.tar.gz" -o /tmp/hadoop.tar.gz \
    && tar -xzf /tmp/hadoop.tar.gz -C /opt \
    && mv "/opt/hadoop-${HADOOP_VERSION}" "${HADOOP_HOME}" \
    && rm -f /tmp/hadoop.tar.gz

RUN curl -fsSL "https://archive.apache.org/dist/hbase/${HBASE_VERSION}/hbase-${HBASE_VERSION}-hadoop3-bin.tar.gz" -o /tmp/hbase.tar.gz \
    && tar -xzf /tmp/hbase.tar.gz -C /opt \
    && mv "/opt/hbase-${HBASE_VERSION}-hadoop3" "${HBASE_HOME}" \
    && rm -f /tmp/hbase.tar.gz

RUN curl -fsSL "https://archive.apache.org/dist/hive/hive-${HIVE_VERSION}/apache-hive-${HIVE_VERSION}-bin.tar.gz" -o /tmp/hive.tar.gz \
    && tar -xzf /tmp/hive.tar.gz -C /opt \
    && mv "/opt/apache-hive-${HIVE_VERSION}-bin" "${HIVE_HOME}" \
    && rm -f /tmp/hive.tar.gz

# Configure JDK 17 module opens for Hadoop 3.3.6, HBase 2.6.0, and Hive 4.0.1
RUN echo 'export JAVA_HOME=/opt/java/openjdk' >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh \
    && echo 'export HADOOP_OPTS="--add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED --add-opens=java.base/java.nio=ALL-UNNAMED --add-opens=java.base/java.time=ALL-UNNAMED"' >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh \
    && echo 'export HDFS_NAMENODE_USER=root' >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh \
    && echo 'export HDFS_DATANODE_USER=root' >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh \
    && echo 'export HDFS_SECONDARYNAMENODE_USER=root' >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh \
    && echo 'export YARN_RESOURCEMANAGER_USER=root' >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh \
    && echo 'export YARN_NODEMANAGER_USER=root' >> ${HADOOP_HOME}/etc/hadoop/hadoop-env.sh \
    && echo 'export JAVA_HOME=/opt/java/openjdk' >> ${HBASE_HOME}/conf/hbase-env.sh \
    && echo 'export HBASE_MANAGES_ZK=true' >> ${HBASE_HOME}/conf/hbase-env.sh \
    && echo 'export HBASE_OPTS="$HBASE_OPTS --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED --add-opens=java.base/java.nio=ALL-UNNAMED"' >> ${HBASE_HOME}/conf/hbase-env.sh

COPY docker/hadoop/core-site.xml ${HADOOP_HOME}/etc/hadoop/core-site.xml
COPY docker/hadoop/hdfs-site.xml ${HADOOP_HOME}/etc/hadoop/hdfs-site.xml
COPY docker/hadoop/mapred-site.xml ${HADOOP_HOME}/etc/hadoop/mapred-site.xml
COPY docker/hadoop/yarn-site.xml ${HADOOP_HOME}/etc/hadoop/yarn-site.xml
COPY docker/hbase/hbase-site.xml ${HBASE_HOME}/conf/hbase-site.xml
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/entrypoint.sh && chmod +x /usr/local/bin/entrypoint.sh

RUN mkdir -p /hadoop/dfs/name /hadoop/dfs/data /hadoop/tmp /hbase-zk

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
