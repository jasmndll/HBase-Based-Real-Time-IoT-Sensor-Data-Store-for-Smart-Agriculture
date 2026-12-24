package com.agri.iot.dto;

import com.agri.iot.model.SensorReading;

import java.time.Instant;

public record ReadingResponse(
        String sensorId,
        long timestampMs,
        String timestampIso,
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
    public static ReadingResponse from(SensorReading r) {
        return new ReadingResponse(
                r.sensorId(),
                r.timestampMs(),
                Instant.ofEpochMilli(r.timestampMs()).toString(),
                r.temperature(),
                r.humidity(),
                r.gasPpm(),
                r.soilMoisture(),
                r.ventilationStatus(),
                r.anomalyFlag(),
                r.zone(),
                r.sensorDropout(),
                r.source()
        );
    }
}
