package com.agri.iot.repository;

import com.agri.iot.config.AppProperties;
import com.agri.iot.config.HBaseConfig;
import com.agri.iot.exception.HBaseStorageException;
import com.agri.iot.model.RowKeyUtil;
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
 * Phase 5: HBase Query Layer.
 *
 * <p>Performance characteristics by row key ({@code <salt>_<sensorId>_<reversedTimestamp>}):
 * <ul>
 *   <li><b>FAST (O(1) / sequential prefix scan):</b> Latest reading for a sensor, time-range scan for a sensor,
 *       and per-sensor aggregations (hour/day) because the deterministic salt + sensorId prefix targets a single region.</li>
 *   <li><b>SLOWER (multi-region scan with server-side filters):</b> Field-wide queries and global threshold alerts,
 *       because {@code field_id} and metric values are not part of the row key. Server-side
 *       {@link SingleColumnValueFilter}s push predicate evaluation to RegionServers to minimize network transfer.</li>
 * </ul>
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

    /**
     * 1. Latest reading for a sensor (O(1) prefix scan with limit=1 because timestamps are reversed).
     */
    public Optional<SensorReading> findLatestBySensor(String sensorId) {
        String prefix = RowKeyUtil.buildSensorPrefix(sensorId, props.getHbase().getSaltBuckets());
        Scan scan = new Scan()
                .setStartRow(Bytes.toBytes(prefix))
                .setStopRow(Bytes.toBytes(prefix + "\uffff"))
                .setCaching(1)
                .setLimit(1);

        try (Table table = getTable()) {
            try (ResultScanner scanner = table.getScanner(scan)) {
                Result r = scanner.next();
                return r == null ? Optional.empty() : Optional.of(mapResult(r));
            }
        } catch (IOException e) {
            throw new HBaseStorageException("Failed to fetch latest reading for " + sensorId, e);
        }
    }

    /**
     * 2. Readings for a sensor in a time range [startMs, endMs] (fast sequential range scan).
     */
    public List<SensorReading> findBySensorAndTimeRange(String sensorId, long startMs, long endMs, int limit) {
        int buckets = props.getHbase().getSaltBuckets();
        // Reversed timestamp: larger epochMs -> smaller row key
        String startRow = RowKeyUtil.buildSaltedRowKey(sensorId, endMs, buckets);
        String stopRow = RowKeyUtil.buildSaltedRowKey(sensorId, startMs, buckets) + "\uffff";

        Scan scan = new Scan()
                .withStartRow(Bytes.toBytes(startRow))
                .withStopRow(Bytes.toBytes(stopRow))
                .setCaching(Math.min(limit, 500))
                .setLimit(limit);

        return executeScan(scan);
    }

    /**
     * 3. All sensors in a field over a time window (multi-region scan + server-side SingleColumnValueFilter).
     */
    public List<SensorReading> findByFieldAndTimeWindow(String fieldId, long startMs, long endMs, int limit) {
        SingleColumnValueFilter fieldFilter = new SingleColumnValueFilter(
                CF_META, COL_FIELD_ID, CompareOperator.EQUAL, Bytes.toBytes(fieldId));
        fieldFilter.setFilterIfMissing(true);

        Scan scan = new Scan()
                .setFilter(fieldFilter)
                .setCaching(500)
                .setLimit(limit);
        try {
            scan.setTimeRange(startMs, endMs + 1);
        } catch (IOException e) {
            throw new IllegalArgumentException("Invalid time range: " + startMs + " .. " + endMs, e);
        }
        return executeScan(scan);
    }

    /**
     * 4. Aggregations: avg, min, max per sensor per HOUR or DAY.
     */
    public List<SensorStats> aggregateBySensor(String sensorId, long startMs, long endMs, Granularity granularity) {
        List<SensorReading> readings = findBySensorAndTimeRange(sensorId, startMs, endMs, 50_000);
        Map<String, List<SensorReading>> grouped = new LinkedHashMap<>();

        DateTimeFormatter fmt = (granularity == Granularity.HOUR) ? HOUR_FMT : DAY_FMT;
        for (SensorReading r : readings) {
            ZonedDateTime zdt = Instant.ofEpochMilli(r.timestampMs()).atZone(ZoneOffset.UTC);
            String bucket = zdt.format(fmt);
            grouped.computeIfAbsent(bucket, k -> new ArrayList<>()).add(r);
        }

        List<SensorStats> stats = new ArrayList<>(grouped.size());
        for (Map.Entry<String, List<SensorReading>> entry : grouped.entrySet()) {
            List<SensorReading> list = entry.getValue();
            DoubleSummaryStatistics mStats = list.stream().mapToDouble(SensorReading::soilMoisture).summaryStatistics();
            DoubleSummaryStatistics tStats = list.stream().mapToDouble(SensorReading::temperature).summaryStatistics();
            DoubleSummaryStatistics hStats = list.stream().mapToDouble(SensorReading::humidity).summaryStatistics();

            stats.add(new SensorStats(
                    sensorId,
                    entry.getKey(),
                    list.size(),
                    round2(mStats.getAverage()), round2(mStats.getMin()), round2(mStats.getMax()),
                    round2(tStats.getAverage()), round2(tStats.getMin()), round2(tStats.getMax()),
                    round2(hStats.getAverage()), round2(hStats.getMin()), round2(hStats.getMax())
            ));
        }
        return stats;
    }

    /**
     * 5. Threshold alerts (e.g. soil moisture below X or temperature above Y) using server-side HBase scan filters.
     */
    public List<SensorReading> findThresholdAlerts(
            Double moistureBelow,
            Double tempAbove,
            long startMs,
            long endMs,
            int limit
    ) {
        FilterList filterList = new FilterList(FilterList.Operator.MUST_PASS_ONE);
        if (moistureBelow != null) {
            SingleColumnValueFilter moistureFilter = new SingleColumnValueFilter(
                    CF_MEASUREMENTS,
                    COL_SOIL_MOISTURE,
                    CompareOperator.LESS,
                    Bytes.toBytes(formatMetric(moistureBelow)));
            moistureFilter.setFilterIfMissing(true);
            filterList.addFilter(moistureFilter);
        }
        if (tempAbove != null) {
            SingleColumnValueFilter tempFilter = new SingleColumnValueFilter(
                    CF_MEASUREMENTS,
                    COL_TEMPERATURE,
                    CompareOperator.GREATER,
                    Bytes.toBytes(formatMetric(tempAbove)));
            tempFilter.setFilterIfMissing(true);
            filterList.addFilter(tempFilter);
        }

        Scan scan = new Scan()
                .setCaching(500)
                .setLimit(limit);
        if (!filterList.getFilters().isEmpty()) {
            scan.setFilter(filterList);
        }
        try {
            scan.setTimeRange(startMs, endMs + 1);
        } catch (IOException e) {
            throw new IllegalArgumentException("Invalid time range: " + startMs + " .. " + endMs, e);
        }
        return executeScan(scan);
    }

    private List<SensorReading> executeScan(Scan scan) {
        List<SensorReading> results = new ArrayList<>();
        try (Table table = getTable(); ResultScanner scanner = table.getScanner(scan)) {
            for (Result r : scanner) {
                results.add(mapResult(r));
            }
        } catch (IOException e) {
            throw new HBaseStorageException("HBase scan failed: " + e.getMessage(), e);
        }
        return results;
    }

    private Table getTable() throws IOException {
        Connection conn = hBaseConfig.getConnection();
        return conn.getTable(TableName.valueOf(props.getHbase().getTableName()));
    }

    private SensorReading mapResult(Result r) {
        String rowKey = Bytes.toString(r.getRow());
        String sensorId = RowKeyUtil.extractSensorId(rowKey);
        long timestampMs = RowKeyUtil.extractTimestampMs(rowKey);

        double moisture = parseDouble(r.getValue(CF_MEASUREMENTS, COL_SOIL_MOISTURE));
        double temperature = parseDouble(r.getValue(CF_MEASUREMENTS, COL_TEMPERATURE));
        double humidity = parseDouble(r.getValue(CF_MEASUREMENTS, COL_HUMIDITY));
        String fieldId = Bytes.toString(r.getValue(CF_META, COL_FIELD_ID));
        String location = Bytes.toString(r.getValue(CF_META, COL_LOCATION));
        double battery = parseDouble(r.getValue(CF_META, COL_BATTERY));

        return new SensorReading(sensorId, timestampMs, moisture, temperature, humidity, fieldId, location, battery);
    }

    private static double parseDouble(byte[] bytes) {
        if (bytes == null) {
            return 0.0;
        }
        return Double.parseDouble(Bytes.toString(bytes));
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
