package com.agri.iot.service;

import com.agri.iot.config.AppProperties;
import com.agri.iot.config.HBaseConfig;
import com.agri.iot.model.RowKeyUtil.RowKeyMode;
import com.agri.iot.model.SensorReading;
import com.agri.iot.repository.SensorIngestionRepository;
import com.agri.iot.repository.SensorIngestionRepository.IngestionResult;
import com.agri.iot.repository.SensorQueryRepository;
import com.agri.iot.simulator.SensorSimulator;
import com.agri.iot.simulator.SensorSimulator.ReplaySummary;
import org.apache.hadoop.hbase.ClusterMetrics;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

/**
 * Phase 7: Rigorous Benchmarking Suite.
 *
 * <ul>
 *   <li>Truncates both tables ({@code preserveSplits=true}) before every run so table sizes are identical.</li>
 *   <li>Executes a JVM/HBase warm-up pass before timed runs.</li>
 *   <li>Repeats each case {@code repeats} times (default 5) and reports median, min, and max.</li>
 *   <li>Labels every row with {@code hbase_version} and {@code node_count}.</li>
 * </ul>
 */
@Service
public class BenchmarkService {

    private static final Logger log = LoggerFactory.getLogger(BenchmarkService.class);

    public record BenchmarkRow(
            String hbaseVersion,
            int nodeCount,
            String source,
            String variant,
            int sensorCount,
            int rowCount,
            int repeats,
            double writeThroughputPerSec,
            double writeThroughputMin,
            double writeThroughputMax,
            long writeElapsedMs,
            double pointReadP50Ms,
            double pointReadP50MinMs,
            double pointReadP50MaxMs,
            double pointReadP95Ms,
            double pointReadP99Ms,
            double rangeScanP50Ms,
            double rangeScanP50MinMs,
            double rangeScanP50MaxMs,
            double rangeScanP95Ms,
            double rangeScanP99Ms,
            String note
    ) {
    }

    private final SensorSimulator simulator;
    private final SensorIngestionRepository ingestionRepo;
    private final SensorQueryRepository queryRepo;
    private final HBaseConfig hBaseConfig;
    private final AppProperties props;

    public BenchmarkService(
            SensorSimulator simulator,
            SensorIngestionRepository ingestionRepo,
            SensorQueryRepository queryRepo,
            HBaseConfig hBaseConfig,
            AppProperties props
    ) {
        this.simulator = simulator;
        this.ingestionRepo = ingestionRepo;
        this.queryRepo = queryRepo;
        this.hBaseConfig = hBaseConfig;
        this.props = props;
    }

    public List<BenchmarkRow> runSuite(List<Integer> rowCounts, boolean compareUnsalted, int readSamples) throws IOException {
        return runSuite(rowCounts, compareUnsalted, readSamples, 5);
    }

    public List<BenchmarkRow> runSuite(
            List<Integer> rowCounts, boolean compareUnsalted, int readSamples, int repeats) throws IOException {
        List<Integer> counts = (rowCounts == null || rowCounts.isEmpty())
                ? props.getBenchmark().getDefaultRowCounts()
                : rowCounts;

        ClusterMetrics metrics = fetchClusterMetrics();
        String hbaseVersion = metrics.getHBaseVersion();
        int nodeCount = metrics.getLiveServerMetrics().size();
        String note = nodeCount <= 1
                ? "single RegionServer: salting cannot show hotspot relief"
                : "multi-node cluster";

        warmUp();

        List<BenchmarkRow> results = new ArrayList<>();

        Path csvPath = Path.of(props.getSimulator().getReplayCsvPath());
        if (Files.exists(csvPath)) {
            results.add(runRepeatedReplay(csvPath, readSamples, repeats, hbaseVersion, nodeCount, note));
        }

        int syntheticSensors = props.getBenchmark().getSyntheticSensorCount();
        for (int count : counts) {
            results.add(runRepeatedSynthetic(
                    "salted_16_regions", props.getHbase().getTableName(), RowKeyMode.SALTED,
                    syntheticSensors, count, readSamples, repeats, hbaseVersion, nodeCount, note));
            if (compareUnsalted) {
                results.add(runRepeatedSynthetic(
                        "unsalted_single_region", props.getHbase().getUnsaltedTableName(), RowKeyMode.UNSALTED,
                        syntheticSensors, count, readSamples, repeats, hbaseVersion, nodeCount, note));
            }
        }

        writeCsv(results);
        return results;
    }

    private ClusterMetrics fetchClusterMetrics() throws IOException {
        try (Admin admin = hBaseConfig.getConnection().getAdmin()) {
            return admin.getClusterMetrics();
        }
    }

    private void warmUp() throws IOException {
        log.info("Running benchmark warm-up (2,000 rows + 20 reads)...");
        String saltedTable = props.getHbase().getTableName();
        truncateBothTables();
        List<SensorReading> warmBatch = simulator.generateBatch(
                2000, 50, 5, System.currentTimeMillis() - 2_000_000L, 1000L, 0.05);
        ingestionRepo.ingestBatchToTable(warmBatch, saltedTable, RowKeyMode.SALTED);
        for (int i = 0; i < 20; i++) {
            queryRepo.findLatestBySensor("ESP32-S3-ZoneA-0001", saltedTable, RowKeyMode.SALTED);
        }
        truncateBothTables();
    }

    private void truncateBothTables() throws IOException {
        try (Admin admin = hBaseConfig.getConnection().getAdmin()) {
            for (String name : List.of(props.getHbase().getTableName(), props.getHbase().getUnsaltedTableName())) {
                TableName tn = TableName.valueOf(name);
                if (admin.tableExists(tn)) {
                    if (admin.isTableEnabled(tn)) {
                        admin.disableTable(tn);
                    }
                    admin.truncateTable(tn, true);
                }
            }
        }
    }

    private BenchmarkRow runRepeatedReplay(
            Path csvPath, int readSamples, int repeats, String hbaseVersion, int nodeCount, String note) throws IOException {
        List<BenchmarkRow> runs = new ArrayList<>(repeats);
        for (int r = 1; r <= repeats; r++) {
            truncateBothTables();
            log.info("Replay benchmark run {}/{}", r, repeats);
            runs.add(runSingleReplay(csvPath, readSamples, repeats, hbaseVersion, nodeCount, note));
        }
        return aggregateRuns(runs);
    }

    private BenchmarkRow runRepeatedSynthetic(
            String variant, String tableName, RowKeyMode mode, int sensors, int totalRows,
            int readSamples, int repeats, String hbaseVersion, int nodeCount, String note) throws IOException {
        List<BenchmarkRow> runs = new ArrayList<>(repeats);
        for (int r = 1; r <= repeats; r++) {
            truncateBothTables();
            log.info("Synthetic {} ({} rows) run {}/{}", variant, totalRows, r, repeats);
            runs.add(runSingleSynthetic(variant, tableName, mode, sensors, totalRows,
                    readSamples, repeats, hbaseVersion, nodeCount, note));
        }
        return aggregateRuns(runs);
    }

    private BenchmarkRow runSingleReplay(
            Path csvPath, int readSamples, int repeats, String hbaseVersion, int nodeCount, String note) throws IOException {
        String tableName = props.getHbase().getUnsaltedTableName();
        ReplaySummary summary = simulator.replayCsv(csvPath, "max", 2000,
                batch -> ingestionRepo.ingestBatchToTable(batch, tableName, RowKeyMode.UNSALTED));

        int totalRows = summary.totalReplayed();
        double writesPerSec = round2((totalRows * 1000.0) / Math.max(1, summary.elapsedMs()));

        List<String> realSensors = List.of("ESP32-S3-ZoneA", "ESP32-S3-ZoneB", "ESP32-S3-ZoneC");
        double[] pointLatencies = new double[readSamples];
        double[] rangeLatencies = new double[readSamples];
        long windowEnd = System.currentTimeMillis();

        for (int i = 0; i < readSamples; i++) {
            String sensorId = realSensors.get(i % realSensors.size());
            long t0 = System.nanoTime();
            queryRepo.findLatestBySensor(sensorId, tableName, RowKeyMode.UNSALTED);
            pointLatencies[i] = (System.nanoTime() - t0) / 1_000_000.0;

            long t1 = System.nanoTime();
            queryRepo.findBySensorAndTimeRange(sensorId, 0L, windowEnd, 500, tableName, RowKeyMode.UNSALTED);
            rangeLatencies[i] = (System.nanoTime() - t1) / 1_000_000.0;
        }

        Arrays.sort(pointLatencies);
        Arrays.sort(rangeLatencies);

        double p50 = percentile(pointLatencies, 50);
        double r50 = percentile(rangeLatencies, 50);

        return new BenchmarkRow(
                hbaseVersion, nodeCount, "replay", "unsalted_real_3_sensors", 3, totalRows, repeats,
                writesPerSec, writesPerSec, writesPerSec, summary.elapsedMs(),
                p50, p50, p50, percentile(pointLatencies, 95), percentile(pointLatencies, 99),
                r50, r50, r50, percentile(rangeLatencies, 95), percentile(rangeLatencies, 99),
                note
        );
    }

    private BenchmarkRow runSingleSynthetic(
            String variant, String tableName, RowKeyMode mode, int sensors, int totalRows,
            int readSamples, int repeats, String hbaseVersion, int nodeCount, String note) {
        int zones = props.getSimulator().getFieldCount();
        int chunkSize = 25_000;

        long baseTs = System.currentTimeMillis() - (totalRows * 1000L);
        long totalWriteMs = 0;
        int remaining = totalRows;
        long cursorTs = baseTs;

        while (remaining > 0) {
            int batchCount = Math.min(chunkSize, remaining);
            List<SensorReading> batch = simulator.generateBatch(
                    batchCount, sensors, zones, cursorTs, 1000L, props.getSimulator().getAnomalyProbability());
            IngestionResult res = ingestionRepo.ingestBatchToTable(batch, tableName, mode);
            totalWriteMs += res.elapsedMs();
            cursorTs += batchCount * 1000L;
            remaining -= batchCount;
        }

        double writesPerSec = round2((totalRows * 1000.0) / Math.max(1, totalWriteMs));
        double[] pointLatencies = new double[readSamples];
        double[] rangeLatencies = new double[readSamples];
        long windowEnd = cursorTs;
        long windowStart = Math.max(baseTs, cursorTs - 3600_000L);

        for (int i = 0; i < readSamples; i++) {
            int sensorIdx = (i % sensors) + 1;
            int zoneIdx = ((sensorIdx - 1) % zones) + 1;
            String zone = "Zone" + (char) ('A' + (zoneIdx - 1) % 26);
            String sensorId = String.format("ESP32-S3-%s-%04d", zone, sensorIdx);

            long t0 = System.nanoTime();
            queryRepo.findLatestBySensor(sensorId, tableName, mode);
            pointLatencies[i] = (System.nanoTime() - t0) / 1_000_000.0;

            long t1 = System.nanoTime();
            queryRepo.findBySensorAndTimeRange(sensorId, windowStart, windowEnd, 500, tableName, mode);
            rangeLatencies[i] = (System.nanoTime() - t1) / 1_000_000.0;
        }

        Arrays.sort(pointLatencies);
        Arrays.sort(rangeLatencies);

        double p50 = percentile(pointLatencies, 50);
        double r50 = percentile(rangeLatencies, 50);

        return new BenchmarkRow(
                hbaseVersion, nodeCount, "synthetic", variant, sensors, totalRows, repeats,
                writesPerSec, writesPerSec, writesPerSec, totalWriteMs,
                p50, p50, p50, percentile(pointLatencies, 95), percentile(pointLatencies, 99),
                r50, r50, r50, percentile(rangeLatencies, 95), percentile(rangeLatencies, 99),
                note
        );
    }

    private static BenchmarkRow aggregateRuns(List<BenchmarkRow> runs) {
        BenchmarkRow ref = runs.get(0);
        int n = runs.size();
        int mid = n / 2;

        double[] tput = runs.stream().mapToDouble(BenchmarkRow::writeThroughputPerSec).sorted().toArray();
        long[] elapsed = runs.stream().mapToLong(BenchmarkRow::writeElapsedMs).sorted().toArray();
        double[] p50 = runs.stream().mapToDouble(BenchmarkRow::pointReadP50Ms).sorted().toArray();
        double[] p95 = runs.stream().mapToDouble(BenchmarkRow::pointReadP95Ms).sorted().toArray();
        double[] p99 = runs.stream().mapToDouble(BenchmarkRow::pointReadP99Ms).sorted().toArray();
        double[] r50 = runs.stream().mapToDouble(BenchmarkRow::rangeScanP50Ms).sorted().toArray();
        double[] r95 = runs.stream().mapToDouble(BenchmarkRow::rangeScanP95Ms).sorted().toArray();
        double[] r99 = runs.stream().mapToDouble(BenchmarkRow::rangeScanP99Ms).sorted().toArray();

        return new BenchmarkRow(
                ref.hbaseVersion(), ref.nodeCount(), ref.source(), ref.variant(),
                ref.sensorCount(), ref.rowCount(), n,
                tput[mid], tput[0], tput[n - 1], elapsed[mid],
                p50[mid], p50[0], p50[n - 1], p95[mid], p99[mid],
                r50[mid], r50[0], r50[n - 1], r95[mid], r99[mid],
                ref.note()
        );
    }

    private void writeCsv(List<BenchmarkRow> rows) throws IOException {
        Path dir = Path.of(props.getBenchmark().getOutputDir());
        Files.createDirectories(dir);
        Path csvPath = dir.resolve("benchmark_results.csv");

        try (BufferedWriter writer = Files.newBufferedWriter(csvPath)) {
            writer.write("hbase_version,node_count,source,variant,sensor_count,row_count,repeats,"
                    + "write_throughput_per_sec,write_throughput_min,write_throughput_max,write_elapsed_ms,"
                    + "point_read_p50_ms,point_read_p50_min_ms,point_read_p50_max_ms,point_read_p95_ms,point_read_p99_ms,"
                    + "range_scan_p50_ms,range_scan_p50_min_ms,range_scan_p50_max_ms,range_scan_p95_ms,range_scan_p99_ms,note\n");
            for (BenchmarkRow r : rows) {
                writer.write(String.format(Locale.US,
                        "%s,%d,%s,%s,%d,%d,%d,%.2f,%.2f,%.2f,%d,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,\"%s\"%n",
                        r.hbaseVersion(), r.nodeCount(), r.source(), r.variant(),
                        r.sensorCount(), r.rowCount(), r.repeats(),
                        r.writeThroughputPerSec(), r.writeThroughputMin(), r.writeThroughputMax(), r.writeElapsedMs(),
                        r.pointReadP50Ms(), r.pointReadP50MinMs(), r.pointReadP50MaxMs(), r.pointReadP95Ms(), r.pointReadP99Ms(),
                        r.rangeScanP50Ms(), r.rangeScanP50MinMs(), r.rangeScanP50MaxMs(), r.rangeScanP95Ms(), r.rangeScanP99Ms(),
                        r.note()));
            }
        }
        log.info("Benchmark CSV written to {}", csvPath.toAbsolutePath());
    }

    private static double percentile(double[] sorted, int p) {
        if (sorted.length == 0) {
            return 0.0;
        }
        int idx = (int) Math.ceil((p / 100.0) * sorted.length) - 1;
        idx = Math.max(0, Math.min(idx, sorted.length - 1));
        return Math.round(sorted[idx] * 1000.0) / 1000.0;
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
