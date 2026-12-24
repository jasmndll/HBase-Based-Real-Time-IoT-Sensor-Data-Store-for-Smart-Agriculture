package com.agri.iot.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.PositiveOrZero;

public record ReadingRequest(
        @NotBlank(message = "sensorId is required")
        String sensorId,

        @PositiveOrZero(message = "timestampMs must be >= 0 (omit or 0 to use server time)")
        Long timestampMs,

        @DecimalMin(value = "0.0", message = "temperature must be >= 0")
        @DecimalMax(value = "80.0", message = "temperature must be <= 80")
        double temperature,

        @DecimalMin(value = "0.0", message = "humidity must be >= 0")
        @DecimalMax(value = "100.0", message = "humidity must be <= 100")
        double humidity,

        @DecimalMin(value = "0.0", message = "gasPpm must be >= 0")
        @DecimalMax(value = "10000.0", message = "gasPpm must be <= 10000")
        double gasPpm,

        @DecimalMin(value = "0.0", message = "soilMoisture must be >= 0")
        @DecimalMax(value = "100.0", message = "soilMoisture must be <= 100")
        double soilMoisture,

        @NotBlank(message = "ventilationStatus is required (ON or OFF)")
        @Pattern(regexp = "ON|OFF", message = "ventilationStatus must be ON or OFF")
        String ventilationStatus,

        @Min(0) @Max(1)
        int anomalyFlag,

        @NotBlank(message = "zone is required")
        String zone
) {
}
