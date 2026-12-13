package com.acme.bw.sharedresource.apiconnection.runtime;

import java.util.Map;

import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;

public class ApiConnectionResourceImpl implements ApiConnectionResource {

    private final String baseUrl;
    private final String apiKey;
    private final int timeout;

    public ApiConnectionResourceImpl(SharedResourceContext context) {
        Map<String, ?> config = context.getSharedResourceConfiguration();
        this.baseUrl = string(config, "baseUrl", "");
        this.apiKey = string(config, "apiKey", "");
        this.timeout = integer(config, "timeout", 30000);
    }

    private static String string(Map<String, ?> config, String key, String fallback) {
        Object value = config == null ? null : config.get(key);
        return value == null ? fallback : String.valueOf(value);
    }

    private static int integer(Map<String, ?> config, String key, int fallback) {
        try {
            return Integer.parseInt(string(config, key, String.valueOf(fallback)));
        } catch (NumberFormatException e) {
            return fallback;
        }
    }

    @Override public String getBaseUrl() { return baseUrl; }
    @Override public String getApiKey() { return apiKey; }
    @Override public int getTimeout() { return timeout; }

    @Override
    public String toString() {
        return "ApiConnectionResource [baseUrl=" + baseUrl + ", timeout=" + timeout + "]";
    }
}
