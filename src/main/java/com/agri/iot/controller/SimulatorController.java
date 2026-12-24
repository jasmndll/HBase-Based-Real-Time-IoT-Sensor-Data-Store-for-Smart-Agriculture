package com.agri.iot.controller;

import com.agri.iot.config.AppProperties;
import com.agri.iot.model.SensorReading;
import com.agri.iot.repository.SensorIngestionRepository;
import com.agri.iot.repository.SensorIngestionRepository.IngestionResult;
import com.agri.iot.simulator.SensorSimulator;
import com.agri.iot.simulator.SensorSimulator.ReplaySummary;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.*;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

@RestController
@RequestMapping("/api/v1/simulator")
@Tag(name = "Simulator & Replay", description = "Replay real poultry CSV dataset or generate synthetic scale data")
public class SimulatorController {

    private final SensorSimulator simulator;
    private final SensorIngestionRepository ingestionRepo;
    private final AppProperties props;

    public SimulatorController(SensorSimulator simulator, SensorIngestionRepository ingestionRepo, AppProperties props) {
        this.simulator = simulator;
        this.ingestionRepo = ingestionRepo;
        this.props = props;
    }

    @PostMapping("/replay")
    @Operation(summary = "Replay smart_poultry_iot_sensor_data.csv in timestamp order into HBase (source=replay)")
    public ReplaySummary replayCsv(
            @RequestParam(defaultValue = "max") String speed,
            @RequestParam(required = false) String csvPath
    ) throws IOException {
        Path path = Path.of(csvPath != null ? csvPath : props.getSimulator().getReplayCsvPath());
        int batchSize = props.getBenchmark().getBatchSize();
        return simulator.replayCsv(path, speed, batchSize, ingestionRepo::ingestBatch);
    }

    @PostMapping("/run")
    @Operation(summary = "Generate a synthetic batch of readings and ingest into HBase (source=synthetic)")
    public IngestionResult runSynthetic(
            @RequestParam(defaultValue = "5000") int count,
            @RequestParam(required = false) Integer sensors,
            @RequestParam(required = false) Integer zones,
            @RequestParam(defaultValue = "1000") long stepMs
    ) {
        int nSensors = sensors != null ? sensors : props.getSimulator().getSensorCount();
        int mZones = zones != null ? zones : props.getSimulator().getFieldCount();
        long startTs = System.currentTimeMillis() - (count * stepMs);

        List<SensorReading> batch = simulator.generateBatch(
                count, nSensors, mZones, startTs, stepMs, props.getSimulator().getAnomalyProbability());
        return ingestionRepo.ingestBatch(batch);
    }
}
