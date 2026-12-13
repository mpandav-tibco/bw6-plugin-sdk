package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Enterprise-grade GraphQL transport support for BW6 GraphQL connector activities.
 */
public class GraphQLSupport {

    public static final class Config {
        public String scheme = "HTTPS";
        public String host = "";
        public int port = 443;
        public String basePath = "";
        public String endpointPath = "/graphql";
        public boolean useWebSocket = false;
        public String wsPath = "/graphql";
        public int connectionTimeoutMs = 10000;
        public int requestTimeoutMs = 30000;
        public boolean enableSsl = true;
        public boolean validateServerCertificate = true;
        public String sslClient = "";
        public String authType = "NONE";
        public String username = "";
        public String password = "";
        public String bearerToken = "";
        public String apiKeyHeaderName = "X-API-Key";
        public String apiKeyValue = "";
        public String oauthTokenUrl = "";
        public String oauthClientId = "";
        public String oauthClientSecret = "";
        public String oauthScope = "";
        public String defaultHeadersJson = "{}";
        public boolean followRedirects = true;
        public int maxRetries = 0;
        public int retryBackoffMs = 500;
        public String proxyHost = "";
        public int proxyPort = 0;
        // Optional native BW HTTP Client shared resource
        public String httpClientResourceName = "";
        public boolean enableRequestLogging = false;
        // Resolved from BW SSL Client SR (preferred BW6 pattern)
        public javax.net.ssl.SSLContext sslContext;
        public javax.net.ssl.HostnameVerifier hostnameVerifier;
    }

    public static final class GraphQLResponse {
        public int statusCode;
        public String body = "";
        public String dataJson = "null";
        public String errorsJson = "";
        public String extensionsJson = "";
        public boolean hasErrors;
    }

    private final Config cfg;
    private final HttpClient client;

    public GraphQLSupport(Config cfg) {
        this.cfg = cfg == null ? new Config() : cfg;
        HttpClient.Builder b = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(Math.max(1000, this.cfg.connectionTimeoutMs)))
                .followRedirects(this.cfg.followRedirects ? HttpClient.Redirect.NORMAL : HttpClient.Redirect.NEVER);
        // SSL/TLS: prefer BW SSL Client SR (IdentityTrust/SSLContext) when configured.
        try {
            javax.net.ssl.SSLContext effectiveSsl = this.cfg.sslContext;
            if (effectiveSsl == null && !this.cfg.validateServerCertificate) {
                // Dev-only fallback when no BW SSL Client SR is configured.
                javax.net.ssl.TrustManager[] trustAll = new javax.net.ssl.TrustManager[] {
                    new javax.net.ssl.X509TrustManager() {
                        public java.security.cert.X509Certificate[] getAcceptedIssuers() { return new java.security.cert.X509Certificate[0]; }
                        public void checkClientTrusted(java.security.cert.X509Certificate[] certs, String authType) { }
                        public void checkServerTrusted(java.security.cert.X509Certificate[] certs, String authType) { }
                    }
                };
                effectiveSsl = javax.net.ssl.SSLContext.getInstance("TLS");
                effectiveSsl.init(null, trustAll, new java.security.SecureRandom());
            }
            if (effectiveSsl != null) {
                b.sslContext(effectiveSsl);
                javax.net.ssl.SSLParameters sslParams = effectiveSsl.getDefaultSSLParameters();
                // BW6-like hostname verification behavior: HTTPS endpoint identification when validation enabled.
                if (this.cfg.enableSsl && this.cfg.validateServerCertificate) {
                    sslParams.setEndpointIdentificationAlgorithm("HTTPS");
                } else {
                    sslParams.setEndpointIdentificationAlgorithm(null);
                }
                b.sslParameters(sslParams);
            }
        } catch (Exception ignore) {
            // fall back to default SSL context
        }
        this.client = b.build();
    }

    public String endpointUrl() {
        String scheme = safe(cfg.scheme).trim().isEmpty() ? (cfg.enableSsl ? "https" : "http") : cfg.scheme.trim().toLowerCase();
        String host = safe(cfg.host).trim();
        int port = cfg.port > 0 ? cfg.port : ("https".equals(scheme) ? 443 : 80);
        String base = normalizePath(cfg.basePath);
        String path = normalizePath(cfg.endpointPath);
        if (path.isEmpty()) path = "/graphql";
        return scheme + "://" + host + ":" + port + base + path;
    }

    public String wsEndpointUrl() {
        String scheme = safe(cfg.scheme).trim().toLowerCase();
        String wsScheme = "https".equals(scheme) || cfg.enableSsl ? "wss" : "ws";
        String host = safe(cfg.host).trim();
        int port = cfg.port > 0 ? cfg.port : ("wss".equals(wsScheme) ? 443 : 80);
        String base = normalizePath(cfg.basePath);
        String path = normalizePath(cfg.wsPath);
        if (path.isEmpty()) path = normalizePath(cfg.endpointPath);
        if (path.isEmpty()) path = "/graphql";
        return wsScheme + "://" + host + ":" + port + base + path;
    }

    private static String normalizePath(String p) {
        String s = safe(p).trim();
        if (s.isEmpty()) return "";
        if (!s.startsWith("/")) s = "/" + s;
        if (s.endsWith("/") && s.length() > 1) s = s.substring(0, s.length() - 1);
        return s;
    }

    public GraphQLResponse execute(String query, String variablesJson, String operationName, String headersJson, int timeoutOverrideMs) throws Exception {
        if (safe(cfg.host).trim().isEmpty()) {
            throw new IOException("GraphQL host is not configured in GraphQL Client shared resource");
        }
        if (query == null || query.trim().isEmpty()) {
            throw new IOException("GraphQL query is required");
        }
        String body = buildRequestBody(query, variablesJson, operationName);
        int attempts = Math.max(1, cfg.maxRetries + 1);
        Exception last = null;
        for (int i = 0; i < attempts; i++) {
            try {
                HttpRequest.Builder rb = HttpRequest.newBuilder()
                        .uri(URI.create(endpointUrl()))
                        .timeout(Duration.ofMillis(timeoutOverrideMs > 0 ? timeoutOverrideMs : Math.max(1000, cfg.requestTimeoutMs)))
                        .header("Content-Type", "application/json")
                        .header("Accept", "application/graphql-response+json, application/json")
                        .header("User-Agent", "TIBCO-BW-GraphQL-Connector/1.0")
                        .POST(HttpRequest.BodyPublishers.ofString(body));
                applyAuth(rb);
                applyHeaders(rb, cfg.defaultHeadersJson);
                applyHeaders(rb, headersJson);
                HttpResponse<String> resp = client.send(rb.build(), HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
                GraphQLResponse out = parseResponse(resp.statusCode(), resp.body() == null ? "" : resp.body());
                if (resp.statusCode() >= 500 && i + 1 < attempts) {
                    sleepBackoff(i);
                    continue;
                }
                return out;
            } catch (Exception e) {
                last = e;
                if (i + 1 < attempts) sleepBackoff(i); else throw e;
            }
        }
        throw last == null ? new IOException("GraphQL request failed") : last;
    }

    private void sleepBackoff(int attempt) {
        try { Thread.sleep((long) Math.max(0, cfg.retryBackoffMs) * (attempt + 1)); } catch (InterruptedException ie) { Thread.currentThread().interrupt(); }
    }

    private void applyAuth(HttpRequest.Builder rb) throws Exception {
        String type = safe(cfg.authType).trim().toUpperCase();
        if ("BASIC".equals(type)) {
            String token = Base64.getEncoder().encodeToString((safe(cfg.username) + ":" + safe(cfg.password)).getBytes(StandardCharsets.UTF_8));
            rb.header("Authorization", "Basic " + token);
        } else if ("BEARER_TOKEN".equals(type) && !safe(cfg.bearerToken).isEmpty()) {
            rb.header("Authorization", "Bearer " + safe(cfg.bearerToken).trim());
        } else if ("API_KEY".equals(type) && !safe(cfg.apiKeyValue).isEmpty()) {
            rb.header(safe(cfg.apiKeyHeaderName).isEmpty() ? "X-API-Key" : cfg.apiKeyHeaderName.trim(), cfg.apiKeyValue.trim());
        } else if ("OAUTH2_CLIENT_CREDENTIALS".equals(type)) {
            String token = fetchOAuthToken();
            if (!token.isEmpty()) rb.header("Authorization", "Bearer " + token);
        }
    }

    private String fetchOAuthToken() throws Exception {
        if (safe(cfg.oauthTokenUrl).isEmpty()) throw new IOException("OAuth Token URL is required for OAUTH2_CLIENT_CREDENTIALS");
        StringBuilder form = new StringBuilder();
        form.append("grant_type=client_credentials");
        if (!safe(cfg.oauthScope).isEmpty()) form.append("&scope=").append(URLEncoder.encode(cfg.oauthScope.trim(), "UTF-8"));
        if (!safe(cfg.oauthClientId).isEmpty()) form.append("&client_id=").append(URLEncoder.encode(cfg.oauthClientId.trim(), "UTF-8"));
        if (!safe(cfg.oauthClientSecret).isEmpty()) form.append("&client_secret=").append(URLEncoder.encode(cfg.oauthClientSecret.trim(), "UTF-8"));
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(cfg.oauthTokenUrl.trim()))
                .timeout(Duration.ofMillis(Math.max(1000, cfg.requestTimeoutMs)))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(form.toString()))
                .build();
        HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (resp.statusCode() >= 300) throw new IOException("OAuth token request failed: HTTP " + resp.statusCode());
        String token = extractJsonString(resp.body(), "access_token");
        if (token.isEmpty()) throw new IOException("OAuth token response missing access_token");
        return token;
    }

    private void applyHeaders(HttpRequest.Builder rb, String headersJson) {
        Map<String, String> headers = parseFlatJsonObject(headersJson);
        for (Map.Entry<String, String> e : headers.entrySet()) {
            if (e.getKey() != null && !e.getKey().trim().isEmpty()) rb.header(e.getKey().trim(), e.getValue() == null ? "" : e.getValue());
        }
    }

    public static String buildRequestBody(String query, String variablesJson, String operationName) {
        StringBuilder sb = new StringBuilder();
        sb.append("{\"query\":").append(jsonQuote(query));
        if (variablesJson != null && !variablesJson.trim().isEmpty()) sb.append(",\"variables\":").append(variablesJson.trim());
        if (operationName != null && !operationName.trim().isEmpty()) sb.append(",\"operationName\":").append(jsonQuote(operationName.trim()));
        sb.append("}");
        return sb.toString();
    }

    public static GraphQLResponse parseResponse(int status, String body) {
        GraphQLResponse r = new GraphQLResponse();
        r.statusCode = status;
        r.body = body == null ? "" : body;
        r.dataJson = extractJsonValue(r.body, "data");
        r.errorsJson = extractJsonValue(r.body, "errors");
        r.extensionsJson = extractJsonValue(r.body, "extensions");
        r.hasErrors = r.errorsJson != null && !r.errorsJson.isEmpty() && !"null".equals(r.errorsJson);
        if (r.dataJson == null || r.dataJson.isEmpty()) r.dataJson = "null";
        return r;
    }

    public static Map<String, String> parseFlatJsonObject(String json) {
        Map<String, String> out = new LinkedHashMap<String, String>();
        if (json == null) return out;
        String s = json.trim();
        if (!s.startsWith("{") || !s.endsWith("}")) return out;
        int i = 1;
        while (i < s.length() - 1) {
            i = skipWs(s, i);
            if (i >= s.length() - 1 || s.charAt(i) == '}') break;
            if (s.charAt(i) != '"') { i++; continue; }
            int[] k = readString(s, i);
            String key = k == null ? null : s.substring(k[0] + 1, k[1] - 1);
            i = k == null ? i + 1 : k[1];
            i = skipWs(s, i);
            if (i < s.length() && s.charAt(i) == ':') i++;
            i = skipWs(s, i);
            int[] v = readValue(s, i);
            if (v == null) break;
            String raw = s.substring(v[0], v[1]).trim();
            out.put(key, unquoteJsonValue(raw));
            i = v[1];
            i = skipWs(s, i);
            if (i < s.length() && s.charAt(i) == ',') i++;
        }
        return out;
    }

    private static String unquoteJsonValue(String raw) {
        if (raw == null) return "";
        raw = raw.trim();
        if (raw.startsWith("\"") && raw.endsWith("\"") && raw.length() >= 2) {
            return raw.substring(1, raw.length() - 1).replace("\\\"", "\"").replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t").replace("\\\\", "\\");
        }
        if ("null".equals(raw)) return "";
        return raw;
    }
    private static int[] readString(String s, int i) {
        if (i >= s.length() || s.charAt(i) != '"') return null;
        int j = i + 1; boolean esc = false;
        while (j < s.length()) {
            char c = s.charAt(j);
            if (esc) { esc = false; j++; continue; }
            if (c == '\\') { esc = true; j++; continue; }
            if (c == '"') return new int[]{i, j + 1};
            j++;
        }
        return null;
    }
    private static int[] readValue(String s, int i) {
        if (i >= s.length()) return null;
        char c = s.charAt(i);
        if (c == '"') return readString(s, i);
        if (c == '{' || c == '[') return readComposite(s, i, c == '{' ? '}' : ']');
        int j = i;
        while (j < s.length()) {
            char cj = s.charAt(j);
            if (cj == ',' || cj == '}' || cj == ']' || Character.isWhitespace(cj)) break;
            j++;
        }
        return j > i ? new int[]{i, j} : null;
    }
    private static int[] readComposite(String s, int i, char close) {
        int depth = 0; boolean inStr = false; boolean esc = false;
        for (int j = i; j < s.length(); j++) {
            char c = s.charAt(j);
            if (inStr) { if (esc) esc = false; else if (c == '\\') esc = true; else if (c == '"') inStr = false; continue; }
            if (c == '"') { inStr = true; continue; }
            if (c == s.charAt(i)) depth++; else if (c == close) { depth--; if (depth == 0) return new int[]{i, j + 1}; }
        }
        return null;
    }
    private static int skipWs(String s, int i) { while (i < s.length() && Character.isWhitespace(s.charAt(i))) i++; return i; }
    public static String extractJsonString(String json, String key) { String v = extractJsonValue(json, key); return v == null ? "" : unquoteJsonValue(v); }
    public static String extractJsonValue(String json, String key) {
        if (json == null) return null;
        String needle = "\"" + key + "\"";
        int i = json.indexOf(needle);
        while (i >= 0) {
            int c = json.indexOf(':', i + needle.length());
            if (c < 0) return null;
            int v = skipWs(json, c + 1);
            int[] r = readValue(json, v);
            if (r != null) return json.substring(r[0], r[1]).trim();
            i = json.indexOf(needle, i + needle.length());
        }
        return null;
    }
    public static String jsonQuote(String value) {
        if (value == null) return "null";
        StringBuilder sb = new StringBuilder("\"");
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"': sb.append("\\\""); break;
                case '\\': sb.append("\\\\"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                case '\b': sb.append("\\b"); break;
                case '\f': sb.append("\\f"); break;
                default: if (c < 0x20) sb.append(String.format("\\u%04x", (int) c)); else sb.append(c);
            }
        }
        sb.append('"');
        return sb.toString();
    }
    /**
     * Resolve BW SSL Client shared resource (Trinity) and apply its SSLContext.
     * Uses BW6-native IdentityTrust when configured. Reflection avoids hard OSGi import dependency.
     */
    public static void applyBwSslClient(Config cfg, org.osgi.framework.BundleContext ctx) {
        if (cfg == null || ctx == null) return;
        String name = cfg.sslClient == null ? "" : cfg.sslClient.trim();
        if (name.isEmpty()) return;
        try {
            String className = "com.tibco.bw.sharedresource.trinity.ssl.client.runtime.SSLClientResource";
            org.osgi.framework.ServiceReference<?>[] refs = ctx.getServiceReferences(className, "(name=" + name + ")");
            if (refs == null || refs.length == 0) {
                refs = ctx.getServiceReferences(className, "(service.pid=" + name + ")");
            }
            if (refs == null || refs.length == 0) {
                refs = ctx.getServiceReferences(className, "(resource.name=" + name + ")");
            }
            if (refs == null || refs.length == 0) {
                refs = ctx.getServiceReferences(className, null);
            }
            if (refs == null) return;
            for (org.osgi.framework.ServiceReference<?> ref : refs) {
                Object svc = ctx.getService(ref);
                if (svc == null) continue;
                if (!className.equals(svc.getClass().getName()) && !className.equals(svc.getClass().getSuperclass() == null ? "" : svc.getClass().getSuperclass().getName())) {
                    // still try by method presence
                }
                try {
                    java.lang.reflect.Method getName = svc.getClass().getMethod("getName");
                    Object n = getName.invoke(svc);
                    if (!(name.equals(String.valueOf(n)) || refs.length == 1)) continue;
                    java.lang.reflect.Method getIdentityTrust = svc.getClass().getMethod("getIdentityTrust");
                    Object it = getIdentityTrust.invoke(svc);
                    if (it != null) {
                        java.lang.reflect.Method getSsl = it.getClass().getMethod("getSSLContext");
                        Object sc = getSsl.invoke(it);
                        if (sc instanceof javax.net.ssl.SSLContext) cfg.sslContext = (javax.net.ssl.SSLContext) sc;
                        try {
                            java.lang.reflect.Method getHv = it.getClass().getMethod("getHostnameVerifier");
                            Object hv = getHv.invoke(it);
                            if (hv instanceof javax.net.ssl.HostnameVerifier) cfg.hostnameVerifier = (javax.net.ssl.HostnameVerifier) hv;
                        } catch (Throwable ignoreHv) { }
                    }
                    return;
                } catch (Throwable ignoreSvc) {
                    // try next ref
                }
            }
        } catch (Throwable ignore) {
            // leave cfg.sslContext null; fallback behavior applies
        }
    }

    /**
     * Reuses a native BW HTTP Client shared resource when one is selected.
     * Reflection keeps the connector free of a hard dependency on the HTTP
     * client API; any failure falls back to the connector's own settings.
     */
    public static void applyHttpClient(Config cfg, org.osgi.framework.BundleContext ctx) {
        if (cfg == null || ctx == null) return;
        String name = cfg.httpClientResourceName == null ? "" : cfg.httpClientResourceName.trim();
        if (name.isEmpty()) return;
        try {
            String className = "com.tibco.bw.sharedresource.http.api.client.HTTPClientConfiguration";
            org.osgi.framework.ServiceReference<?>[] refs = ctx.getServiceReferences(className, null);
            if (refs == null) return;
            for (org.osgi.framework.ServiceReference<?> ref : refs) {
                boolean match = false;
                for (String key : ref.getPropertyKeys()) {
                    if (name.equals(String.valueOf(ref.getProperty(key)))) { match = true; break; }
                }
                if (!match) continue;
                Object client = ctx.getService(ref);
                if (client == null) continue;
                try {
                    cfg.scheme = invokeString(client, "getScheme", cfg.scheme);
                    cfg.host = invokeString(client, "getHost", cfg.host);
                    cfg.port = invokeInt(client, "getPort", cfg.port);
                    cfg.connectionTimeoutMs = invokeInt(client, "getConnectionTimeout", cfg.connectionTimeoutMs);
                    cfg.requestTimeoutMs = invokeInt(client, "getSoTimeout", cfg.requestTimeoutMs);
                    cfg.followRedirects = invokeBoolean(client, "isAcceptRedirect", cfg.followRedirects);
                    cfg.maxRetries = invokeInt(client, "getRetryCount", cfg.maxRetries);
                    cfg.validateServerCertificate = true;
                } finally {
                    ctx.ungetService(ref);
                }
                return;
            }
        } catch (Throwable ignore) {
            // fall back to the connector configuration
        }
    }

    private static String invokeString(Object target, String method, String fallback) {
        try {
            Object value = target.getClass().getMethod(method).invoke(target);
            return value == null ? fallback : String.valueOf(value);
        } catch (Throwable t) {
            return fallback;
        }
    }

    private static int invokeInt(Object target, String method, int fallback) {
        try {
            Object value = target.getClass().getMethod(method).invoke(target);
            return value instanceof Number ? ((Number) value).intValue() : fallback;
        } catch (Throwable t) {
            return fallback;
        }
    }

    private static boolean invokeBoolean(Object target, String method, boolean fallback) {
        try {
            Object value = target.getClass().getMethod(method).invoke(target);
            return value instanceof Boolean ? ((Boolean) value) : fallback;
        } catch (Throwable t) {
            return fallback;
        }
    }

    private static String safe(String s) { return s == null ? "" : s; }
}
