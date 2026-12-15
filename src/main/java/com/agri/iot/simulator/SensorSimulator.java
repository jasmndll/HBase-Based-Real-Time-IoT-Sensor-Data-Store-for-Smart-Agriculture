package com.agri.iot.simulator;

import com.agri.iot.model.SensorReading;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Phase 3: Realistic IoT Smart Agriculture Sensor Simulator.
 *
 * <p>Simulates N sensors distributed across M agricultural fields with:
 * <ul>
 *   <li>Diurnal temperature cycle (cooler at dawn, warmer in early afternoon)</li>
 *   <li>Inverse relative humidity cycle</li>
 *   <li>Slowly drying soil moisture per sensor with periodic irrigation replenishment</li>
 *   <li>Configurable anomaly probability (drought drops or heat spikes)</li>
 * </ul>
 */
@Component
public class SensorSimulator {

    private final Map<String, Double> moistureState = new ConcurrentHashMap<>();
    private final Map<String, Double> batteryState = new ConcurrentHashMap<>();

    /**
     * Generates a single batch of {@code count} readings across {@code sensorCount} sensors and {@code fieldCount} fields.
     */
    public List<SensorReading> generateBatch(
            int count,
            int sensorCount,
            int fieldCount,
            long startTimestampMs,
            long stepMs,
            double anomalyProbability
    ) {
        List<SensorReading> batch = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            int sensorIdx = (i % sensorCount) + 1;
            String sensorId = String.format("S%04d", sensorIdx);
            int fieldIdx = ((sensorIdx - 1) % fieldCount) + 1;
            String fieldId = String.format("F%02d", fieldIdx);
            String location = String.format("Zone-%s-Row-%02d", (char) ('A' + (fieldIdx - 1) % 26), (sensorIdx % 10) + 1);
            long ts = startTimestampMs + (i * stepMs);

            batch.add(nextReading(sensorId, fieldId, location, ts, anomalyProbability));
        }
        return batch;
    }

    /**
     * Generates the next realistic reading for a specific sensor at {@code timestampMs}.
     */
    public SensorReading nextReading(
            String sensorId,
            String fieldId,
            String location,
            long timestampMs,
            double anomalyProbability
    ) {
        Random rnd = ThreadLocalRandom.current();

        // Hour of day in [0, 24) for diurnal cycle
        ZonedDateTime zdt = Instant.ofEpochMilli(timestampMs).atZone(ZoneOffset.UTC);
        double hourOfDay = zdt.getHour() + zdt.getMinute() / 60.0;

        // Temperature peaks around 14:00 (26.5 +/- 8.5 C)
        double tempCycle = 26.5 + 8.5 * Math.sin((hourOfDay - 8.0) * Math.PI / 12.0);
        double temperature = clamp(tempCycle + rnd.nextGaussian() * 0.8, 5.0, 50.0);

        // Humidity is inversely related to temperature (62 -/+ 20 %)
        double humidityCycle = 62.0 - 20.0 * Math.sin((hourOfDay - 8.0) * Math.PI / 12.0);
        double humidity = clamp(humidityCycle + rnd.nextGaussian() * 2.5, 15.0, 98.0);

        // Soil moisture slowly dries, then recovers via irrigation when below 20%
        double currentMoisture = moistureState.computeIfAbsent(sensorId, k -> 35.0 + rnd.nextDouble() * 25.0);
        double nextMoisture = currentMoisture - (0.03 + rnd.nextDouble() * 0.05);
        if (nextMoisture < 18.0 && rnd.nextDouble() < 0.25) {
            // Simulated irrigation event
            nextMoisture = 55.0 + rnd.nextDouble() * 10.0;
        }

        // Occasional realistic anomaly (sudden dry spell or heat spike)
        if (rnd.nextDouble() < anomalyProbability) {
            if (rnd.nextBoolean()) {
                nextMoisture = 8.0 + rnd.nextDouble() * 6.0; // Drought alert trigger
            } else {
                temperature = clamp(temperature + 12.0, 38.0, 52.0); // Heat spike
            }
        }
        nextMoisture = clamp(nextMoisture, 5.0, 90.0);
        moistureState.put(sensorId, nextMoisture);

        double battery = batteryState.compute(sensorId, (k, v) -> {
            double b = (v == null) ? (85.0 + rnd.nextDouble() * 15.0) : (v - 0.001);
            return b < 10.0 ? 100.0 : b;
        });

        return new SensorReading(
                sensorId,
                timestampMs,
                round2(nextMoisture),
                round2(temperature),
                round2(humidity),
                fieldId,
                location,
                round2(battery)
        );
    }

    private static double clamp(double value, double min, double max) {
        return Math.max(min, Math.min(max, value));
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
