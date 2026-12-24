package com.agri.iot.dataset;

import org.springframework.stereotype.Component;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Loads and validates {@code smart_poultry_iot_sensor_data.csv}.
 *
 * <p>Validation rules:
 * <ul>
 *   <li>Expected header: {@code Timestamp,Sensor_ID,Temperature_C,Humidity_Percent,MQ2_Gas_ppm,Ventilation_Status,Anomaly_Flag}</li>
 *   <li>Timestamp format: {@code yyyy-MM-dd HH:mm:ss} (parsed as UTC epoch millis)</li>
 *   <li>{@code Ventilation_Status} must be {@code ON} or {@code OFF}</li>
 *   <li>{@code Anomaly_Flag} must be {@code 0} or {@code 1}</li>
 *   <li>Sensor dropouts ({@code Temperature_C == 0.0 && Humidity_Percent == 0.0}) are kept and flagged with {@code sensorDropout = true}</li>
 * </ul>
 */
@Component
public class PoultryCsvLoader {

    private static final DateTimeFormatter TS_FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");
    private static final String EXPECTED_HEADER =
            "Timestamp,Sensor_ID,Temperature_C,Humidity_Percent,MQ2_Gas_ppm,Ventilation_Status,Anomaly_Flag";

    public record ValidationReport(
            int totalDataRows,
            int validRows,
            int malformedRows,
            int anomalyRows,
            int dropoutRows,
            int ventilationOffRows,
            String firstTimestamp,
            String lastTimestamp,
            Map<String, Integer> sensorCounts,
            double minTempExclDropouts,
            double maxTempExclDropouts,
            double minHumidityExclDropouts,
            double maxHumidityExclDropouts,
            double minGasPpm,
            double maxGasPpm,
            List<String> sampleErrors
    ) {
    }

    public record LoadResult(List<PoultryCsvRecord> records, ValidationReport report) {
    }

    public LoadResult load(Path csvPath) throws IOException {
        List<PoultryCsvRecord> records = new ArrayList<>();
        List<String> sampleErrors = new ArrayList<>();
        Map<String, Integer> sensorCounts = new LinkedHashMap<>();

        int totalDataRows = 0;
        int malformedRows = 0;
        int anomalyRows = 0;
        int dropoutRows = 0;
        int ventilationOffRows = 0;

        double minTemp = Double.POSITIVE_INFINITY;
        double maxTemp = Double.NEGATIVE_INFINITY;
        double minHum = Double.POSITIVE_INFINITY;
        double maxHum = Double.NEGATIVE_INFINITY;
        double minGas = Double.POSITIVE_INFINITY;
        double maxGas = Double.NEGATIVE_INFINITY;

        try (BufferedReader reader = Files.newBufferedReader(csvPath)) {
            String header = reader.readLine();
            if (header == null || !header.trim().equals(EXPECTED_HEADER)) {
                throw new IllegalArgumentException("Unexpected CSV header. Expected: " + EXPECTED_HEADER + ", got: " + header);
            }

            String line;
            int lineNum = 1;
            while ((line = reader.readLine()) != null) {
                lineNum++;
                if (line.isBlank()) {
                    continue;
                }
                totalDataRows++;
                try {
                    PoultryCsvRecord rec = parseLine(line);
                    records.add(rec);
                    sensorCounts.merge(rec.sensorId(), 1, Integer::sum);

                    if (rec.anomalyFlag() == 1) {
                        anomalyRows++;
                    }
                    if (rec.sensorDropout()) {
                        dropoutRows++;
                    } else {
                        minTemp = Math.min(minTemp, rec.temperatureC());
                        maxTemp = Math.max(maxTemp, rec.temperatureC());
                        minHum = Math.min(minHum, rec.humidityPercent());
                        maxHum = Math.max(maxHum, rec.humidityPercent());
                    }
                    if ("OFF".equals(rec.ventilationStatus())) {
                        ventilationOffRows++;
                    }
                    minGas = Math.min(minGas, rec.mq2GasPpm());
                    maxGas = Math.max(maxGas, rec.mq2GasPpm());
                } catch (IllegalArgumentException | DateTimeParseException ex) {
                    malformedRows++;
                    if (sampleErrors.size() < 10) {
                        sampleErrors.add("Line " + lineNum + ": " + ex.getMessage());
                    }
                }
            }
        }

        // Ensure strict timestamp order for replay mode
        records.sort(Comparator.comparingLong(PoultryCsvRecord::timestampMs));

        String firstTs = records.isEmpty() ? "" : records.get(0).timestampRaw();
        String lastTs = records.isEmpty() ? "" : records.get(records.size() - 1).timestampRaw();

        ValidationReport report = new ValidationReport(
                totalDataRows,
                records.size(),
                malformedRows,
                anomalyRows,
                dropoutRows,
                ventilationOffRows,
                firstTs,
                lastTs,
                sensorCounts,
                minTemp == Double.POSITIVE_INFINITY ? 0.0 : minTemp,
                maxTemp == Double.NEGATIVE_INFINITY ? 0.0 : maxTemp,
                minHum == Double.POSITIVE_INFINITY ? 0.0 : minHum,
                maxHum == Double.NEGATIVE_INFINITY ? 0.0 : maxHum,
                minGas == Double.POSITIVE_INFINITY ? 0.0 : minGas,
                maxGas == Double.NEGATIVE_INFINITY ? 0.0 : maxGas,
                sampleErrors
        );
        return new LoadResult(records, report);
    }

    private static PoultryCsvRecord parseLine(String line) {
        String[] parts = line.split(",", -1);
        if (parts.length != 7) {
            throw new IllegalArgumentException("Expected 7 columns, got " + parts.length);
        }

        String tsRaw = parts[0].trim();
        long tsMs = LocalDateTime.parse(tsRaw, TS_FMT).toInstant(ZoneOffset.UTC).toEpochMilli();

        String sensorId = parts[1].trim();
        if (sensorId.isEmpty()) {
            throw new IllegalArgumentException("Empty Sensor_ID");
        }
        String zone = extractZone(sensorId);

        double temp = Double.parseDouble(parts[2].trim());
        double hum = Double.parseDouble(parts[3].trim());
        double gas = Double.parseDouble(parts[4].trim());

        String vent = parts[5].trim().toUpperCase();
        if (!"ON".equals(vent) && !"OFF".equals(vent)) {
            throw new IllegalArgumentException("Invalid Ventilation_Status: " + vent);
        }

        int anomaly = Integer.parseInt(parts[6].trim());
        if (anomaly != 0 && anomaly != 1) {
            throw new IllegalArgumentException("Invalid Anomaly_Flag: " + anomaly);
        }

        boolean dropout = (Double.compare(temp, 0.0) == 0 && Double.compare(hum, 0.0) == 0);

        return new PoultryCsvRecord(tsMs, tsRaw, sensorId, zone, temp, hum, gas, vent, anomaly, dropout);
    }

    private static String extractZone(String sensorId) {
        int idx = sensorId.lastIndexOf('-');
        return (idx >= 0 && idx < sensorId.length() - 1) ? sensorId.substring(idx + 1) : sensorId;
    }
}
