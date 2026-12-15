package com.agri.iot.repository;

import com.agri.iot.config.AppProperties;
import com.agri.iot.config.HBaseConfig;
import com.agri.iot.exception.HBaseStorageException;
import com.agri.iot.model.RowKeyUtil;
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
 * {@link Put} mutations asynchronously into 4 MB buffers, reducing RPC round-trips.
 * Captures and retries failed mutations via {@link BufferedMutator.ExceptionListener}.
 */
@Repository
public class SensorIngestionRepository {

    private static final Logger log = LoggerFactory.getLogger(SensorIngestionRepository.class);

    public static final byte[] CF_MEASUREMENTS = Bytes.toBytes("m");
    public static final byte[] CF_META = Bytes.toBytes("meta");

    public static final byte[] COL_SOIL_MOISTURE = Bytes.toBytes("soil_moisture");
    public static final byte[] COL_TEMPERATURE = Bytes.toBytes("temperature");
    public static final byte[] COL_HUMIDITY = Bytes.toBytes("humidity");
    public static final byte[] COL_FIELD_ID = Bytes.toBytes("field_id");
    public static final byte[] COL_LOCATION = Bytes.toBytes("location");
    public static final byte[] COL_BATTERY = Bytes.toBytes("battery");

    private final HBaseConfig hBaseConfig;
    private final AppProperties props;

    public SensorIngestionRepository(HBaseConfig hBaseConfig, AppProperties props) {
        this.hBaseConfig = hBaseConfig;
        this.props = props;
    }

    public record IngestionResult(int totalRequested, int succeeded, int failed, long elapsedMs, double writesPerSec) {
    }

    /**
     * Ingests a batch of readings into the primary salted {@code sensor_readings} table.
     */
    public IngestionResult ingestBatch(List<SensorReading> readings) {
        return ingestBatchToTable(readings, props.getHbase().getTableName(), true);
    }

    /**
     * Ingests a batch of readings into a specified table (salted or unsalted for benchmarks).
     */
    public IngestionResult ingestBatchToTable(List<SensorReading> readings, String tableNameStr, boolean salted) {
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
                    Put put = toPut(r, salted);
                    mutator.mutate(put);
                }
                mutator.flush();
            }
        } catch (RetriesExhaustedWithDetailsException e) {
            failedCount += e.getNumExceptions();
            log.error("HBase batch write exhausted retries for {} rows: {}", e.getNumExceptions(), e.getMessage());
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

        log.info("Ingested {}/{} readings into '{}' in {} ms ({} writes/sec)",
                succeeded, readings.size(), tableNameStr, elapsedMs, String.format(Locale.US, "%.1f", writesPerSec));

        return new IngestionResult(readings.size(), succeeded, failedCount, elapsedMs, writesPerSec);
    }

    /**
     * Converts a {@link SensorReading} into an HBase {@link Put}.
     *
     * <p>Numeric values are stored as zero-padded fixed-width strings ({@code %06.2f}) so that
     * lexicographical byte comparison in HBase {@code SingleColumnValueFilter} matches numerical order
     * and cells remain human-readable in HBase Shell.
     */
    public Put toPut(SensorReading r, boolean salted) {
        String rowKey = salted
                ? RowKeyUtil.buildSaltedRowKey(r.sensorId(), r.timestampMs(), props.getHbase().getSaltBuckets())
                : RowKeyUtil.buildUnsaltedRowKey(r.sensorId(), r.timestampMs());

        Put put = new Put(Bytes.toBytes(rowKey));
        put.addColumn(CF_MEASUREMENTS, COL_SOIL_MOISTURE, r.timestampMs(), Bytes.toBytes(formatMetric(r.soilMoisture())));
        put.addColumn(CF_MEASUREMENTS, COL_TEMPERATURE, r.timestampMs(), Bytes.toBytes(formatMetric(r.temperature())));
        put.addColumn(CF_MEASUREMENTS, COL_HUMIDITY, r.timestampMs(), Bytes.toBytes(formatMetric(r.humidity())));

        put.addColumn(CF_META, COL_FIELD_ID, r.timestampMs(), Bytes.toBytes(r.fieldId()));
        put.addColumn(CF_META, COL_LOCATION, r.timestampMs(), Bytes.toBytes(r.location()));
        put.addColumn(CF_META, COL_BATTERY, r.timestampMs(), Bytes.toBytes(formatMetric(r.battery())));
        return put;
    }

    public static String formatMetric(double value) {
        return String.format(Locale.US, "%06.2f", Math.max(0.0, value));
    }
}
