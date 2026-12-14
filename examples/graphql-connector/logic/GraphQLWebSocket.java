package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

/**
 * One GraphQL subscription over a WebSocket, speaking the {@code graphql-transport-ws} protocol:
 * connection_init / connection_ack, subscribe, next, error, complete, and ping answered with pong.
 */
final class GraphQLWebSocket implements WebSocket.Listener {
    static final String PROTOCOL = "graphql-transport-ws";

    /** Receives what the server sends; called on the WebSocket's thread, so keep it quick. */
    interface Handler {
        /** The {@code payload} of a {@code next} message: {"data":...,"errors":...}. */
        void onNext(String payloadJson);

        /** The subscription or connection ended; {@code error} is true when it did not end normally. */
        void onClosed(String reason, boolean error);
    }

    private final Handler handler;
    private final String subscribeMessage;
    private final StringBuilder partial = new StringBuilder();
    private volatile WebSocket socket;
    private volatile boolean closed;
    private CompletableFuture<?> sendTail = CompletableFuture.completedFuture(null);

    private GraphQLWebSocket(final Handler handler, final String subscribeMessage) {
        this.handler = handler;
        this.subscribeMessage = subscribeMessage;
    }

    /** Opens the connection and starts the subscription; returns once the handshake succeeded. */
    static GraphQLWebSocket open(final GraphQLConfig cfg, final String query, final String variablesJson,
            final String operationName, final Handler handler) throws GraphQLException {
        cfg.validate();
        final GraphQLRequest request = new GraphQLRequest(query, variablesJson, operationName, null, 0, true);
        final String payload = request.toJson();
        final GraphQLWebSocket session = new GraphQLWebSocket(handler,
                "{\"id\":\"1\",\"type\":\"subscribe\",\"payload\":" + payload + "}");
        final HttpClient client = GraphQLTransport.clientFor(cfg);
        final WebSocket.Builder builder = client.newWebSocketBuilder()
                .subprotocols(PROTOCOL)
                .connectTimeout(Duration.ofMillis(Math.max(1000, cfg.connectTimeoutMs)));
        for (Map.Entry<String, String> h : GraphQLTransport.connectionHeaders(cfg).entrySet()) {
            builder.header(h.getKey(), h.getValue());
        }
        try {
            session.socket = builder.buildAsync(URI.create(cfg.webSocketUrl()), session)
                    .get(Math.max(1000, cfg.connectTimeoutMs) + 2000L, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new GraphQLException(GraphQLException.CANCELLED, "Interrupted while connecting", null, e);
        } catch (TimeoutException e) {
            throw new GraphQLException(GraphQLException.TIMEOUT, "Connecting to " + cfg.webSocketUrl() + " timed out", null, e);
        } catch (ExecutionException e) {
            final Throwable cause = e.getCause() == null ? e : e.getCause();
            throw new GraphQLException(GraphQLException.CONNECTION_FAILED,
                    "Cannot open " + cfg.webSocketUrl() + ": " + cause, null, cause);
        } catch (IllegalArgumentException e) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED, "Invalid WebSocket address: " + e.getMessage(), null, e);
        }
        return session;
    }

    /** Stops the subscription and closes the connection. */
    void close() {
        closed = true;
        final WebSocket ws = socket;
        if (ws != null && !ws.isOutputClosed()) {
            send("{\"id\":\"1\",\"type\":\"complete\"}");
            ws.sendClose(WebSocket.NORMAL_CLOSURE, "done");
        }
    }

    // ------------------------------------------------------------- Listener

    @Override
    public void onOpen(final WebSocket webSocket) {
        socket = webSocket;
        webSocket.request(1);
        send("{\"type\":\"connection_init\",\"payload\":{}}");
    }

    @Override
    public CompletionStage<?> onText(final WebSocket webSocket, final CharSequence data, final boolean last) {
        partial.append(data);
        if (last) {
            final String message = partial.toString();
            partial.setLength(0);
            handle(message);
        }
        webSocket.request(1);
        return null;
    }

    @Override
    public CompletionStage<?> onClose(final WebSocket webSocket, final int statusCode, final String reason) {
        finish("closed by the server (" + statusCode + (reason == null || reason.isEmpty() ? "" : " " + reason) + ")",
                statusCode != WebSocket.NORMAL_CLOSURE);
        return null;
    }

    @Override
    public void onError(final WebSocket webSocket, final Throwable error) {
        finish("connection error: " + error, true);
    }

    private void handle(final String message) {
        final Map<String, String> m;
        try {
            m = GraphQLJson.rawMembers(message);
        } catch (GraphQLJson.JsonException e) {
            finish("the server sent an invalid message: " + e.getMessage(), true);
            return;
        }
        final String type = unquote(m.get("type"));
        if (type == null) {
            return;
        }
        switch (type) {
            case "connection_ack":
                send(subscribeMessage);
                break;
            case "ping":
                send("{\"type\":\"pong\"}");
                break;
            case "next":
                if (m.get("payload") != null) {
                    handler.onNext(m.get("payload"));
                }
                break;
            case "error":
                finish("the server rejected the subscription: " + m.get("payload"), true);
                break;
            case "complete":
                finish("the server completed the subscription", false);
                break;
            default:
                break;                       // pong and unknown messages need no answer
        }
    }

    private void finish(final String reason, final boolean error) {
        if (closed) {
            return;
        }
        closed = true;
        final WebSocket ws = socket;
        if (ws != null && !ws.isOutputClosed()) {
            ws.sendClose(WebSocket.NORMAL_CLOSURE, "bye");
        }
        handler.onClosed(reason, error);
    }

    /** WebSocket allows one send at a time, so sends are chained. */
    private synchronized void send(final String text) {
        final WebSocket ws = socket;
        if (ws == null) {
            return;
        }
        sendTail = sendTail.handle((v, e) -> null).thenCompose(v -> ws.sendText(text, true));
    }

    private static String unquote(final String rawJsonString) {
        if (rawJsonString == null) {
            return null;
        }
        try {
            final Object value = GraphQLJson.parse(rawJsonString);
            return value instanceof String ? (String) value : null;
        } catch (GraphQLJson.JsonException e) {
            return null;
        }
    }
}
