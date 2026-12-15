package com.agri.iot.model;

/**
 * Domain model representing a single IoT agricultural sensor reading.
 */
public record SensorReading(
        String sensorId,
        long timestampMs,
        double soilMoisture,
        double temperature,
        double humidity,
        String fieldId,
        String location,
        double battery
) {
}
