package com.agri.iot.repository;

import com.agri.iot.config.AppProperties;
import com.agri.iot.config.HBaseConfig;
import com.agri.iot.exception.HBaseStorageException;
import com.agri.iot.model.RowKeyUtil;
import com.agri.iot.model.RowKeyUtil.RowKeyMode;
import com.agri.iot.model.SensorReading;
import com.agri.iot.model.SensorStats;
import org.apache.hadoop.hbase.CompareOperator;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.ResultScanner;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.filter.FilterList;
import org.apache.hadoop.hbase.filter.SingleColumnValueFilter;
import org.apache.hadoop.hbase.util.Bytes;
import org.springframework.stereotype.Repository;

import java.io.IOException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.DoubleSummaryStatistics;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static com.agri.iot.repository.SensorIngestionRepository.*;

/**
 * Phase 5: HBase Query Layer supporting both {@code UNSALTED} and {@code SALTED} row keys,
 * dropout-aware aggregations, and real-field queries (anomalies, ventilation OFF, gas > threshold).
 */
@Repository
public class SensorQueryRepository {

    public enum Granularity {
        HOUR, DAY
    }

    private static final DateTimeFormatter HOUR_FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:00'Z'");
    private static final DateTimeFormatter DAY_FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd");

    private final HBaseConfig hBaseConfig;
    private final AppProperties props;

    public SensorQueryRepository(HBaseConfig hBaseConfig, AppProperties props) {
        this.hBaseConfig = hBaseConfig;
        this.props = props;
    }

    public Optional<SensorReading> findLatestBySensor(String sensorId) {
        return findLatestBySensor(sensorId, props.getHbase().getTableName(), props.getRowKeyMode());
    }

    public Optional<SensorReading> findLatestBySensor(String sensorId, String tableName, RowKeyMode mode) {
        String prefix = RowKeyUtil.buildSensorPrefix(sensorId, mode, props.getHbase().getSaltBuckets());
        Scan scan = new Scan()
                .withStartRow(Bytes.toBytes(prefix))
                .withStopRow(Bytes.toBytes(prefix + "\uffff"))
                .setCaching(1)
                .setLimit(1);

        try (Table table = getTable(tableName); ResultScanner scanner = table.getScanner(scan)) {
            Result r = scanner.next();
            return r == null ? Optional.empty() : Optional.of(mapResult(r, mode));
        } catch (IOException e) {
            throw new HBaseStorageException("Failed to fetch latest reading for " + sensorId, e);
        }
    }

    public List<SensorReading> findBySensorAndTimeRange(String sensorId, long startMs, long endMs, int limit) {
        return findBySensorAndTimeRange(sensorId, startMs, endMs, limit, props.getHbase().getTableName(), props.getRowKeyMode());
    }

    public List<SensorReading> findBySensorAndTimeRange(
            String sensorId, long startMs, long endMs, int limit, String tableName, RowKeyMode mode) {
        int buckets = props.getHbase().getSaltBuckets();
        String startRow = RowKeyUtil.buildRowKey(sensorId, endMs, mode, buckets);
        String stopRow = RowKeyUtil.buildRowKey(sensorId, startMs, mode, buckets) + "\uffff";

        Scan scan = new Scan()
                .withStartRow(Bytes.toBytes(startRow))
                .withStopRow(Bytes.toBytes(stopRow))
                .setCaching(Math.min(limit, 500))
                .setLimit(limit);

        return executeScan(scan, tableName, mode);
    }

    public List<SensorReading> findByZoneAndTimeWindow(String zone, long startMs, long endMs, int limit) {
        SingleColumnValueFilter zoneFilter = new SingleColumnValueFilter(
                CF_META, COL_ZONE, CompareOperator.EQUAL, Bytes.toBytes(zone));
        zoneFilter.setFilterIfMissing(true);

        Scan scan = new Scan()
                .setFilter(zoneFilter)
                .setCaching(500);
        return executeScanInEventWindow(scan, props.getHbase().getTableName(), props.getRowKeyMode(), startMs, endMs, limit);
    }

    /**
     * Hourly or daily aggregations for a sensor.
     * Excludes {@code sensorDropout == true} rows (0.0 temp/humidity) ONLY; non-dropout anomaly rows remain included.
     */
    public List<SensorStats> aggregateBySensor(String sensorId, long startMs, long endMs, Granularity granularity) {
        List<SensorReading> readings = findBySensorAndTimeRange(sensorId, startMs, endMs, 60_000);
        Map<String, List<SensorReading>> grouped = new LinkedHashMap<>();

        DateTimeFormatter fmt = (granularity == Granularity.HOUR) ? HOUR_FMT : DAY_FMT;
        for (SensorReading r : readings) {
            ZonedDateTime zdt = Instant.ofEpochMilli(r.timestampMs()).atZone(ZoneOffset.UTC);
            grouped.computeIfAbsent(zdt.format(fmt), k -> new ArrayList<>()).add(r);
        }

        List<SensorStats> stats = new ArrayList<>(grouped.size());
        for (Map.Entry<String, List<SensorReading>> entry : grouped.entrySet()) {
            List<SensorReading> allInBucket = entry.getValue();
            List<SensorReading> valid = allInBucket.stream().filter(r -> !r.sensorDropout()).toList();
            long excludedDropouts = allInBucket.size() - valid.size();

            if (valid.isEmpty()) {
                stats.add(new SensorStats(sensorId, entry.getKey(), 0, excludedDropouts,
                        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0));
                continue;
            }

            DoubleSummaryStatistics tStats = valid.stream().mapToDouble(SensorReading::temperature).summaryStatistics();
            DoubleSummaryStatistics hStats = valid.stream().mapToDouble(SensorReading::humidity).summaryStatistics();
            DoubleSummaryStatistics gStats = valid.stream().mapToDouble(SensorReading::gasPpm).summaryStatistics();
            DoubleSummaryStatistics mStats = valid.stream().mapToDouble(SensorReading::soilMoisture).summaryStatistics();

            stats.add(new SensorStats(
                    sensorId,
                    entry.getKey(),
                    valid.size(),
                    excludedDropouts,
                    round2(tStats.getAverage()), round2(tStats.getMin()), round2(tStats.getMax()),
                    round2(hStats.getAverage()), round2(hStats.getMin()), round2(hStats.getMax()),
                    round2(gStats.getAverage()), round2(gStats.getMin()), round2(gStats.getMax()),
                    round2(mStats.getAverage()), round2(mStats.getMin()), round2(mStats.getMax())
            ));
        }
        return stats;
    }

    /**
     * All anomalies (both {@code Anomaly_Flag=1} and {@code sensor_dropout=true}) for a sensor in a time range.
     */
    public List<SensorReading> findAnomaliesBySensor(String sensorId, long startMs, long endMs, int limit) {
        RowKeyMode mode = props.getRowKeyMode();
        int buckets = props.getHbase().getSaltBuckets();
        String startRow = RowKeyUtil.buildRowKey(sensorId, endMs, mode, buckets);
        String stopRow = RowKeyUtil.buildRowKey(sensorId, startMs, mode, buckets) + "\uffff";

        FilterList anomalyOrDropout = new FilterList(FilterList.Operator.MUST_PASS_ONE);
        SingleColumnValueFilter anomalyFilter = new SingleColumnValueFilter(
                CF_META, COL_ANOMALY_FLAG, CompareOperator.EQUAL, Bytes.toBytes("1"));
        anomalyFilter.setFilterIfMissing(true);
        SingleColumnValueFilter dropoutFilter = new SingleColumnValueFilter(
                CF_META, COL_SENSOR_DROPOUT, CompareOperator.EQUAL, Bytes.toBytes("true"));
        dropoutFilter.setFilterIfMissing(true);
        anomalyOrDropout.addFilter(anomalyFilter);
        anomalyOrDropout.addFilter(dropoutFilter);

        Scan scan = new Scan()
                .withStartRow(Bytes.toBytes(startRow))
                .withStopRow(Bytes.toBytes(stopRow))
                .setFilter(anomalyOrDropout)
                .setCaching(250)
                .setLimit(limit);

        return executeScan(scan, props.getHbase().getTableName(), mode);
    }

    /**
     * Readings recorded while {@code Ventilation_Status == OFF}.
     */
    public List<SensorReading> findByVentilationOff(long startMs, long endMs, int limit) {
        SingleColumnValueFilter ventFilter = new SingleColumnValueFilter(
                CF_META, COL_VENTILATION_STATUS, CompareOperator.EQUAL, Bytes.toBytes("OFF"));
        ventFilter.setFilterIfMissing(true);

        Scan scan = new Scan()
                .setFilter(ventFilter)
                .setCaching(500);
        return executeScanInEventWindow(scan, props.getHbase().getTableName(), props.getRowKeyMode(), startMs, endMs, limit);
    }

    /**
     * Readings where {@code m:gas_ppm > gasThresholdPpm} using zero-padded 7-char lexicographical comparison.
     */
    public List<SensorReading> findByGasAbove(double gasThresholdPpm, long startMs, long endMs, int limit) {
        SingleColumnValueFilter gasFilter = new SingleColumnValueFilter(
                CF_MEASUREMENTS, COL_GAS_PPM, CompareOperator.GREATER, Bytes.toBytes(formatGas7(gasThresholdPpm)));
        gasFilter.setFilterIfMissing(true);

        Scan scan = new Scan()
                .setFilter(gasFilter)
                .setCaching(500);
        return executeScanInEventWindow(scan, props.getHbase().getTableName(), props.getRowKeyMode(), startMs, endMs, limit);
    }

    /**
     * Combined threshold & anomaly alerts (returns both threshold breaches and sensor dropouts/anomalies).
     */
    public List<SensorReading> findThresholdAlerts(
            Double moistureBelow,
            Double tempAbove,
            Double gasAbove,
            long startMs,
            long endMs,
            int limit
    ) {
        FilterList filterList = new FilterList(FilterList.Operator.MUST_PASS_ONE);
        if (moistureBelow != null) {
            SingleColumnValueFilter f = new SingleColumnValueFilter(
                    CF_MEASUREMENTS, COL_SOIL_MOISTURE, CompareOperator.LESS, Bytes.toBytes(formatMetric6(moistureBelow)));
            f.setFilterIfMissing(true);
            filterList.addFilter(f);
        }
        if (tempAbove != null) {
            SingleColumnValueFilter f = new SingleColumnValueFilter(
                    CF_MEASUREMENTS, COL_TEMPERATURE, CompareOperator.GREATER, Bytes.toBytes(formatMetric6(tempAbove)));
            f.setFilterIfMissing(true);
            filterList.addFilter(f);
        }
        if (gasAbove != null) {
            SingleColumnValueFilter f = new SingleColumnValueFilter(
                    CF_MEASUREMENTS, COL_GAS_PPM, CompareOperator.GREATER, Bytes.toBytes(formatGas7(gasAbove)));
            f.setFilterIfMissing(true);
            filterList.addFilter(f);
        }

        // Always include flagged anomalies and sensor dropouts in alert scans
        SingleColumnValueFilter anomalyFilter = new SingleColumnValueFilter(
                CF_META, COL_ANOMALY_FLAG, CompareOperator.EQUAL, Bytes.toBytes("1"));
        anomalyFilter.setFilterIfMissing(true);
        SingleColumnValueFilter dropoutFilter = new SingleColumnValueFilter(
                CF_META, COL_SENSOR_DROPOUT, CompareOperator.EQUAL, Bytes.toBytes("true"));
        dropoutFilter.setFilterIfMissing(true);
        filterList.addFilter(anomalyFilter);
        filterList.addFilter(dropoutFilter);

        Scan scan = new Scan()
                .setFilter(filterList)
                .setCaching(500);
        return executeScanInEventWindow(scan, props.getHbase().getTableName(), props.getRowKeyMode(), startMs, endMs, limit);
    }

    private List<SensorReading> executeScanInEventWindow(
            Scan scan, String tableName, RowKeyMode mode, long startMs, long endMs, int limit) {
        List<SensorReading> matches = new ArrayList<>();
        int scanCap = Math.max(limit * 20, 5_000);
        try (Table table = getTable(tableName); ResultScanner scanner = table.getScanner(scan)) {
            for (Result r : scanner) {
                SensorReading reading = mapResult(r, mode);
                if (reading.timestampMs() >= startMs && reading.timestampMs() <= endMs) {
                    matches.add(reading);
                    if (matches.size() >= scanCap) {
                        break;
                    }
                }
            }
        } catch (IOException e) {
            throw new HBaseStorageException("HBase scan failed: " + e.getMessage(), e);
        }
        matches.sort((a, b) -> Long.compare(b.timestampMs(), a.timestampMs()));
        return matches.size() <= limit ? matches : matches.subList(0, limit);
    }

    private List<SensorReading> executeScan(Scan scan, String tableName, RowKeyMode mode) {
        List<SensorReading> results = new ArrayList<>();
        try (Table table = getTable(tableName); ResultScanner scanner = table.getScanner(scan)) {
            for (Result r : scanner) {
                results.add(mapResult(r, mode));
            }
        } catch (IOException e) {
            throw new HBaseStorageException("HBase scan failed: " + e.getMessage(), e);
        }
        return results;
    }

    private Table getTable(String tableName) throws IOException {
        Connection conn = hBaseConfig.getConnection();
        return conn.getTable(TableName.valueOf(tableName));
    }

    private SensorReading mapResult(Result r, RowKeyMode mode) {
        String rowKey = Bytes.toString(r.getRow());
        String sensorId = RowKeyUtil.extractSensorId(rowKey, mode);
        long timestampMs = RowKeyUtil.extractTimestampMs(rowKey);

        double temperature = parseDouble(r.getValue(CF_MEASUREMENTS, COL_TEMPERATURE));
        double humidity = parseDouble(r.getValue(CF_MEASUREMENTS, COL_HUMIDITY));
        double gasPpm = parseDouble(r.getValue(CF_MEASUREMENTS, COL_GAS_PPM));
        double soilMoisture = parseDouble(r.getValue(CF_MEASUREMENTS, COL_SOIL_MOISTURE));

        String vent = Bytes.toString(r.getValue(CF_META, COL_VENTILATION_STATUS));
        int anomalyFlag = parseInt(r.getValue(CF_META, COL_ANOMALY_FLAG));
        String zone = Bytes.toString(r.getValue(CF_META, COL_ZONE));
        boolean dropout = Boolean.parseBoolean(Bytes.toString(r.getValue(CF_META, COL_SENSOR_DROPOUT)));
        String source = Bytes.toString(r.getValue(CF_META, COL_SOURCE));

        return new SensorReading(sensorId, timestampMs, temperature, humidity, gasPpm,
                soilMoisture, vent, anomalyFlag, zone, dropout, source);
    }

    private static double parseDouble(byte[] bytes) {
        return bytes == null ? 0.0 : Double.parseDouble(Bytes.toString(bytes));
    }

    private static int parseInt(byte[] bytes) {
        return bytes == null ? 0 : Integer.parseInt(Bytes.toString(bytes));
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
