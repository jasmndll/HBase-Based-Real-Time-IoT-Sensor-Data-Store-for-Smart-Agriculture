package com.agri.iot.controller;

import com.agri.iot.config.AppProperties;
import com.agri.iot.model.SensorReading;
import com.agri.iot.repository.SensorIngestionRepository;
import com.agri.iot.repository.SensorIngestionRepository.IngestionResult;
import com.agri.iot.simulator.SensorSimulator;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/v1/simulator")
@Tag(name = "Simulator", description = "Generate and ingest realistic IoT sensor readings on demand")
public class SimulatorController {

    private final SensorSimulator simulator;
    private final SensorIngestionRepository ingestionRepo;
    private final AppProperties props;

    public SimulatorController(SensorSimulator simulator, SensorIngestionRepository ingestionRepo, AppProperties props) {
        this.simulator = simulator;
        this.ingestionRepo = ingestionRepo;
        this.props = props;
    }

    @PostMapping("/run")
    @Operation(summary = "Generate a batch of simulated readings and ingest into HBase")
    public IngestionResult runSimulation(
            @RequestParam(defaultValue = "1000") int count,
            @RequestParam(required = false) Integer sensors,
            @RequestParam(required = false) Integer fields,
            @RequestParam(defaultValue = "1000") long stepMs
    ) {
        int nSensors = sensors != null ? sensors : props.getSimulator().getSensorCount();
        int mFields = fields != null ? fields : props.getSimulator().getFieldCount();
        long startTs = System.currentTimeMillis() - (count * stepMs);

        List<SensorReading> batch = simulator.generateBatch(
                count,
                nSensors,
                mFields,
                startTs,
                stepMs,
                props.getSimulator().getAnomalyProbability()
        );
        return ingestionRepo.ingestBatch(batch);
    }
}
