package com.example.bw.messaging.sharedresource.clientconnection.runtime;

import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;
import java.math.BigDecimal;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class ClientConnectionResourceImpl implements ClientConnectionResource {
    private final String host;
    private final int port;
    private final String username;
    private final String password;
    private final ConcurrentMap<String, Object> sharedState = new ConcurrentHashMap<String, Object>();

    public ClientConnectionResourceImpl(SharedResourceContext context) {
        Map<String, ?> config = context.getSharedResourceConfiguration();
        this.host = string(config, "host", "localhost");
        this.port = integer(config, "port", 5672);
        this.username = string(config, "username", "");
        this.password = context.getDecryptedPasswordValue(string(config, "password", ""));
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
    public String getHost() {
        return host;
    }

    @Override
    public int getPort() {
        return port;
    }

    @Override
    public String getUsername() {
        return username;
    }

    @Override
    public String getPassword() {
        return password;
    }

    @Override
    public ConcurrentMap<String, Object> getSharedState() {
        return sharedState;
    }

    @Override
    public String toString() {
        return "ClientConnection [" + "host=" + host + ", " + "port=" + port + ", " + "username=" + username + "]";
    }
}
