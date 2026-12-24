package com.agri.iot.dataset;

import com.agri.iot.dataset.PoultryCsvLoader.LoadResult;
import com.agri.iot.dataset.PoultryCsvLoader.ValidationReport;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class PoultryCsvLoaderTest {

    @Test
    void loadsAndValidatesRealPoultryDataset() throws Exception {
        Path csvPath = Path.of("data", "smart_poultry_iot_sensor_data.csv");
        assertTrue(Files.exists(csvPath), "Expected dataset at " + csvPath.toAbsolutePath());

        PoultryCsvLoader loader = new PoultryCsvLoader();
        LoadResult result = loader.load(csvPath);
        ValidationReport report = result.report();

        System.out.println("=== Poultry CSV Validation Report ===");
        System.out.println("Total data rows     : " + report.totalDataRows());
        System.out.println("Valid rows          : " + report.validRows());
        System.out.println("Malformed rows      : " + report.malformedRows());
        System.out.println("Anomaly_Flag=1 rows : " + report.anomalyRows());
        System.out.println("Sensor dropout rows : " + report.dropoutRows());
        System.out.println("Ventilation OFF rows: " + report.ventilationOffRows());
        System.out.println("Time span (UTC)     : " + report.firstTimestamp() + " -> " + report.lastTimestamp());
        System.out.println("Sensor counts       : " + report.sensorCounts());
        System.out.println("Temp (excl dropout) : " + report.minTempExclDropouts() + " .. " + report.maxTempExclDropouts() + " C");
        System.out.println("Hum  (excl dropout) : " + report.minHumidityExclDropouts() + " .. " + report.maxHumidityExclDropouts() + " %");
        System.out.println("MQ2 Gas ppm         : " + report.minGasPpm() + " .. " + report.maxGasPpm() + " ppm");

        assertEquals(50_000, report.totalDataRows());
        assertEquals(50_000, report.validRows());
        assertEquals(0, report.malformedRows());
        assertEquals(3, report.sensorCounts().size());
        assertTrue(report.dropoutRows() > 0, "Should detect 0.0/0.0 dropout rows");
        assertTrue(report.anomalyRows() >= report.dropoutRows());
    }
}
