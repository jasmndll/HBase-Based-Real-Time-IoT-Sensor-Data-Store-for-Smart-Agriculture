package com.agri.iot.repository;

import com.agri.iot.config.AppProperties;
import com.agri.iot.config.HBaseConfig;
import com.agri.iot.exception.HBaseStorageException;
import com.agri.iot.model.RowKeyUtil;
import com.agri.iot.model.RowKeyUtil.RowKeyMode;
import com.agri.iot.model.SensorReading;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.BufferedMutator;
import org.apache.hadoop.hbase.client.BufferedMutatorParams;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RetriesExhaustedWithDetailsException;
import org.apache.hadoop.hbase.util.Bytes;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Repository;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/**
 * Phase 4: High-throughput HBase Ingestion Repository.
 *
 * <p>Uses {@link BufferedMutator} backed by the shared {@link Connection} pool to batch
 * {@link Put} mutations asynchronously into 4 MB buffers.
 */
@Repository
public class SensorIngestionRepository {

    private static final Logger log = LoggerFactory.getLogger(SensorIngestionRepository.class);

    public static final byte[] CF_MEASUREMENTS = Bytes.toBytes("m");
    public static final byte[] CF_META = Bytes.toBytes("meta");

    public static final byte[] COL_TEMPERATURE = Bytes.toBytes("temperature");
    public static final byte[] COL_HUMIDITY = Bytes.toBytes("humidity");
    public static final byte[] COL_GAS_PPM = Bytes.toBytes("gas_ppm");
    public static final byte[] COL_SOIL_MOISTURE = Bytes.toBytes("soil_moisture");

    public static final byte[] COL_VENTILATION_STATUS = Bytes.toBytes("ventilation_status");
    public static final byte[] COL_ANOMALY_FLAG = Bytes.toBytes("anomaly_flag");
    public static final byte[] COL_ZONE = Bytes.toBytes("zone");
    public static final byte[] COL_SENSOR_DROPOUT = Bytes.toBytes("sensor_dropout");
    public static final byte[] COL_SOURCE = Bytes.toBytes("source");

    private final HBaseConfig hBaseConfig;
    private final AppProperties props;

    public SensorIngestionRepository(HBaseConfig hBaseConfig, AppProperties props) {
        this.hBaseConfig = hBaseConfig;
        this.props = props;
    }

    public record IngestionResult(int totalRequested, int succeeded, int failed, long elapsedMs, double writesPerSec) {
    }

    public IngestionResult ingestBatch(List<SensorReading> readings) {
        return ingestBatchToTable(readings, props.getHbase().getTableName(), props.getRowKeyMode());
    }

    public IngestionResult ingestBatchToTable(List<SensorReading> readings, String tableNameStr, RowKeyMode mode) {
        if (readings == null || readings.isEmpty()) {
            return new IngestionResult(0, 0, 0, 0, 0.0);
        }

        long startNs = System.nanoTime();
        List<RetriesExhaustedWithDetailsException> asyncErrors = Collections.synchronizedList(new ArrayList<>());

        BufferedMutator.ExceptionListener listener = (exception, mutator) -> {
            log.error("BufferedMutator async write failure for {} mutations: {}",
                    exception.getNumExceptions(), exception.getMessage());
            asyncErrors.add(exception);
        };

        TableName tableName = TableName.valueOf(tableNameStr);
        BufferedMutatorParams params = new BufferedMutatorParams(tableName)
                .writeBufferSize(props.getHbase().getWriteBufferBytes())
                .listener(listener);

        int failedCount = 0;
        try {
            Connection conn = hBaseConfig.getConnection();
            try (BufferedMutator mutator = conn.getBufferedMutator(params)) {
                for (SensorReading r : readings) {
                    mutator.mutate(toPut(r, mode));
                }
                mutator.flush();
            }
        } catch (RetriesExhaustedWithDetailsException e) {
            throw new HBaseStorageException("Failed to ingest batch after retries: " + e.getMessage(), e);
        } catch (IOException e) {
            throw new HBaseStorageException("HBase I/O error during batch ingestion: " + e.getMessage(), e);
        }

        for (RetriesExhaustedWithDetailsException err : asyncErrors) {
            failedCount += err.getNumExceptions();
        }

        long elapsedMs = Math.max(1, (System.nanoTime() - startNs) / 1_000_000L);
        int succeeded = Math.max(0, readings.size() - failedCount);
        double writesPerSec = (succeeded * 1000.0) / elapsedMs;

        log.info("Ingested {}/{} readings (mode={}) into '{}' in {} ms ({} writes/sec)",
                succeeded, readings.size(), mode, tableNameStr, elapsedMs, String.format(Locale.US, "%.1f", writesPerSec));

        return new IngestionResult(readings.size(), succeeded, failedCount, elapsedMs, writesPerSec);
    }

    public Put toPut(SensorReading r, RowKeyMode mode) {
        String rowKey = RowKeyUtil.buildRowKey(r.sensorId(), r.timestampMs(), mode, props.getHbase().getSaltBuckets());

        // Omit event timestamp from addColumn so HBase uses ingestion wall-clock time for TTL retention;
        // otherwise historical CSV replays older than TTL (30 days) would be expired immediately on write.
        Put put = new Put(Bytes.toBytes(rowKey));
        put.addColumn(CF_MEASUREMENTS, COL_TEMPERATURE, Bytes.toBytes(formatMetric6(r.temperature())));
        put.addColumn(CF_MEASUREMENTS, COL_HUMIDITY, Bytes.toBytes(formatMetric6(r.humidity())));
        put.addColumn(CF_MEASUREMENTS, COL_GAS_PPM, Bytes.toBytes(formatGas7(r.gasPpm())));
        put.addColumn(CF_MEASUREMENTS, COL_SOIL_MOISTURE, Bytes.toBytes(formatMetric6(r.soilMoisture())));

        put.addColumn(CF_META, COL_VENTILATION_STATUS, Bytes.toBytes(r.ventilationStatus()));
        put.addColumn(CF_META, COL_ANOMALY_FLAG, Bytes.toBytes(String.valueOf(r.anomalyFlag())));
        put.addColumn(CF_META, COL_ZONE, Bytes.toBytes(r.zone()));
        put.addColumn(CF_META, COL_SENSOR_DROPOUT, Bytes.toBytes(String.valueOf(r.sensorDropout())));
        put.addColumn(CF_META, COL_SOURCE, Bytes.toBytes(r.source()));
        return put;
    }

    /** Formats temperature, humidity, and soil_moisture as {@code %06.2f}. */
    public static String formatMetric6(double value) {
        return String.format(Locale.US, "%06.2f", Math.max(0.0, value));
    }

    /** Formats gas_ppm as {@code %07.2f} so values >= 1000.00 sort lexicographically. */
    public static String formatGas7(double value) {
        return String.format(Locale.US, "%07.2f", Math.max(0.0, value));
    }
}
