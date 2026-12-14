package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.ConnectException;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.KeyManager;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509ExtendedTrustManager;

/**
 * Sends GraphQL requests over HTTP.
 *
 * <p>One {@link HttpClient} (with its connection pool) is shared by every request that uses the same
 * connection settings, authentication is applied per request, and an OAuth2 token is cached until shortly
 * before it expires. Retries follow the rules of the shared resource: queries are repeated after a
 * transient failure, a mutation only when the request never reached the server.
 */
final class GraphQLTransport {
    private static final int RETRY_AFTER_CAP_MS = 30000;
    private static final ThreadPoolExecutor POOL = newPool();

    private GraphQLTransport() {
    }

    /** Sends the request and returns whatever HTTP answer came back (also 4xx and 5xx). */
    static GraphQLResult execute(final GraphQLConfig cfg, final GraphQLRequest req) throws GraphQLException {
        cfg.validate();
        final String body = req.toJson();
        final Map<String, String> perRequest = GraphQLConfig.headersFromJson(req.headersJson);
        final int attempts = 1 + Math.max(0, cfg.maxRetries);
        boolean refreshedToken = false;
        int attempt = 0;
        while (true) {
            final boolean last = attempt + 1 >= attempts;
            try {
                final HttpResponse<String> response = clientFor(cfg).send(
                        buildRequest(cfg, req, body, perRequest), HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
                final int status = response.statusCode();
                if (status == 401 && isOAuth(cfg) && !refreshedToken) {
                    forgetToken(cfg);
                    refreshedToken = true;
                    continue;
                }
                if (!last && req.idempotent && isTransientStatus(status)) {
                    pause(cfg, attempt, response.headers().firstValue("Retry-After").orElse(null));
                    attempt++;
                    continue;
                }
                return new GraphQLResult(status, response.body());
            } catch (ConnectException e) {
                // nothing was sent, so even a mutation may be repeated
                if (last) {
                    throw new GraphQLException(GraphQLException.CONNECTION_FAILED,
                            "Cannot connect to " + cfg.httpUrl() + ": " + describe(e), null, e);
                }
            } catch (HttpConnectTimeoutException e) {
                if (last) {
                    throw new GraphQLException(GraphQLException.TIMEOUT,
                            "Connecting to " + cfg.httpUrl() + " timed out", null, e);
                }
            } catch (HttpTimeoutException e) {
                if (last || !req.idempotent) {
                    throw new GraphQLException(GraphQLException.TIMEOUT,
                            "The request to " + cfg.httpUrl() + " timed out", null, e);
                }
            } catch (IOException e) {
                if (last || !req.idempotent) {
                    throw new GraphQLException(GraphQLException.CONNECTION_FAILED,
                            "The request to " + cfg.httpUrl() + " failed: " + describe(e), null, e);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new GraphQLException(GraphQLException.CANCELLED, "The request was interrupted", null, e);
            } catch (IllegalArgumentException e) {
                throw new GraphQLException(GraphQLException.INVALID_REQUEST, e.getMessage(), null, e);
            }
            pause(cfg, attempt, null);
            attempt++;
        }
    }

    /** Runs {@link #execute} on a pool thread so the caller (an asynchronous activity) is not blocked. */
    static CompletableFuture<GraphQLResult> executeAsync(final GraphQLConfig cfg, final GraphQLRequest req) {
        final CompletableFuture<GraphQLResult> future = new CompletableFuture<GraphQLResult>();
        POOL.execute(new Runnable() {
            @Override
            public void run() {
                try {
                    future.complete(execute(cfg, req));
                } catch (Throwable t) {
                    future.completeExceptionally(t);
                }
            }
        });
        return future;
    }

    // ---------------------------------------------------------------- request

    private static HttpRequest buildRequest(final GraphQLConfig cfg, final GraphQLRequest req, final String body,
            final Map<String, String> perRequest) throws GraphQLException {
        final Map<String, String[]> headers = new LinkedHashMap<String, String[]>();
        put(headers, "Content-Type", "application/json");
        put(headers, "Accept", "application/graphql-response+json, application/json");
        put(headers, "User-Agent", "TIBCO-BW-GraphQL-Connector/1.1");
        for (Map.Entry<String, String> e : cfg.defaultHeaders.entrySet()) {
            put(headers, e.getKey(), e.getValue());
        }
        applyAuth(cfg, headers);
        for (Map.Entry<String, String> e : perRequest.entrySet()) {
            put(headers, e.getKey(), e.getValue());          // an explicit per-call header wins
        }
        final int timeout = req.timeoutMs > 0 ? req.timeoutMs : Math.max(1000, cfg.requestTimeoutMs);
        final HttpRequest.Builder b;
        try {
            b = HttpRequest.newBuilder(URI.create(cfg.httpUrl()));
        } catch (IllegalArgumentException e) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                    "The GraphQL endpoint address is invalid: " + e.getMessage(), null, e);
        }
        b.timeout(Duration.ofMillis(timeout)).POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8));
        for (String[] h : headers.values()) {
            b.header(h[0], h[1]);
        }
        return b.build();
    }

    private static void put(final Map<String, String[]> headers, final String name, final String value) {
        if (name != null && !name.trim().isEmpty()) {
            headers.put(name.trim().toLowerCase(), new String[] {name.trim(), value == null ? "" : value});
        }
    }

    private static boolean isOAuth(final GraphQLConfig cfg) {
        return "OAUTH2_CLIENT_CREDENTIALS".equalsIgnoreCase(cfg.authType == null ? "" : cfg.authType.trim());
    }

    private static void applyAuth(final GraphQLConfig cfg, final Map<String, String[]> headers) throws GraphQLException {
        final String type = cfg.authType == null ? "NONE" : cfg.authType.trim().toUpperCase();
        switch (type) {
            case "BASIC":
                put(headers, "Authorization", "Basic " + Base64.getEncoder().encodeToString(
                        ((cfg.username == null ? "" : cfg.username) + ":" + (cfg.password == null ? "" : cfg.password))
                                .getBytes(StandardCharsets.UTF_8)));
                break;
            case "BEARER_TOKEN":
                if (!GraphQLConfig.blank(cfg.bearerToken)) {
                    put(headers, "Authorization", "Bearer " + cfg.bearerToken.trim());
                }
                break;
            case "API_KEY":
                if (!GraphQLConfig.blank(cfg.apiKeyValue)) {
                    put(headers, GraphQLConfig.blank(cfg.apiKeyHeaderName) ? "X-API-Key" : cfg.apiKeyHeaderName, cfg.apiKeyValue.trim());
                }
                break;
            case "OAUTH2_CLIENT_CREDENTIALS":
                put(headers, "Authorization", "Bearer " + accessToken(cfg));
                break;
            default:
                break;
        }
    }

    /** Default headers plus the authentication header, for connections that are not plain POSTs (WebSocket). */
    static Map<String, String> connectionHeaders(final GraphQLConfig cfg) throws GraphQLException {
        final Map<String, String[]> headers = new LinkedHashMap<String, String[]>();
        for (Map.Entry<String, String> e : cfg.defaultHeaders.entrySet()) {
            put(headers, e.getKey(), e.getValue());
        }
        applyAuth(cfg, headers);
        final Map<String, String> out = new LinkedHashMap<String, String>();
        for (String[] h : headers.values()) {
            out.put(h[0], h[1]);
        }
        return out;
    }

    // ------------------------------------------------------------------ retry

    private static boolean isTransientStatus(final int status) {
        return status == 429 || status == 502 || status == 503 || status == 504;
    }

    private static void pause(final GraphQLConfig cfg, final int attempt, final String retryAfter) throws GraphQLException {
        long delay = (long) Math.max(0, cfg.retryBackoffMs) << Math.min(attempt, 10);
        if (retryAfter != null) {
            try {
                delay = Math.max(delay, Long.parseLong(retryAfter.trim()) * 1000L);
            } catch (NumberFormatException ignore) {
                // an HTTP date is not worth parsing here
            }
        }
        delay = Math.min(delay, RETRY_AFTER_CAP_MS);
        delay += (long) (delay * 0.2 * Math.random());
        try {
            Thread.sleep(delay);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new GraphQLException(GraphQLException.CANCELLED, "The request was interrupted", null, e);
        }
    }

    private static String describe(final Throwable t) {
        return t.getMessage() == null || t.getMessage().isEmpty() ? t.getClass().getSimpleName() : t.getMessage();
    }

    // ----------------------------------------------------------------- client

    /** The client for these settings: one per shared resource, so all activities share its connections. */
    static HttpClient clientFor(final GraphQLConfig cfg) throws GraphQLException {
        synchronized (lock(cfg)) {
            final String key = "graphql.client:" + cfg.cacheKey();
            final Object existing = cfg.shared.get(key);
            if (existing instanceof HttpClient) {
                return (HttpClient) existing;
            }
            final HttpClient client = newClient(cfg);
            cfg.shared.put(key, client);
            return client;
        }
    }

    private static Object lock(final GraphQLConfig cfg) {
        Object lock = cfg.shared.get("graphql.lock");
        if (lock == null) {
            final Object fresh = new Object();
            lock = cfg.shared.putIfAbsent("graphql.lock", fresh);
            if (lock == null) {
                lock = fresh;
            }
        }
        return lock;
    }

    private static HttpClient newClient(final GraphQLConfig cfg) throws GraphQLException {
        final HttpClient.Builder b = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofMillis(Math.max(1000, cfg.connectTimeoutMs)))
                .followRedirects(cfg.followRedirects ? HttpClient.Redirect.NORMAL : HttpClient.Redirect.NEVER);
        if (!GraphQLConfig.blank(cfg.proxyHost) && cfg.proxyPort > 0) {
            b.proxy(ProxySelector.of(new InetSocketAddress(cfg.proxyHost.trim(), cfg.proxyPort)));
        }
        if ("https".equalsIgnoreCase(cfg.scheme == null ? "https" : cfg.scheme.trim())) {
            final SSLContext ssl = sslContext(cfg);
            if (ssl != null) {
                b.sslContext(ssl);
            }
        }
        return b.build();
    }

    /** A context for custom trust/key stores or for skipping verification; null keeps the JVM defaults. */
    static SSLContext sslContext(final GraphQLConfig cfg) throws GraphQLException {
        if (cfg.sslContext != null) {
            return cfg.sslContext;
        }
        final boolean custom = !GraphQLConfig.blank(cfg.trustStorePath) || !GraphQLConfig.blank(cfg.keyStorePath);
        if (cfg.validateServerCertificate && !custom) {
            return null;
        }
        try {
            TrustManager[] trust = null;
            if (!cfg.validateServerCertificate) {
                trust = new TrustManager[] {new TrustEverything()};
            } else if (!GraphQLConfig.blank(cfg.trustStorePath)) {
                final TrustManagerFactory tmf = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
                tmf.init(load(cfg.trustStorePath, cfg.trustStorePassword));
                trust = tmf.getTrustManagers();
            }
            KeyManager[] keys = null;
            if (!GraphQLConfig.blank(cfg.keyStorePath)) {
                final KeyManagerFactory kmf = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
                kmf.init(load(cfg.keyStorePath, cfg.keyStorePassword),
                        (cfg.keyStorePassword == null ? "" : cfg.keyStorePassword).toCharArray());
                keys = kmf.getKeyManagers();
            }
            final SSLContext ctx = SSLContext.getInstance("TLS");
            ctx.init(keys, trust, new SecureRandom());
            return ctx;
        } catch (GraphQLException e) {
            throw e;
        } catch (Exception e) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                    "Cannot set up TLS from the configured key/trust store: " + describe(e), null, e);
        }
    }

    private static KeyStore load(final String path, final String password) throws Exception {
        final KeyStore ks = KeyStore.getInstance(KeyStore.getDefaultType());
        try (InputStream in = new FileInputStream(path.trim())) {
            ks.load(in, password == null || password.isEmpty() ? null : password.toCharArray());
        } catch (IOException e) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                    "Cannot read the store '" + path.trim() + "': " + describe(e), null, e);
        }
        return ks;
    }

    /** Accepts any certificate and any host name. Only reachable when "Validate Server Certificate" is off. */
    private static final class TrustEverything extends X509ExtendedTrustManager {
        @Override
        public void checkClientTrusted(final X509Certificate[] chain, final String authType) {
        }

        @Override
        public void checkServerTrusted(final X509Certificate[] chain, final String authType) {
        }

        @Override
        public void checkClientTrusted(final X509Certificate[] chain, final String authType, final java.net.Socket socket) {
        }

        @Override
        public void checkServerTrusted(final X509Certificate[] chain, final String authType, final java.net.Socket socket) {
        }

        @Override
        public void checkClientTrusted(final X509Certificate[] chain, final String authType, final SSLEngine engine) {
        }

        @Override
        public void checkServerTrusted(final X509Certificate[] chain, final String authType, final SSLEngine engine) {
        }

        @Override
        public X509Certificate[] getAcceptedIssuers() {
            return new X509Certificate[0];
        }
    }

    // ------------------------------------------------------------------ OAuth

    // A token is kept in the shared state as Object[] {String token, Long expiresAtMs}: plain JDK types.

    private static void forgetToken(final GraphQLConfig cfg) {
        cfg.shared.remove("graphql.token:" + cfg.cacheKey());
    }

    private static String accessToken(final GraphQLConfig cfg) throws GraphQLException {
        synchronized (lock(cfg)) {
            return fetchToken(cfg);
        }
    }

    private static String fetchToken(final GraphQLConfig cfg) throws GraphQLException {
        final String key = "graphql.token:" + cfg.cacheKey();
        final Object cached = cfg.shared.get(key);
        if (cached instanceof Object[] && System.currentTimeMillis() < (Long) ((Object[]) cached)[1]) {
            return (String) ((Object[]) cached)[0];
        }
        final StringBuilder form = new StringBuilder("grant_type=client_credentials");
        try {
            if (!GraphQLConfig.blank(cfg.oauthScope)) {
                form.append("&scope=").append(URLEncoder.encode(cfg.oauthScope.trim(), "UTF-8"));
            }
            if (!GraphQLConfig.blank(cfg.oauthClientId)) {
                form.append("&client_id=").append(URLEncoder.encode(cfg.oauthClientId.trim(), "UTF-8"));
            }
            if (!GraphQLConfig.blank(cfg.oauthClientSecret)) {
                form.append("&client_secret=").append(URLEncoder.encode(cfg.oauthClientSecret.trim(), "UTF-8"));
            }
            final HttpRequest request = HttpRequest.newBuilder(URI.create(cfg.oauthTokenUrl.trim()))
                    .timeout(Duration.ofMillis(Math.max(1000, cfg.requestTimeoutMs)))
                    .header("Content-Type", "application/x-www-form-urlencoded")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(form.toString())).build();
            final HttpResponse<String> response = clientFor(cfg).send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            if (response.statusCode() >= 300) {
                throw new GraphQLException(GraphQLException.AUTH_FAILED,
                        "The OAuth token endpoint answered HTTP " + response.statusCode(), response.body(), null);
            }
            final Object parsed = GraphQLJson.parse(response.body());
            final Object token = parsed instanceof Map ? ((Map<?, ?>) parsed).get("access_token") : null;
            if (!(token instanceof String) || ((String) token).isEmpty()) {
                throw new GraphQLException(GraphQLException.AUTH_FAILED, "The OAuth token response has no access_token");
            }
            long lifetime = 300;
            final Object expires = ((Map<?, ?>) parsed).get("expires_in");
            if (expires instanceof Number) {
                lifetime = ((Number) expires).longValue();
            }
            // renew a little early so a token never expires on the wire
            final long keepMs = Math.max(1000, lifetime * 1000L - 30000L);
            cfg.shared.put(key, new Object[] {token, Long.valueOf(System.currentTimeMillis() + keepMs)});
            return (String) token;
        } catch (GraphQLException e) {
            throw e;
        } catch (GraphQLJson.JsonException e) {
            throw new GraphQLException(GraphQLException.AUTH_FAILED, "The OAuth token response is not JSON: " + e.getMessage(), null, e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new GraphQLException(GraphQLException.CANCELLED, "The request was interrupted", null, e);
        } catch (Exception e) {
            throw new GraphQLException(GraphQLException.AUTH_FAILED, "Cannot get an OAuth token: " + describe(e), null, e);
        }
    }

    // ------------------------------------------------------------------- pool

    private static ThreadPoolExecutor newPool() {
        final ThreadPoolExecutor pool = new ThreadPoolExecutor(8, 8, 30, TimeUnit.SECONDS, new LinkedBlockingQueue<Runnable>(),
                new java.util.concurrent.ThreadFactory() {
                    private int n;

                    @Override
                    public synchronized Thread newThread(final Runnable r) {
                        final Thread t = new Thread(r, "graphql-connector-" + (++n));
                        t.setDaemon(true);
                        return t;
                    }
                });
        pool.allowCoreThreadTimeOut(true);
        return pool;
    }
}
