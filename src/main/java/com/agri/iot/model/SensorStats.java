package com.agri.iot.model;

/**
 * Aggregated metrics for a sensor within an hourly or daily time bucket.
 */
public record SensorStats(
        String sensorId,
        String bucket,
        long count,
        double avgSoilMoisture,
        double minSoilMoisture,
        double maxSoilMoisture,
        double avgTemperature,
        double minTemperature,
        double maxTemperature,
        double avgHumidity,
        double minHumidity,
        double maxHumidity
) {
}
