package com.agri.iot.controller;

import com.agri.iot.service.BenchmarkService;
import com.agri.iot.service.BenchmarkService.BenchmarkRow;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.*;

import java.io.IOException;
import java.util.List;

@RestController
@RequestMapping("/api/v1/benchmark")
@Tag(name = "Benchmark", description = "Run HBase write/read/range-scan benchmarks and export CSV")
public class BenchmarkController {

    private final BenchmarkService benchmarkService;

    public BenchmarkController(BenchmarkService benchmarkService) {
        this.benchmarkService = benchmarkService;
    }

    @PostMapping("/run")
    @Operation(summary = "Run benchmark suite across row counts and export CSV")
    public List<BenchmarkRow> runBenchmark(
            @RequestParam(required = false) List<Integer> rowCounts,
            @RequestParam(defaultValue = "true") boolean compareUnsalted,
            @RequestParam(defaultValue = "100") int readSamples
    ) throws IOException {
        return benchmarkService.runSuite(rowCounts, compareUnsalted, readSamples);
    }
}
