package com.lexvault.core;

import com.lexvault.core.config.LexVaultProperties;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
@EnableConfigurationProperties(LexVaultProperties.class)
public class LexVaultCoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(LexVaultCoreApplication.class, args);
    }
}
