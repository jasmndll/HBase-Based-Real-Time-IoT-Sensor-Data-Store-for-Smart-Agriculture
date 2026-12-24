package com.agri.iot.dataset;

/**
 * Parsed and validated row from {@code smart_poultry_iot_sensor_data.csv}.
 *
 * <p>{@code sensorDropout} is {@code true} when both {@code temperatureC == 0.0} and
 * {@code humidityPercent == 0.0}; these rows are retained for anomaly tracking and
 * excluded from averages/aggregates.
 */
public record PoultryCsvRecord(
        long timestampMs,
        String timestampRaw,
        String sensorId,
        String zone,
        double temperatureC,
        double humidityPercent,
        double mq2GasPpm,
        String ventilationStatus,
        int anomalyFlag,
        boolean sensorDropout
) {
}
