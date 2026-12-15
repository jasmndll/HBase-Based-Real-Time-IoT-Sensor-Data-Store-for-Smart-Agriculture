package com.agri.iot.config;

import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenApiConfig {

    @Bean
    public OpenAPI smartAgriOpenApi() {
        return new OpenAPI()
                .info(new Info()
                        .title("HBase Smart Agriculture IoT API")
                        .version("1.0.0")
                        .description("Real-time IoT sensor ingestion, time-series querying, aggregations, threshold alerts, and benchmarking on Apache HBase."));
    }
}
