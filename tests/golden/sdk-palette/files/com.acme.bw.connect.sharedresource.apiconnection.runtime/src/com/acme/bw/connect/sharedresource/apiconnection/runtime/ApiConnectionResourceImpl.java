package com.acme.bw.connect.sharedresource.apiconnection.runtime;

import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;
import java.math.BigDecimal;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class ApiConnectionResourceImpl implements ApiConnectionResource {
    private final String baseUrl;
    private final String apiKey;
    private final int timeout;
    private final ConcurrentMap<String, Object> sharedState = new ConcurrentHashMap<String, Object>();

    public ApiConnectionResourceImpl(SharedResourceContext context) {
        Map<String, ?> config = context.getSharedResourceConfiguration();
        this.baseUrl = string(config, "baseUrl", "");
        this.apiKey = string(config, "apiKey", "");
        this.timeout = integer(config, "timeout", 0);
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

    private static boolean bool(Map<String, ?> config, String key, boolean fallback) {
        Object value = config == null ? null : config.get(key);
        if (value == null) {
            return fallback;
        }
        return Boolean.parseBoolean(String.valueOf(value));
    }

    private static double decimal(Map<String, ?> config, String key, double fallback) {
        try {
            return Double.parseDouble(string(config, key, String.valueOf(fallback)));
        } catch (NumberFormatException e) {
            return fallback;
        }
    }

    private static BigDecimal bd(Map<String, ?> config, String key) {
        try {
            return new BigDecimal(string(config, key, "0"));
        } catch (NumberFormatException e) {
            return java.math.BigDecimal.ZERO;
        }
    }

    @Override
    public String getBaseUrl() {
        return baseUrl;
    }

    @Override
    public String getApiKey() {
        return apiKey;
    }

    @Override
    public int getTimeout() {
        return timeout;
    }

    @Override
    public ConcurrentMap<String, Object> getSharedState() {
        return sharedState;
    }

    @Override
    public String toString() {
        return "ApiConnection [" + "baseUrl=" + baseUrl + ", " + "timeout=" + timeout + "]";
    }
}
