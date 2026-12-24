package com.agri.iot.integration;

import com.agri.iot.model.SensorReading;
import com.agri.iot.model.SensorStats;
import com.agri.iot.repository.SensorIngestionRepository;
import com.agri.iot.repository.SensorIngestionRepository.IngestionResult;
import com.agri.iot.repository.SensorQueryRepository;
import com.agri.iot.repository.SensorQueryRepository.Granularity;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

/**
 * Integration test against a live HBase instance on {@code localhost:2181}.
 *
 * <p>Run with: {@code mvn test -Dtest=HBaseLiveIntegrationTest -Dhbase.integration=true}
 */
@SpringBootTest
@EnabledIfSystemProperty(named = "hbase.integration", matches = "true")
class HBaseLiveIntegrationTest {

    @Autowired
    private SensorIngestionRepository ingestionRepo;

    @Autowired
    private SensorQueryRepository queryRepo;

    @Test
    void ingests100RowsAndQueriesBackThroughSensorQueryRepository() {
        String sensorId = "ESP32-S3-IntTest";
        long baseTs = Instant.parse("2026-07-01T10:00:00Z").toEpochMilli();

        List<SensorReading> rows = new ArrayList<>(100);
        for (int i = 0; i < 100; i++) {
            long ts = baseTs + (i * 60_000L);
            boolean isDropout = (i == 10);
            boolean isGasSpike = (i == 20);
            double temp = isDropout ? 0.0 : 25.0 + (i % 5);
            double hum = isDropout ? 0.0 : 60.0 + (i % 5);
            double gas = isGasSpike ? 520.0 : 140.0 + (i % 10);
            String vent = (i % 3 == 0) ? "OFF" : "ON";
            int anomaly = (isDropout || isGasSpike) ? 1 : 0;

            rows.add(new SensorReading(
                    sensorId, ts, temp, hum, gas, 45.0, vent, anomaly, "ZoneTest", isDropout, "replay"));
        }

        IngestionResult ingestRes = ingestionRepo.ingestBatch(rows);
        assertEquals(100, ingestRes.succeeded());
        assertEquals(0, ingestRes.failed());

        Optional<SensorReading> latest = queryRepo.findLatestBySensor(sensorId);
        assertTrue(latest.isPresent());
        assertEquals(baseTs + 99 * 60_000L, latest.get().timestampMs());

        List<SensorReading> range = queryRepo.findBySensorAndTimeRange(sensorId, baseTs, baseTs + 99 * 60_000L, 200);
        assertEquals(100, range.size());

        List<SensorStats> stats = queryRepo.aggregateBySensor(sensorId, baseTs, baseTs + 99 * 60_000L, Granularity.DAY);
        assertEquals(1, stats.size());
        assertEquals(99, stats.get(0).validCount());
        assertEquals(1, stats.get(0).excludedDropoutCount());
        assertTrue(stats.get(0).minTemperature() >= 25.0);

        List<SensorReading> anomalies = queryRepo.findAnomaliesBySensor(sensorId, baseTs, baseTs + 99 * 60_000L, 50);
        assertEquals(2, anomalies.size());
    }
}
