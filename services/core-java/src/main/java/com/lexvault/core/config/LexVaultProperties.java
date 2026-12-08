package com.lexvault.core.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "lexvault")
public class LexVaultProperties {

    private Jwt jwt = new Jwt();
    private boolean demoAuthEnabled = true;
    private String storageDir = "../../storage";
    private Outbox outbox = new Outbox();

    public Jwt getJwt() {
        return jwt;
    }

    public void setJwt(Jwt jwt) {
        this.jwt = jwt;
    }

    public boolean isDemoAuthEnabled() {
        return demoAuthEnabled;
    }

    public void setDemoAuthEnabled(boolean demoAuthEnabled) {
        this.demoAuthEnabled = demoAuthEnabled;
    }

    public String getStorageDir() {
        return storageDir;
    }

    public void setStorageDir(String storageDir) {
        this.storageDir = storageDir;
    }

    public Outbox getOutbox() {
        return outbox;
    }

    public void setOutbox(Outbox outbox) {
        this.outbox = outbox;
    }

    public static class Jwt {
        private String secret = "lexvault_dev_jwt_secret_change_in_prod_min_32_chars";
        private long expirationHours = 24;

        public String getSecret() {
            return secret;
        }

        public void setSecret(String secret) {
            this.secret = secret;
        }

        public long getExpirationHours() {
            return expirationHours;
        }

        public void setExpirationHours(long expirationHours) {
            this.expirationHours = expirationHours;
        }
    }

    public static class Outbox {
        private String streamKey = "lexvault:doc_events";
        private long pollIntervalMs = 3000;
        private int batchSize = 50;
        private int maxRetries = 5;
        private boolean enabled = true;

        public String getStreamKey() {
            return streamKey;
        }

        public void setStreamKey(String streamKey) {
            this.streamKey = streamKey;
        }

        public long getPollIntervalMs() {
            return pollIntervalMs;
        }

        public void setPollIntervalMs(long pollIntervalMs) {
            this.pollIntervalMs = pollIntervalMs;
        }

        public int getBatchSize() {
            return batchSize;
        }

        public void setBatchSize(int batchSize) {
            this.batchSize = batchSize;
        }

        public int getMaxRetries() {
            return maxRetries;
        }

        public void setMaxRetries(int maxRetries) {
            this.maxRetries = maxRetries;
        }

        public boolean isEnabled() {
            return enabled;
        }

        public void setEnabled(boolean enabled) {
            this.enabled = enabled;
        }
    }
}
