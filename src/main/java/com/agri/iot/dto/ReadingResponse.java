package com.agri.iot.dto;

import com.agri.iot.model.SensorReading;

import java.time.Instant;

public record ReadingResponse(
        String sensorId,
        long timestampMs,
        String timestampIso,
        double soilMoisture,
        double temperature,
        double humidity,
        String fieldId,
        String location,
        double battery
) {
    public static ReadingResponse from(SensorReading r) {
        return new ReadingResponse(
                r.sensorId(),
                r.timestampMs(),
                Instant.ofEpochMilli(r.timestampMs()).toString(),
                r.soilMoisture(),
                r.temperature(),
                r.humidity(),
                r.fieldId(),
                r.location(),
                r.battery()
        );
    }
}
