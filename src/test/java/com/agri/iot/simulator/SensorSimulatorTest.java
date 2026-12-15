package com.agri.iot.simulator;

import com.agri.iot.model.SensorReading;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

class SensorSimulatorTest {

    @Test
    void generatesRealisticReadingsAcrossFieldsAndSensors() {
        SensorSimulator simulator = new SensorSimulator();
        List<SensorReading> batch = simulator.generateBatch(
                200, 20, 4, System.currentTimeMillis() - 200_000L, 1000L, 0.02);

        assertEquals(200, batch.size());

        Set<String> sensors = batch.stream().map(SensorReading::sensorId).collect(Collectors.toSet());
        Set<String> fields = batch.stream().map(SensorReading::fieldId).collect(Collectors.toSet());
        assertEquals(20, sensors.size());
        assertEquals(4, fields.size());

        for (SensorReading r : batch) {
            assertTrue(r.soilMoisture() >= 5.0 && r.soilMoisture() <= 90.0);
            assertTrue(r.temperature() >= 5.0 && r.temperature() <= 55.0);
            assertTrue(r.humidity() >= 15.0 && r.humidity() <= 98.0);
            assertTrue(r.battery() >= 10.0 && r.battery() <= 100.0);
        }
    }
}
