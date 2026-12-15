package com.agri.iot.config;

import jakarta.annotation.PreDestroy;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.io.IOException;

/**
 * Manages a thread-safe, pooled Apache HBase {@link Connection}.
 *
 * <p>HBase {@link Connection} objects are heavyweight (they manage ZooKeeper sessions,
 * meta-cache, and Netty/RPC connection pools) and are designed to be created once per
 * application and shared across all threads. {@link org.apache.hadoop.hbase.client.Table}
 * and {@link org.apache.hadoop.hbase.client.BufferedMutator} instances are lightweight
 * and obtained per-operation or per-batch from this shared connection.
 */
@Component
public class HBaseConfig {

    private static final Logger log = LoggerFactory.getLogger(HBaseConfig.class);

    private final AppProperties props;
    private volatile Connection connection;

    public HBaseConfig(AppProperties props) {
        this.props = props;
        if (props.getHbase().isConnectOnStartup()) {
            try {
                getConnection();
            } catch (IOException e) {
                log.warn("Could not connect to HBase on startup (will retry lazily): {}", e.getMessage());
            }
        }
    }

    /**
     * Returns the shared HBase {@link Connection}, initializing it lazily on first use.
     */
    public Connection getConnection() throws IOException {
        Connection conn = this.connection;
        if (conn == null || conn.isClosed()) {
            synchronized (this) {
                conn = this.connection;
                if (conn == null || conn.isClosed()) {
                    Configuration conf = HBaseConfiguration.create();
                    conf.set("hbase.zookeeper.quorum", props.getHbase().getZookeeperQuorum());
                    conf.setInt("hbase.zookeeper.property.clientPort", props.getHbase().getZookeeperPort());
                    conf.setInt("hbase.client.retries.number", props.getHbase().getMaxRetries());
                    conf.setInt("hbase.client.operation.timeout", props.getHbase().getOperationTimeoutMs());
                    conf.setInt("hbase.rpc.timeout", props.getHbase().getRpcTimeoutMs());
                    log.info("Initializing HBase Connection to ZooKeeper {}:{}",
                            props.getHbase().getZookeeperQuorum(), props.getHbase().getZookeeperPort());
                    conn = ConnectionFactory.createConnection(conf);
                    this.connection = conn;
                }
            }
        }
        return conn;
    }

    @PreDestroy
    public void close() {
        if (connection != null && !connection.isClosed()) {
            try {
                connection.close();
                log.info("HBase Connection closed cleanly.");
            } catch (IOException e) {
                log.warn("Error closing HBase Connection: {}", e.getMessage());
            }
        }
    }
}
