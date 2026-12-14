package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

/** Settings of a GraphQL client, independent of BW so the transport can be tested on its own. */
final class GraphQLConfig {
    String scheme = "https";
    String host = "";
    int port = 0;
    String basePath = "";
    String endpointPath = "/graphql";
    String wsPath = "/graphql";
    boolean useWebSocket;
    int connectTimeoutMs = 10000;
    int requestTimeoutMs = 30000;
    boolean followRedirects = true;

    boolean validateServerCertificate = true;
    /** TLS settings of a BW SSL Client shared resource; wins over the trust and key store fields. */
    javax.net.ssl.SSLContext sslContext;
    String trustStorePath = "";
    String trustStorePassword = "";
    String keyStorePath = "";
    String keyStorePassword = "";

    String authType = "NONE";
    String username = "";
    String password = "";
    String bearerToken = "";
    String apiKeyHeaderName = "X-API-Key";
    String apiKeyValue = "";
    String oauthTokenUrl = "";
    String oauthClientId = "";
    String oauthClientSecret = "";
    String oauthScope = "";

    /**
     * State that every activity using the same shared resource shares: the HTTP client and the OAuth token.
     * Only JDK types go in, because each activity runs in its own bundle and class loader.
     */
    ConcurrentMap<String, Object> shared = new ConcurrentHashMap<String, Object>();

    Map<String, String> defaultHeaders = Collections.emptyMap();
    int maxRetries;
    int retryBackoffMs = 500;
    String proxyHost = "";
    int proxyPort;

    /** Checks what every request needs; the message names the setting to fix. */
    void validate() throws GraphQLException {
        if (host == null || host.trim().isEmpty()) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                    "The GraphQL Client shared resource has no host");
        }
        final String type = authType == null ? "NONE" : authType.trim().toUpperCase();
        if ("OAUTH2_CLIENT_CREDENTIALS".equals(type) && blank(oauthTokenUrl)) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                    "OAuth Token URL is required for OAUTH2_CLIENT_CREDENTIALS");
        }
    }

    String httpUrl() {
        return scheme() + "://" + authority() + path(basePath) + pathOrDefault(endpointPath, "/graphql");
    }

    String webSocketUrl() {
        final String ws = "https".equals(scheme()) ? "wss" : "ws";
        final String own = path(wsPath);
        return ws + "://" + authority() + path(basePath)
                + (own.isEmpty() ? pathOrDefault(endpointPath, "/graphql") : own);
    }

    private String scheme() {
        return blank(scheme) ? "https" : scheme.trim().toLowerCase();
    }

    private String authority() {
        final int p = port > 0 ? port : ("https".equals(scheme()) ? 443 : 80);
        final String h = host.trim();
        return (h.indexOf(':') >= 0 && !h.startsWith("[") ? "[" + h + "]" : h) + ":" + p;
    }

    private static String pathOrDefault(final String p, final String fallback) {
        final String n = path(p);
        return n.isEmpty() ? fallback : n;
    }

    private static String path(final String p) {
        String s = p == null ? "" : p.trim();
        if (s.isEmpty()) {
            return "";
        }
        if (!s.startsWith("/")) {
            s = "/" + s;
        }
        while (s.length() > 1 && s.endsWith("/")) {
            s = s.substring(0, s.length() - 1);
        }
        return s;
    }

    static boolean blank(final String s) {
        return s == null || s.trim().isEmpty();
    }

    /** Parses a flat JSON object of header names to values; non-string values are written as JSON text. */
    static Map<String, String> headersFromJson(final String json) throws GraphQLException {
        final Map<String, String> headers = new LinkedHashMap<String, String>();
        if (blank(json)) {
            return headers;
        }
        final Object parsed;
        try {
            parsed = GraphQLJson.parse(json);
        } catch (GraphQLJson.JsonException e) {
            throw new GraphQLException(GraphQLException.INVALID_REQUEST,
                    "headersJson is not valid JSON: " + e.getMessage());
        }
        if (!(parsed instanceof Map)) {
            throw new GraphQLException(GraphQLException.INVALID_REQUEST, "headersJson must be a JSON object");
        }
        for (Map.Entry<?, ?> e : ((Map<?, ?>) parsed).entrySet()) {
            final Object v = e.getValue();
            headers.put(String.valueOf(e.getKey()), v == null ? "" : v instanceof String ? (String) v : GraphQLJson.write(v));
        }
        return headers;
    }

    /** Identity of everything that shapes the HTTP client; equal settings share one client. */
    String cacheKey() {
        return String.join("\u0001", scheme(), String.valueOf(host), String.valueOf(port), String.valueOf(connectTimeoutMs),
                String.valueOf(followRedirects), String.valueOf(validateServerCertificate),
                String.valueOf(trustStorePath), String.valueOf(trustStorePassword),
                String.valueOf(sslContext == null ? 0 : System.identityHashCode(sslContext)),
                String.valueOf(keyStorePath), String.valueOf(keyStorePassword),
                String.valueOf(proxyHost), String.valueOf(proxyPort), String.valueOf(authType), String.valueOf(oauthTokenUrl),
                String.valueOf(oauthClientId), String.valueOf(oauthClientSecret), String.valueOf(oauthScope));
    }
}
