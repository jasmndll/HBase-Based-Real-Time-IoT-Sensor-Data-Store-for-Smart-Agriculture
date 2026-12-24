package com.agri.iot.config;

import com.agri.iot.model.RowKeyUtil.RowKeyMode;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;

import java.util.List;

/**
 * Typed configuration properties bound from {@code application.yaml}.
 */
@Configuration
@ConfigurationProperties(prefix = "app")
public class AppProperties {

    @Value("${rowkey.mode:unsalted}")
    private String rowKeyModeRaw = "unsalted";

    private HBaseProps hbase = new HBaseProps();
    private SimulatorProps simulator = new SimulatorProps();
    private BenchmarkProps benchmark = new BenchmarkProps();

    public RowKeyMode getRowKeyMode() {
        return "salted".equalsIgnoreCase(rowKeyModeRaw) ? RowKeyMode.SALTED : RowKeyMode.UNSALTED;
    }

    public String getRowKeyModeRaw() {
        return rowKeyModeRaw;
    }

    public void setRowKeyModeRaw(String rowKeyModeRaw) {
        this.rowKeyModeRaw = rowKeyModeRaw;
    }

    public HBaseProps getHbase() { return hbase; }
    public void setHbase(HBaseProps hbase) { this.hbase = hbase; }
    public SimulatorProps getSimulator() { return simulator; }
    public void setSimulator(SimulatorProps simulator) { this.simulator = simulator; }
    public BenchmarkProps getBenchmark() { return benchmark; }
    public void setBenchmark(BenchmarkProps benchmark) { this.benchmark = benchmark; }

    public static class HBaseProps {
        private String zookeeperQuorum = "localhost";
        private int zookeeperPort = 2181;
        private String tableName = "sensor_readings";
        private String unsaltedTableName = "sensor_readings_unsalted";
        private int saltBuckets = 16;
        private long writeBufferBytes = 4 * 1024 * 1024L;
        private int maxRetries = 5;
        private int operationTimeoutMs = 10000;
        private int rpcTimeoutMs = 5000;
        private boolean connectOnStartup = false;

        public String getZookeeperQuorum() { return zookeeperQuorum; }
        public void setZookeeperQuorum(String zookeeperQuorum) { this.zookeeperQuorum = zookeeperQuorum; }
        public int getZookeeperPort() { return zookeeperPort; }
        public void setZookeeperPort(int zookeeperPort) { this.zookeeperPort = zookeeperPort; }
        public String getTableName() { return tableName; }
        public void setTableName(String tableName) { this.tableName = tableName; }
        public String getUnsaltedTableName() { return unsaltedTableName; }
        public void setUnsaltedTableName(String unsaltedTableName) { this.unsaltedTableName = unsaltedTableName; }
        public int getSaltBuckets() { return saltBuckets; }
        public void setSaltBuckets(int saltBuckets) { this.saltBuckets = saltBuckets; }
        public long getWriteBufferBytes() { return writeBufferBytes; }
        public void setWriteBufferBytes(long writeBufferBytes) { this.writeBufferBytes = writeBufferBytes; }
        public int getMaxRetries() { return maxRetries; }
        public void setMaxRetries(int maxRetries) { this.maxRetries = maxRetries; }
        public int getOperationTimeoutMs() { return operationTimeoutMs; }
        public void setOperationTimeoutMs(int operationTimeoutMs) { this.operationTimeoutMs = operationTimeoutMs; }
        public int getRpcTimeoutMs() { return rpcTimeoutMs; }
        public void setRpcTimeoutMs(int rpcTimeoutMs) { this.rpcTimeoutMs = rpcTimeoutMs; }
        public boolean isConnectOnStartup() { return connectOnStartup; }
        public void setConnectOnStartup(boolean connectOnStartup) { this.connectOnStartup = connectOnStartup; }
    }

    public static class SimulatorProps {
        private int sensorCount = 500;
        private int fieldCount = 10;
        private int readingsPerSecond = 100;
        private double anomalyProbability = 0.05;
        private String replayCsvPath = "data/smart_poultry_iot_sensor_data.csv";

        public int getSensorCount() { return sensorCount; }
        public void setSensorCount(int sensorCount) { this.sensorCount = sensorCount; }
        public int getFieldCount() { return fieldCount; }
        public void setFieldCount(int fieldCount) { this.fieldCount = fieldCount; }
        public int getReadingsPerSecond() { return readingsPerSecond; }
        public void setReadingsPerSecond(int readingsPerSecond) { this.readingsPerSecond = readingsPerSecond; }
        public double getAnomalyProbability() { return anomalyProbability; }
        public void setAnomalyProbability(double anomalyProbability) { this.anomalyProbability = anomalyProbability; }
        public String getReplayCsvPath() { return replayCsvPath; }
        public void setReplayCsvPath(String replayCsvPath) { this.replayCsvPath = replayCsvPath; }
    }

    public static class BenchmarkProps {
        private String outputDir = "benchmark-results";
        private int batchSize = 500;
        private int syntheticSensorCount = 500;
        private List<Integer> defaultRowCounts = List.of(10000, 100000, 1000000);

        public String getOutputDir() { return outputDir; }
        public void setOutputDir(String outputDir) { this.outputDir = outputDir; }
        public int getBatchSize() { return batchSize; }
        public void setBatchSize(int batchSize) { this.batchSize = batchSize; }
        public int getSyntheticSensorCount() { return syntheticSensorCount; }
        public void setSyntheticSensorCount(int syntheticSensorCount) { this.syntheticSensorCount = syntheticSensorCount; }
        public List<Integer> getDefaultRowCounts() { return defaultRowCounts; }
        public void setDefaultRowCounts(List<Integer> defaultRowCounts) { this.defaultRowCounts = defaultRowCounts; }
    }
}
