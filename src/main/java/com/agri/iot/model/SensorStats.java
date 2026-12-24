package com.agri.iot.model;

/**
 * Aggregated metrics for a sensor within an hourly or daily time bucket.
 * Sensor dropout rows ({@code sensorDropout == true}) are excluded from averages/min/max.
 */
public record SensorStats(
        String sensorId,
        String bucket,
        long validCount,
        long excludedDropoutCount,
        double avgTemperature,
        double minTemperature,
        double maxTemperature,
        double avgHumidity,
        double minHumidity,
        double maxHumidity,
        double avgGasPpm,
        double minGasPpm,
        double maxGasPpm,
        double avgSoilMoisture,
        double minSoilMoisture,
        double maxSoilMoisture
) {
}
