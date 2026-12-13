package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

import org.genxdm.Model;
import org.genxdm.ProcessingContext;
import org.genxdm.io.FragmentBuilder;
import org.osgi.framework.BundleContext;
import org.osgi.framework.FrameworkUtil;
import org.osgi.framework.ServiceReference;

import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.EventSource;
import com.tibco.bw.runtime.annotation.Property;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;
@@RESOURCE_IMPORT@@

/**
 * GraphQL subscription event source.
 * Uses WebSocket (graphql-transport-ws) when wsEndpoint is configured, otherwise polls HTTP.
 */
public class @@ACTIVITY_NAME@@EventSource<N> extends EventSource<N> implements @@PALETTE_UPPER@@Constants {

    @Property
    public @@ACTIVITY_NAME@@ activityConfig;

    private volatile boolean started;
    private Thread worker;
    private final AtomicBoolean wsRunning = new AtomicBoolean(false);

    @Override
    public void init(final EventSource.EventSourceKind kind) throws ActivityLifecycleFault { }

    @Override
    public void start() throws ActivityLifecycleFault {
        started = true;
        worker = new Thread(new Runnable() { @Override public void run() { runLoop(); } },
                "GraphQLSubscription-" + eventSourceContext.getEventSourceName());
        worker.setDaemon(true);
        worker.start();
    }

    @Override
    public void stop() {
        started = false;
        wsRunning.set(false);
        if (worker != null) { worker.interrupt(); worker = null; }
    }

    @Override
    public void destroy() { stop(); }

    @Override
    public boolean isStarted() { return started; }

    private void runLoop() {
        while (started) {
            try {
                @@RESOURCE_CLASS@@ conn = resolveConnection();
                GraphQLSupport.Config cfg = toConfig(conn);
                GraphQLSupport.applyBwSslClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
            GraphQLSupport.applyHttpClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
                String query = safe(activityConfig == null ? "" : activityConfig.getQuery());
                if (query.trim().isEmpty()) query = "subscription { __typename }";
                String variables = safe(activityConfig == null ? "{}" : activityConfig.getVariablesJson());
                if (variables.trim().isEmpty()) variables = "{}";
                String op = safe(activityConfig == null ? "" : activityConfig.getOperationName());
                long pollMs = Math.max(1000, parseLong(activityConfig == null ? "5000" : activityConfig.getPollingIntervalMs(), 5000));
                long reconnectMs = Math.max(500, parseLong(activityConfig == null ? "3000" : activityConfig.getReconnectDelayMs(), 3000));

                if (cfg.useWebSocket) {
                    GraphQLSupport support = new GraphQLSupport(cfg);
                    runWebSocket(cfg, support.wsEndpointUrl(), query, variables, op, reconnectMs);
                } else {
                    runPolling(cfg, query, variables, op, pollMs);
                }
            } catch (InterruptedException e) {
                return;
            } catch (Exception e) {
                System.err.println("[palettekit] GraphQL subscription failed: " + e);
                sleepQuiet(3000);
            }
        }
    }

    private void runPolling(GraphQLSupport.Config cfg, String query, String variables, String op, long pollMs) throws Exception {
        GraphQLSupport support = new GraphQLSupport(cfg);
        while (started) {
            GraphQLSupport.GraphQLResponse response = support.execute(query, variables, op, "{}", 0);
            emit(response);
            Thread.sleep(pollMs);
        }
    }

    private void runWebSocket(final GraphQLSupport.Config cfg, String wsUrl, final String query, final String variables, final String op, long reconnectMs) throws Exception {
        wsRunning.set(true);
        final CountDownLatch done = new CountDownLatch(1);
        HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofMillis(Math.max(1000, cfg.connectionTimeoutMs))).build();
        WebSocket.Builder wb = client.newWebSocketBuilder();
        // auth header for WS handshake where supported
        if ("BEARER_TOKEN".equalsIgnoreCase(safe(cfg.authType)) && !safe(cfg.bearerToken).isEmpty()) {
            wb.header("Authorization", "Bearer " + cfg.bearerToken.trim());
        } else if ("API_KEY".equalsIgnoreCase(safe(cfg.authType)) && !safe(cfg.apiKeyValue).isEmpty()) {
            wb.header(safe(cfg.apiKeyHeaderName).isEmpty() ? "X-API-Key" : cfg.apiKeyHeaderName.trim(), cfg.apiKeyValue.trim());
        }
        wb.buildAsync(URI.create(wsUrl), new WebSocket.Listener() {
            private final StringBuilder buf = new StringBuilder();
            @Override public void onOpen(WebSocket webSocket) {
                webSocket.request(1);
                webSocket.sendText("{\"type\":\"connection_init\"}", true);
                String payload = "{\"query\":" + GraphQLSupport.jsonQuote(query) + ",\"variables\":" + (variables == null || variables.trim().isEmpty() ? "{}" : variables.trim())
                        + (op != null && !op.trim().isEmpty() ? ",\"operationName\":" + GraphQLSupport.jsonQuote(op) : "") + "}";
                webSocket.sendText("{\"id\":\"1\",\"type\":\"subscribe\",\"payload\":" + payload + "}", true);
            }
            @Override public CompletionStage<?> onText(WebSocket webSocket, CharSequence data, boolean last) {
                buf.append(data);
                if (last) {
                    String msg = buf.toString(); buf.setLength(0);
                    String type = GraphQLSupport.extractJsonString(msg, "type");
                    if ("next".equals(type)) {
                        String payload = GraphQLSupport.extractJsonValue(msg, "payload");
                        GraphQLSupport.GraphQLResponse r = GraphQLSupport.parseResponse(200, payload == null ? "{}" : payload);
                        try { emit(r); } catch (Exception e) { System.err.println("[palettekit] GraphQL subscription emit failed: " + e); }
                    } else if ("complete".equals(type) || "error".equals(type)) {
                        wsRunning.set(false); done.countDown(); webSocket.sendClose(WebSocket.NORMAL_CLOSURE, "done");
                    }
                }
                webSocket.request(1);
                return null;
            }
            @Override public CompletionStage<?> onClose(WebSocket webSocket, int statusCode, String reason) {
                wsRunning.set(false); done.countDown(); return null;
            }
            @Override public void onError(WebSocket webSocket, Throwable error) {
                wsRunning.set(false); done.countDown();
            }
        });
        while (started && wsRunning.get()) {
            if (done.await(1, java.util.concurrent.TimeUnit.SECONDS)) break;
        }
        if (started) Thread.sleep(reconnectMs);
    }

    private void emit(GraphQLSupport.GraphQLResponse response) {
        if (response == null) return;
        eventSourceContext.newEvent(buildOutput(response));
    }

    private GraphQLSupport.Config toConfig(@@RESOURCE_CLASS@@ conn) {
        GraphQLSupport.Config cfg = new GraphQLSupport.Config();
        if (conn == null) return cfg;
        cfg.scheme = safe(conn.getScheme());
        cfg.host = safe(conn.getHost());
        cfg.port = conn.getPort() > 0 ? conn.getPort() : 443;
        cfg.basePath = safe(conn.getBasePath());
        cfg.endpointPath = safe(conn.getEndpointPath());
        cfg.useWebSocket = conn.getUseWebSocket();
        cfg.wsPath = safe(conn.getWsPath());
        cfg.connectionTimeoutMs = conn.getConnectionTimeoutMs() > 0 ? conn.getConnectionTimeoutMs() : 10000;
        cfg.requestTimeoutMs = conn.getRequestTimeoutMs() > 0 ? conn.getRequestTimeoutMs() : 30000;
        cfg.enableSsl = conn.getEnableSsl();
        cfg.validateServerCertificate = conn.getValidateServerCertificate();
        cfg.authType = safe(conn.getAuthType());
        cfg.username = safe(conn.getUsername());
        cfg.password = safe(conn.getPassword());
        cfg.bearerToken = safe(conn.getBearerToken());
        cfg.apiKeyHeaderName = safe(conn.getApiKeyHeaderName());
        cfg.apiKeyValue = safe(conn.getApiKeyValue());
        cfg.oauthTokenUrl = safe(conn.getOauthTokenUrl());
        cfg.oauthClientId = safe(conn.getOauthClientId());
        cfg.oauthClientSecret = safe(conn.getOauthClientSecret());
        cfg.oauthScope = safe(conn.getOauthScope());
        cfg.defaultHeadersJson = safe(conn.getDefaultHeadersJson());
        cfg.followRedirects = conn.getFollowRedirects();
        cfg.maxRetries = Math.max(0, conn.getMaxRetries());
        cfg.retryBackoffMs = Math.max(0, conn.getRetryBackoffMs());
        cfg.proxyHost = safe(conn.getProxyHost());
        cfg.proxyPort = conn.getProxyPort();
        cfg.enableRequestLogging = conn.getEnableRequestLogging();
        cfg.httpClientResourceName = safe(conn.getHttpClient());
        return cfg;
    }


    private @@RESOURCE_CLASS@@ resolveConnection() {
        String name = activityConfig == null ? null : activityConfig.@@RESOURCE_PROPERTY_GETTER@@();
        if (name == null || name.trim().isEmpty()) return null;
        try {
            BundleContext ctx = FrameworkUtil.getBundle(getClass()).getBundleContext();
            if (ctx == null) return null;
            ServiceReference<?>[] refs = ctx.getServiceReferences(@@RESOURCE_CLASS@@.class.getName(), "(resource.name=" + name.trim() + ")");
            if (refs == null || refs.length == 0) return null;
            Object svc = ctx.getService(refs[0]);
            return (svc instanceof @@RESOURCE_CLASS@@) ? (@@RESOURCE_CLASS@@) svc : null;
        } catch (Exception e) {
            return null;
        }
    }

    private N buildOutput(final GraphQLSupport.GraphQLResponse response) {
        final ProcessingContext<N> pc = eventSourceContext.getXMLProcessingContext();
        final Model<N> model = pc.getModel();
        final FragmentBuilder<N> b = pc.newFragmentBuilder();
        final String ns = eventSourceContext.getEventSourceOutputType().getTargetNamespace();
        b.startDocument(null, "xml");
        b.startElement(ns, "@@ACTIVITY_NAME@@Output", "ns0");
        element(b, "eventId", String.valueOf(System.currentTimeMillis()));
        element(b, "dataJson", response.dataJson == null ? "null" : response.dataJson);
        element(b, "errorsJson", response.errorsJson == null ? "" : response.errorsJson);
        element(b, "payloadJson", response.body == null ? "" : response.body);
        b.endElement();
        b.endDocument();
        return model.getFirstChildElement(b.getNode());
    }

    private void element(final FragmentBuilder<N> b, final String name, final String value) {
        b.startElement("", name, "");
        b.text(value == null ? "" : value);
        b.endElement();
    }

    private void sleepQuiet(long ms) { try { Thread.sleep(ms); } catch (InterruptedException ie) { Thread.currentThread().interrupt(); } }
    private static long parseLong(String v, long d) { try { return Long.parseLong(v == null ? "" : v.trim()); } catch (Exception e) { return d; } }
    private static String safe(String v) { return v == null ? "" : v; }
}
