package com.agri.iot.simulator;

import com.agri.iot.dataset.PoultryCsvLoader;
import com.agri.iot.model.SensorReading;
import com.agri.iot.simulator.SensorSimulator.ReplaySummary;
import org.junit.jupiter.api.Test;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

class SensorSimulatorTest {

    @Test
    void generatesSyntheticBatchAcross500Sensors() {
        SensorSimulator simulator = new SensorSimulator(new PoultryCsvLoader());
        List<SensorReading> batch = simulator.generateBatch(
                1000, 500, 10, System.currentTimeMillis() - 1_000_000L, 1000L, 0.05);

        assertEquals(1000, batch.size());

        Set<String> sensors = batch.stream().map(SensorReading::sensorId).collect(Collectors.toSet());
        assertEquals(500, sensors.size());

        for (SensorReading r : batch) {
            assertEquals("synthetic", r.source());
            assertTrue(r.soilMoisture() >= 10.0 && r.soilMoisture() <= 85.0);
            assertTrue(r.gasPpm() >= 0.0 && r.gasPpm() <= 2000.0);
        }
    }

    @Test
    void replaysRealPoultryCsvWithValidationAndSimulatedMoisture() throws Exception {
        SensorSimulator simulator = new SensorSimulator(new PoultryCsvLoader());
        List<SensorReading> replayed = new ArrayList<>();

        ReplaySummary summary = simulator.replayCsv(
                Path.of("data", "smart_poultry_iot_sensor_data.csv"),
                "max",
                2000,
                replayed::addAll
        );

        assertEquals(50_000, summary.totalReplayed());
        assertEquals(50_000, replayed.size());
        assertEquals(822, summary.validationReport().dropoutRows());
        assertEquals(2500, summary.validationReport().anomalyRows());
        assertEquals("replay", replayed.get(0).source());

        long dropoutCount = replayed.stream().filter(SensorReading::sensorDropout).count();
        assertEquals(822, dropoutCount);

        // Verify deterministic soil_moisture: a second replay produces identical values for every row
        List<SensorReading> secondReplay = new ArrayList<>();
        simulator.replayCsv(
                Path.of("data", "smart_poultry_iot_sensor_data.csv"),
                "max",
                2000,
                secondReplay::addAll
        );
        assertEquals(replayed.size(), secondReplay.size());
        for (int i = 0; i < replayed.size(); i++) {
            assertEquals(replayed.get(i).soilMoisture(), secondReplay.get(i).soilMoisture());
        }
    }
}
