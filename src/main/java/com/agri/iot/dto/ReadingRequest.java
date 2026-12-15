package com.agri.iot.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.PositiveOrZero;

public record ReadingRequest(
        @NotBlank(message = "sensorId is required")
        String sensorId,

        @PositiveOrZero(message = "timestampMs must be >= 0 (omit or 0 to use server time)")
        Long timestampMs,

        @DecimalMin(value = "0.0", message = "soilMoisture must be >= 0")
        @DecimalMax(value = "100.0", message = "soilMoisture must be <= 100")
        double soilMoisture,

        @DecimalMin(value = "-40.0", message = "temperature must be >= -40")
        @DecimalMax(value = "80.0", message = "temperature must be <= 80")
        double temperature,

        @DecimalMin(value = "0.0", message = "humidity must be >= 0")
        @DecimalMax(value = "100.0", message = "humidity must be <= 100")
        double humidity,

        @NotBlank(message = "fieldId is required")
        String fieldId,

        @NotBlank(message = "location is required")
        String location,

        @DecimalMin(value = "0.0", message = "battery must be >= 0")
        @DecimalMax(value = "100.0", message = "battery must be <= 100")
        double battery
) {
}
