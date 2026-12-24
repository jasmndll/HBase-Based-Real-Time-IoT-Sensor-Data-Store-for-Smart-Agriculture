package com.agri.iot.simulator;

import com.agri.iot.dataset.PoultryCsvLoader;
import com.agri.iot.dataset.PoultryCsvLoader.LoadResult;
import com.agri.iot.dataset.PoultryCsvLoader.ValidationReport;
import com.agri.iot.dataset.PoultryCsvRecord;
import com.agri.iot.model.SensorReading;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.file.Path;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Consumer;

/**
 * Phase 3: IoT Sensor Simulator supporting both:
 * <ul>
 *   <li><b>Synthetic mode ({@code source=synthetic}):</b> generates N sensors across M zones for 10k/100k/1M scale benchmarks.</li>
 *   <li><b>Replay mode ({@code source=replay}):</b> streams {@code smart_poultry_iot_sensor_data.csv} in timestamp order
 *       at configurable speed ({@code 1x}, {@code 10x}, {@code 100x}, {@code max}) with a clearly flagged simulated
 *       {@code soil_moisture} column.</li>
 * </ul>
 */
@Component
public class SensorSimulator {

    private static final Logger log = LoggerFactory.getLogger(SensorSimulator.class);

    private final PoultryCsvLoader csvLoader;
    private final Map<String, Double> moistureState = new ConcurrentHashMap<>();

    public SensorSimulator(PoultryCsvLoader csvLoader) {
        this.csvLoader = csvLoader;
    }

    public record ReplaySummary(
            ValidationReport validationReport,
            String speed,
            int totalReplayed,
            long elapsedMs
    ) {
    }

    /**
     * Replays {@code csvPath} in timestamp order into {@code batchConsumer} at the given speed
     * ({@code 1x}, {@code 10x}, {@code 100x}, or {@code max}).
     */
    public ReplaySummary replayCsv(
            Path csvPath,
            String speed,
            int batchSize,
            Consumer<List<SensorReading>> batchConsumer
    ) throws IOException {
        LoadResult loaded = csvLoader.load(csvPath);
        ValidationReport report = loaded.report();

        // Mandatory pre-ingestion validation report
        log.info("=== Pre-Ingestion CSV Validation Report ===");
        log.info("Total rows     : {}", report.totalDataRows());
        log.info("Dropout count  : {}", report.dropoutRows());
        log.info("Anomaly count  : {}", report.anomalyRows());
        log.info("Per-sensor rows: {}", report.sensorCounts());

        double multiplier = parseSpeedMultiplier(speed);
        List<PoultryCsvRecord> rows = loaded.records();

        long startWallMs = System.currentTimeMillis();
        List<SensorReading> buffer = new ArrayList<>(batchSize);
        long prevTsMs = -1;

        for (PoultryCsvRecord rec : rows) {
            if (multiplier > 0 && prevTsMs >= 0) {
                long deltaMs = Math.max(0, rec.timestampMs() - prevTsMs);
                long sleepMs = Math.round(deltaMs / multiplier);
                if (sleepMs > 0) {
                    try {
                        Thread.sleep(Math.min(sleepMs, 5_000L));
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        break;
                    }
                }
            }
            prevTsMs = rec.timestampMs();

            double simulatedMoisture = simulateSoilMoisture(
                    rec.sensorId(), rec.timestampMs(), rec.humidityPercent(), rec.sensorDropout());
            buffer.add(new SensorReading(
                    rec.sensorId(),
                    rec.timestampMs(),
                    rec.temperatureC(),
                    rec.humidityPercent(),
                    rec.mq2GasPpm(),
                    simulatedMoisture,
                    rec.ventilationStatus(),
                    rec.anomalyFlag(),
                    rec.zone(),
                    rec.sensorDropout(),
                    "replay"
            ));

            if (buffer.size() >= batchSize) {
                batchConsumer.accept(buffer);
                buffer = new ArrayList<>(batchSize);
            }
        }

        if (!buffer.isEmpty()) {
            batchConsumer.accept(buffer);
        }

        long elapsedMs = Math.max(1, System.currentTimeMillis() - startWallMs);
        return new ReplaySummary(report, speed, rows.size(), elapsedMs);
    }

    /**
     * Generates a synthetic batch of {@code count} readings across {@code sensorCount} sensors
     * ({@code source=synthetic}) for scale benchmarks.
     */
    public List<SensorReading> generateBatch(
            int count,
            int sensorCount,
            int zoneCount,
            long startTimestampMs,
            long stepMs,
            double anomalyProbability
    ) {
        List<SensorReading> batch = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            int sensorIdx = (i % sensorCount) + 1;
            int zoneIdx = ((sensorIdx - 1) % zoneCount) + 1;
            String zone = "Zone" + (char) ('A' + (zoneIdx - 1) % 26);
            String sensorId = String.format("ESP32-S3-%s-%04d", zone, sensorIdx);
            long ts = startTimestampMs + (i * stepMs);

            batch.add(nextSyntheticReading(sensorId, zone, ts, anomalyProbability));
        }
        return batch;
    }

    private SensorReading nextSyntheticReading(String sensorId, String zone, long timestampMs, double anomalyProbability) {
        Random rnd = ThreadLocalRandom.current();
        ZonedDateTime zdt = Instant.ofEpochMilli(timestampMs).atZone(ZoneOffset.UTC);
        double hourOfDay = zdt.getHour() + zdt.getMinute() / 60.0;

        double temp = clamp(26.5 + 8.5 * Math.sin((hourOfDay - 8.0) * Math.PI / 12.0) + rnd.nextGaussian() * 0.8, 5.0, 50.0);
        double hum = clamp(62.0 - 20.0 * Math.sin((hourOfDay - 8.0) * Math.PI / 12.0) + rnd.nextGaussian() * 2.5, 15.0, 98.0);
        double gasPpm = clamp(150.0 + rnd.nextGaussian() * 25.0, 50.0, 350.0);
        String vent = (temp > 28.0 || gasPpm > 220.0) ? "ON" : "OFF";
        int anomaly = 0;
        boolean dropout = false;

        if (rnd.nextDouble() < anomalyProbability) {
            anomaly = 1;
            if (rnd.nextDouble() < 0.30) {
                temp = 0.0;
                hum = 0.0;
                dropout = true;
            } else {
                gasPpm = clamp(500.0 + rnd.nextDouble() * 800.0, 450.0, 1500.0);
            }
        }

        double soilMoisture = simulateSoilMoisture(sensorId, timestampMs, hum, dropout);
        return new SensorReading(
                sensorId,
                timestampMs,
                round2(temp),
                round2(hum),
                round2(gasPpm),
                soilMoisture,
                vent,
                anomaly,
                zone,
                dropout,
                "synthetic"
        );
    }

    /**
     * Generates a deterministic simulated {@code soil_moisture} value as a pure function of
     * {@code (sensorId, timestampMs, humidityPercent, dropout)}:
     * slow 72-hour drying/irrigation cycle + loose humidity correlation + deterministic micro-noise.
     * Replaying the same CSV twice produces identical {@code soil_moisture} values for every row.
     */
    public static double simulateSoilMoisture(
            String sensorId, long timestampMs, double humidityPercent, boolean dropout) {
        int sensorHash = sensorId.hashCode() & Integer.MAX_VALUE;
        double base = 52.0 + (sensorHash % 12); // 52..63% after irrigation

        // 72-hour drying cycle: slowly dries ~0.35%/hour then resets (simulated irrigation)
        double hoursInCycle = ((timestampMs / 3_600_000.0) + (sensorHash % 24)) % 72.0;
        double drying = hoursInCycle * 0.35;

        double humidityCorr = dropout ? 0.0 : (humidityPercent - 60.0) * 0.08;

        long rowSeed = (sensorId + ":" + timestampMs).hashCode();
        double microNoise = ((rowSeed & 0xFF) / 255.0 - 0.5) * 0.6;

        return round2(clamp(base - drying + humidityCorr + microNoise, 10.0, 85.0));
    }

    private static double parseSpeedMultiplier(String speed) {
        if (speed == null || "max".equalsIgnoreCase(speed.trim())) {
            return 0.0;
        }
        String cleaned = speed.trim().toLowerCase().replace("x", "");
        double val = Double.parseDouble(cleaned);
        if (val <= 0) {
            return 0.0;
        }
        return val;
    }

    private static double clamp(double value, double min, double max) {
        return Math.max(min, Math.min(max, value));
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
