package com.agri.iot;

import com.agri.iot.service.BenchmarkService;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

import java.util.Arrays;
import java.util.List;

@SpringBootApplication
public class AgriIotApplication {

    public static void main(String[] args) {
        SpringApplication.run(AgriIotApplication.class, args);
    }

    /**
     * Optional CLI trigger: pass {@code --benchmark} to run the Phase 7 benchmark suite on startup.
     */
    @Bean
    public CommandLineRunner cliRunner(BenchmarkService benchmarkService) {
        return args -> {
            if (Arrays.asList(args).contains("--benchmark")) {
                benchmarkService.runSuite(List.of(10_000, 100_000, 1_000_000), true, 200);
            }
        };
    }
}
