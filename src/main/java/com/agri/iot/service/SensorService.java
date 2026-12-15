package com.agri.iot.service;

import com.agri.iot.dto.ReadingRequest;
import com.agri.iot.dto.ReadingResponse;
import com.agri.iot.exception.ResourceNotFoundException;
import com.agri.iot.model.SensorReading;
import com.agri.iot.model.SensorStats;
import com.agri.iot.repository.SensorIngestionRepository;
import com.agri.iot.repository.SensorIngestionRepository.IngestionResult;
import com.agri.iot.repository.SensorQueryRepository;
import com.agri.iot.repository.SensorQueryRepository.Granularity;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class SensorService {

    private final SensorIngestionRepository ingestionRepo;
    private final SensorQueryRepository queryRepo;

    public SensorService(SensorIngestionRepository ingestionRepo, SensorQueryRepository queryRepo) {
        this.ingestionRepo = ingestionRepo;
        this.queryRepo = queryRepo;
    }

    public IngestionResult ingestSingle(ReadingRequest req) {
        return ingestionRepo.ingestBatch(List.of(toModel(req)));
    }

    public IngestionResult ingestBatch(List<ReadingRequest> requests) {
        List<SensorReading> models = requests.stream().map(SensorService::toModel).toList();
        return ingestionRepo.ingestBatch(models);
    }

    public ReadingResponse getLatest(String sensorId) {
        SensorReading reading = queryRepo.findLatestBySensor(sensorId)
                .orElseThrow(() -> new ResourceNotFoundException("No readings found for sensor: " + sensorId));
        return ReadingResponse.from(reading);
    }

    public List<ReadingResponse> getSensorRange(String sensorId, long startMs, long endMs, int limit) {
        validateTimeRange(startMs, endMs);
        return queryRepo.findBySensorAndTimeRange(sensorId, startMs, endMs, limit)
                .stream().map(ReadingResponse::from).toList();
    }

    public List<ReadingResponse> getFieldReadings(String fieldId, long startMs, long endMs, int limit) {
        validateTimeRange(startMs, endMs);
        return queryRepo.findByFieldAndTimeWindow(fieldId, startMs, endMs, limit)
                .stream().map(ReadingResponse::from).toList();
    }

    public List<SensorStats> getSensorStats(String sensorId, long startMs, long endMs, Granularity granularity) {
        validateTimeRange(startMs, endMs);
        return queryRepo.aggregateBySensor(sensorId, startMs, endMs, granularity);
    }

    public List<ReadingResponse> getAlerts(Double moistureBelow, Double tempAbove, long startMs, long endMs, int limit) {
        validateTimeRange(startMs, endMs);
        if (moistureBelow == null && tempAbove == null) {
            throw new IllegalArgumentException("Provide at least one threshold: moistureBelow or tempAbove");
        }
        return queryRepo.findThresholdAlerts(moistureBelow, tempAbove, startMs, endMs, limit)
                .stream().map(ReadingResponse::from).toList();
    }

    private static void validateTimeRange(long startMs, long endMs) {
        if (startMs > endMs) {
            throw new IllegalArgumentException("startMs (" + startMs + ") must be <= endMs (" + endMs + ")");
        }
    }

    private static SensorReading toModel(ReadingRequest req) {
        long ts = (req.timestampMs() == null || req.timestampMs() == 0L)
                ? System.currentTimeMillis()
                : req.timestampMs();
        return new SensorReading(
                req.sensorId(),
                ts,
                req.soilMoisture(),
                req.temperature(),
                req.humidity(),
                req.fieldId(),
                req.location(),
                req.battery()
        );
    }
}
