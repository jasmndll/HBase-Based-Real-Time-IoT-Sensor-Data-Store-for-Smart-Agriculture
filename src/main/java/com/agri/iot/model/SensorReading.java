package com.agri.iot.model;

/**
 * Domain model representing a single IoT sensor reading stored in HBase.
 *
 * <p>Supports both {@code source=replay} (real smart poultry CSV + simulated {@code soilMoisture})
 * and {@code source=synthetic} (synthetic scale-benchmark generator).
 */
public record SensorReading(
        String sensorId,
        long timestampMs,
        double temperature,
        double humidity,
        double gasPpm,
        double soilMoisture,
        String ventilationStatus,
        int anomalyFlag,
        String zone,
        boolean sensorDropout,
        String source
) {
}
