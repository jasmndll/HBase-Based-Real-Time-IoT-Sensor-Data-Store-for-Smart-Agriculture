package com.agri.iot.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;

import java.util.List;

public record BatchReadingRequest(
        @NotEmpty(message = "readings list cannot be empty")
        List<@Valid ReadingRequest> readings
) {
}
