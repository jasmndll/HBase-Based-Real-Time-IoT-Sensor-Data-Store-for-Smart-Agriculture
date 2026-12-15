package com.agri.iot.controller;

import com.agri.iot.dto.BatchReadingRequest;
import com.agri.iot.dto.ReadingRequest;
import com.agri.iot.dto.ReadingResponse;
import com.agri.iot.model.SensorStats;
import com.agri.iot.repository.SensorIngestionRepository.IngestionResult;
import com.agri.iot.repository.SensorQueryRepository.Granularity;
import com.agri.iot.service.SensorService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/v1/readings")
@Tag(name = "Sensor Readings", description = "Ingest and query real-time smart agriculture IoT sensor readings")
public class ReadingController {

    private final SensorService sensorService;

    public ReadingController(SensorService sensorService) {
        this.sensorService = sensorService;
    }

    @PostMapping
    @Operation(summary = "Ingest a single sensor reading")
    public ResponseEntity<IngestionResult> ingestSingle(@Valid @RequestBody ReadingRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(sensorService.ingestSingle(request));
    }

    @PostMapping("/batch")
    @Operation(summary = "Ingest a batch of sensor readings using BufferedMutator")
    public ResponseEntity<IngestionResult> ingestBatch(@Valid @RequestBody BatchReadingRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(sensorService.ingestBatch(request.readings()));
    }

    @GetMapping("/{sensorId}/latest")
    @Operation(summary = "Get the latest reading for a sensor (O(1) prefix scan)")
    public ReadingResponse getLatest(@PathVariable String sensorId) {
        return sensorService.getLatest(sensorId);
    }

    @GetMapping("/{sensorId}")
    @Operation(summary = "Get readings for a sensor in a time range [startMs, endMs]")
    public List<ReadingResponse> getSensorRange(
            @PathVariable String sensorId,
            @RequestParam long startMs,
            @RequestParam long endMs,
            @RequestParam(defaultValue = "500") int limit
    ) {
        return sensorService.getSensorRange(sensorId, startMs, endMs, limit);
    }

    @GetMapping("/field/{fieldId}")
    @Operation(summary = "Get readings for all sensors in a field over a time window")
    public List<ReadingResponse> getByField(
            @PathVariable String fieldId,
            @RequestParam long startMs,
            @RequestParam long endMs,
            @RequestParam(defaultValue = "500") int limit
    ) {
        return sensorService.getFieldReadings(fieldId, startMs, endMs, limit);
    }

    @GetMapping("/{sensorId}/stats")
    @Operation(summary = "Aggregate avg/min/max per sensor per HOUR or DAY")
    public List<SensorStats> getStats(
            @PathVariable String sensorId,
            @RequestParam long startMs,
            @RequestParam long endMs,
            @RequestParam(defaultValue = "HOUR") Granularity granularity
    ) {
        return sensorService.getSensorStats(sensorId, startMs, endMs, granularity);
    }

    @GetMapping("/alerts")
    @Operation(summary = "Find threshold alerts (soilMoisture < X or temperature > Y) using server-side HBase filters")
    public List<ReadingResponse> getAlerts(
            @RequestParam(required = false) Double moistureBelow,
            @RequestParam(required = false) Double tempAbove,
            @RequestParam long startMs,
            @RequestParam long endMs,
            @RequestParam(defaultValue = "200") int limit
    ) {
        return sensorService.getAlerts(moistureBelow, tempAbove, startMs, endMs, limit);
    }
}
