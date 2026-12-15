package com.agri.iot.service;

import com.agri.iot.config.AppProperties;
import com.agri.iot.model.SensorReading;
import com.agri.iot.repository.SensorIngestionRepository;
import com.agri.iot.repository.SensorIngestionRepository.IngestionResult;
import com.agri.iot.repository.SensorQueryRepository;
import com.agri.iot.simulator.SensorSimulator;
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
 * Phase 7: Benchmarking Suite.
 *
 * <p>Measures write throughput, point-read latency (p50/p95/p99), and range-scan latency
 * across dataset sizes (e.g. 10k, 100k, 1M rows), comparing salted vs. unsalted row keys,
 * and writes results to CSV for plotting.
 */
@Service
public class BenchmarkService {

    private static final Logger log = LoggerFactory.getLogger(BenchmarkService.class);

    public record BenchmarkRow(
            String variant,
            int rowCount,
            double writeThroughputPerSec,
            long writeElapsedMs,
            double pointReadP50Ms,
            double pointReadP95Ms,
            double pointReadP99Ms,
            double rangeScanP50Ms,
            double rangeScanP95Ms,
            double rangeScanP99Ms
    ) {
    }

    private final SensorSimulator simulator;
    private final SensorIngestionRepository ingestionRepo;
    private final SensorQueryRepository queryRepo;
    private final AppProperties props;

    public BenchmarkService(
            SensorSimulator simulator,
            SensorIngestionRepository ingestionRepo,
            SensorQueryRepository queryRepo,
            AppProperties props
    ) {
        this.simulator = simulator;
        this.ingestionRepo = ingestionRepo;
        this.queryRepo = queryRepo;
        this.props = props;
    }

    public List<BenchmarkRow> runSuite(List<Integer> rowCounts, boolean compareUnsalted, int readSamples) throws IOException {
        List<Integer> counts = (rowCounts == null || rowCounts.isEmpty())
                ? props.getBenchmark().getDefaultRowCounts()
                : rowCounts;

        List<BenchmarkRow> results = new ArrayList<>();
        for (int count : counts) {
            results.add(runSingle("salted_16_regions", props.getHbase().getTableName(), true, count, readSamples));
            if (compareUnsalted) {
                results.add(runSingle("unsalted_single_region", props.getHbase().getUnsaltedTableName(), false, count, readSamples));
            }
        }

        writeCsv(results);
        return results;
    }

    private BenchmarkRow runSingle(String variant, String tableName, boolean salted, int totalRows, int readSamples) {
        int sensors = props.getSimulator().getSensorCount();
        int fields = props.getSimulator().getFieldCount();
        int chunkSize = Math.max(1000, props.getBenchmark().getBatchSize() * 10);

        long baseTs = System.currentTimeMillis() - (totalRows * 1000L);
        long totalWriteMs = 0;
        int remaining = totalRows;
        long cursorTs = baseTs;

        log.info("Starting {} write benchmark: {} rows -> table '{}'", variant, totalRows, tableName);
        while (remaining > 0) {
            int batchCount = Math.min(chunkSize, remaining);
            List<SensorReading> batch = simulator.generateBatch(
                    batchCount, sensors, fields, cursorTs, 1000L, props.getSimulator().getAnomalyProbability());
            IngestionResult res = ingestionRepo.ingestBatchToTable(batch, tableName, salted);
            totalWriteMs += res.elapsedMs();
            cursorTs += batchCount * 1000L;
            remaining -= batchCount;
        }

        double writesPerSec = (totalRows * 1000.0) / Math.max(1, totalWriteMs);

        // Measure point-read and range-scan latencies on the primary salted table
        double[] pointLatencies = new double[readSamples];
        double[] rangeLatencies = new double[readSamples];

        long windowEnd = cursorTs;
        long windowStart = Math.max(baseTs, cursorTs - 3600_000L);

        for (int i = 0; i < readSamples; i++) {
            String sensorId = String.format("S%04d", (i % sensors) + 1);

            long t0 = System.nanoTime();
            queryRepo.findLatestBySensor(sensorId);
            pointLatencies[i] = (System.nanoTime() - t0) / 1_000_000.0;

            long t1 = System.nanoTime();
            queryRepo.findBySensorAndTimeRange(sensorId, windowStart, windowEnd, 500);
            rangeLatencies[i] = (System.nanoTime() - t1) / 1_000_000.0;
        }

        Arrays.sort(pointLatencies);
        Arrays.sort(rangeLatencies);

        return new BenchmarkRow(
                variant,
                totalRows,
                round2(writesPerSec),
                totalWriteMs,
                percentile(pointLatencies, 50),
                percentile(pointLatencies, 95),
                percentile(pointLatencies, 99),
                percentile(rangeLatencies, 50),
                percentile(rangeLatencies, 95),
                percentile(rangeLatencies, 99)
        );
    }

    private void writeCsv(List<BenchmarkRow> rows) throws IOException {
        Path dir = Path.of(props.getBenchmark().getOutputDir());
        Files.createDirectories(dir);
        Path csvPath = dir.resolve("benchmark_results.csv");

        try (BufferedWriter writer = Files.newBufferedWriter(csvPath)) {
            writer.write("variant,row_count,write_throughput_per_sec,write_elapsed_ms,"
                    + "point_read_p50_ms,point_read_p95_ms,point_read_p99_ms,"
                    + "range_scan_p50_ms,range_scan_p95_ms,range_scan_p99_ms\n");
            for (BenchmarkRow r : rows) {
                writer.write(String.format(Locale.US,
                        "%s,%d,%.2f,%d,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f%n",
                        r.variant(), r.rowCount(), r.writeThroughputPerSec(), r.writeElapsedMs(),
                        r.pointReadP50Ms(), r.pointReadP95Ms(), r.pointReadP99Ms(),
                        r.rangeScanP50Ms(), r.rangeScanP95Ms(), r.rangeScanP99Ms()));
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
