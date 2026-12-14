package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Tests of the connector's pure Java parts (JSON, settings, HTTP transport) against a throw-away HTTP
 * server. No BW and no JUnit needed: run {@link #main}; it exits 1 on the first failed check.
 */
public final class GraphQLConnectorSelfTest {
    private static int checks;

    public static void main(final String[] args) throws Exception {
        json();
        result();
        request();
        config();
        transport();
        System.out.println("GraphQLConnectorSelfTest: " + checks + " checks passed");
    }

    // ---------------------------------------------------------------- JSON

    private static void json() {
        final Map<String, String> m = GraphQLJson.rawMembers(
                "{\"errors\":[{\"message\":\"x\",\"extensions\":{\"data\":\"WRONG\"}}],"
                        + " \"data\" : {\"a\":[1,2.5,{\"b\":null}],\"t\":\"say \\\"data\\\": hi\"}, \"extensions\":{}}");
        eq("raw data kept verbatim", "{\"a\":[1,2.5,{\"b\":null}],\"t\":\"say \\\"data\\\": hi\"}", m.get("data"));
        eq("raw errors kept verbatim", "[{\"message\":\"x\",\"extensions\":{\"data\":\"WRONG\"}}]", m.get("errors"));
        eq("members in order", "[errors, data, extensions]", m.keySet().toString());

        eq("unicode escape", "A\u00e9\n", GraphQLJson.parse("\"A\\u00e9\\n\""));
        eq("integer", Long.valueOf(42), GraphQLJson.parse("42"));
        eq("exponent", Double.valueOf(1500.0), GraphQLJson.parse("1.5e3"));
        eq("negative", Long.valueOf(-7), GraphQLJson.parse("-7"));
        eq("quote", "\"a\\\"b\\\\c\\n\\u0001\"", GraphQLJson.quote("a\"b\\c\n\u0001"));
        eq("write round trip", "{\"a\":[1,\"x\",null,true]}", GraphQLJson.write(GraphQLJson.parse("{ \"a\" : [1, \"x\", null, true] }")));

        for (String bad : new String[] {"", "{", "{\"a\":}", "{\"a\":1,}", "[1,]", "{'a':1}", "{\"a\":01}", "{\"a\":\"\\x\"}",
                "{\"a\":1} extra", "\"unterminated", "nul", "{\"a\":1.}", "{\"a\" 1}"}) {
            truthy("rejects " + bad, !GraphQLJson.isValid(bad));
        }
        for (String good : new String[] {"{}", "[]", "null", "0", "{\"a\":{\"b\":[{},[]]}}", " \t\r\n{ } "}) {
            truthy("accepts " + good, GraphQLJson.isValid(good));
        }
        try {
            GraphQLJson.rawMembers("[1]");
            fail("rawMembers of an array");
        } catch (GraphQLJson.JsonException expected) {
            checks++;
        }
    }

    private static void result() {
        GraphQLResult r = new GraphQLResult(200, "{\"data\":{\"a\":1},\"errors\":[{\"message\":\"boom\"}],\"extensions\":{\"t\":1}}");
        truthy("hasErrors", r.hasErrors());
        eq("first error", "boom", r.firstErrorMessage());
        eq("data", "{\"a\":1}", r.dataJson);
        eq("extensions", "{\"t\":1}", r.extensionsJson);
        truthy("empty errors list is no error", !new GraphQLResult(200, "{\"data\":{},\"errors\":[]}").hasErrors());
        truthy("null errors is no error", !new GraphQLResult(200, "{\"data\":{},\"errors\":null}").hasErrors());
        r = new GraphQLResult(502, "<html>Bad Gateway</html>");
        truthy("html body has a parse error", r.parseError != null);
        eq("html body is kept", "<html>Bad Gateway</html>", r.body);
        eq("no data", null, r.dataJson);
        eq("long body is cut", 4003, new GraphQLResult(200, "x".repeat(9000)).bodyForDetails().length());
    }

    private static void request() throws Exception {
        eq("minimal body", "{\"query\":\"{ a }\"}", new GraphQLRequest("{ a }", "", "", "", 0, true).toJson());
        eq("full body", "{\"query\":\"query Q { a }\",\"variables\":{\"x\":1},\"operationName\":\"Q\"}",
                new GraphQLRequest("query Q { a }", " {\"x\":1} ", "Q", null, 0, true).toJson());
        expectCode("empty query", GraphQLException.INVALID_REQUEST, () -> new GraphQLRequest(" ", null, null, null, 0, true).toJson());
        expectCode("broken variables", GraphQLException.INVALID_REQUEST, () -> new GraphQLRequest("{a}", "{nope", null, null, 0, true).toJson());
        expectCode("array variables", GraphQLException.INVALID_REQUEST, () -> new GraphQLRequest("{a}", "[1]", null, null, 0, true).toJson());
        expectCode("broken headers", GraphQLException.INVALID_REQUEST, () -> GraphQLConfig.headersFromJson("{x"));
        eq("headers", "{A=1, B=}", GraphQLConfig.headersFromJson("{\"A\":1,\"B\":null}").toString());
        truthy("mutation detected", GraphQLOps.isMutation("  # c\n mutation M { x }"));
        truthy("query is not a mutation", !GraphQLOps.isMutation("query { mutationLike }"));
        truthy("anonymous query is not a mutation", !GraphQLOps.isMutation("{ x }"));
    }

    private static void config() {
        final GraphQLConfig c = new GraphQLConfig();
        c.scheme = "HTTP";
        c.host = "svc.example.com";
        c.port = 8080;
        c.basePath = "api/";
        c.endpointPath = "graphql";
        eq("url", "http://svc.example.com:8080/api/graphql", c.httpUrl());
        c.scheme = "https";
        c.port = 0;
        c.basePath = "";
        c.endpointPath = "";
        eq("default port and path", "https://svc.example.com:443/graphql", c.httpUrl());
        c.wsPath = "/subs";
        eq("websocket url", "wss://svc.example.com:443/subs", c.webSocketUrl());
        c.host = "::1";
        eq("ipv6 host", "https://[::1]:443/graphql", c.httpUrl());
        c.host = " ";
        expectCode("no host", GraphQLException.NOT_CONFIGURED, c::validate);
    }

    // ------------------------------------------------------------ transport

    /** A scripted HTTP endpoint; records what it received. */
    private static final class Server {
        final HttpServer http;
        final List<Map<String, List<String>>> headers = new CopyOnWriteArrayList<>();
        final List<String> bodies = new CopyOnWriteArrayList<>();
        final AtomicInteger calls = new AtomicInteger();
        final AtomicInteger tokenCalls = new AtomicInteger();
        volatile int failFirst;           // answer 503 this many times first
        volatile int status = 200;
        volatile String reply = "{\"data\":{\"ok\":true}}";
        volatile long delayMs;
        volatile String requireBearer;    // answer 401 unless Authorization matches

        Server() throws IOException {
            http = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            http.createContext("/graphql", this::handle);
            http.createContext("/token", ex -> {
                final int n = tokenCalls.incrementAndGet();
                send(ex, 200, "{\"access_token\":\"tok-" + n + "\",\"expires_in\":3600}");
            });
            http.start();
        }

        private void handle(final HttpExchange ex) throws IOException {
            final int n = calls.incrementAndGet();
            headers.add(ex.getRequestHeaders());
            bodies.add(new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            if (delayMs > 0) {
                try {
                    Thread.sleep(delayMs);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
            if (requireBearer != null && !requireBearer.equals(ex.getRequestHeaders().getFirst("Authorization"))) {
                send(ex, 401, "{\"errors\":[{\"message\":\"unauthorized\"}]}");
            } else if (n <= failFirst) {
                send(ex, 503, "{\"errors\":[{\"message\":\"busy\"}]}");
            } else {
                send(ex, status, reply);
            }
        }

        private static void send(final HttpExchange ex, final int code, final String body) throws IOException {
            final byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
            ex.getResponseHeaders().add("Content-Type", "application/json");
            ex.sendResponseHeaders(code, bytes.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(bytes);
            }
        }

        GraphQLConfig config() {
            final GraphQLConfig c = new GraphQLConfig();
            c.scheme = "http";
            c.host = "127.0.0.1";
            c.port = http.getAddress().getPort();
            c.retryBackoffMs = 10;
            return c;
        }

        void stop() {
            http.stop(0);
        }
    }

    private static void transport() throws Exception {
        final Server s = new Server();
        try {
            // plain success, default headers, per-call header wins
            GraphQLConfig c = s.config();
            c.defaultHeaders = GraphQLConfig.headersFromJson("{\"X-Env\":\"test\",\"X-Trace\":\"default\"}");
            GraphQLResult r = GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", "{\"v\":1}", "Op", "{\"X-Trace\":\"call\"}", 0, true));
            eq("status", 200, r.statusCode);
            eq("data", "{\"ok\":true}", r.dataJson);
            final Map<String, List<String>> h = s.headers.get(0);
            eq("default header", "test", h.get("X-env").get(0));
            eq("per-call header wins", "call", h.get("X-trace").get(0));
            eq("content type", "application/json", h.get("Content-type").get(0));
            eq("body", "{\"query\":\"{ ok }\",\"variables\":{\"v\":1},\"operationName\":\"Op\"}", s.bodies.get(0));

            // authentication modes
            c = s.config();
            c.authType = "BASIC";
            c.username = "alice";
            c.password = "p:w";
            GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", null, null, null, 0, true));
            eq("basic", "Basic " + Base64.getEncoder().encodeToString("alice:p:w".getBytes(StandardCharsets.UTF_8)),
                    last(s).get("Authorization").get(0));
            c = s.config();
            c.authType = "BEARER_TOKEN";
            c.bearerToken = " tkn ";
            GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", null, null, null, 0, true));
            eq("bearer", "Bearer tkn", last(s).get("Authorization").get(0));
            c = s.config();
            c.authType = "API_KEY";
            c.apiKeyHeaderName = "X-Key";
            c.apiKeyValue = "k1";
            GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", null, null, null, 0, true));
            eq("api key", "k1", last(s).get("X-key").get(0));

            // HTTP error statuses come back as results, not exceptions
            s.status = 401;
            s.reply = "{\"errors\":[{\"message\":\"nope\"}]}";
            r = GraphQLTransport.execute(s.config(), new GraphQLRequest("{ ok }", null, null, null, 0, true));
            eq("401 status", 401, r.statusCode);
            truthy("401 body has errors", r.hasErrors());
            expectCode("judge 401", GraphQLException.HTTP_ERROR, () -> GraphQLOps.judge(GraphQLTransport.execute(s.config(),
                    new GraphQLRequest("{ ok }", null, null, null, 0, true)), true));
            s.status = 200;
            s.reply = "{\"data\":{\"ok\":true},\"errors\":[{\"message\":\"partial\"}]}";
            expectCode("judge errors", GraphQLException.GRAPHQL_ERRORS, () -> GraphQLOps.judge(GraphQLTransport.execute(s.config(),
                    new GraphQLRequest("{ ok }", null, null, null, 0, true)), true));
            r = GraphQLOps.judge(GraphQLTransport.execute(s.config(), new GraphQLRequest("{ ok }", null, null, null, 0, true)), false);
            eq("errors tolerated", "{\"ok\":true}", r.dataJson);
            s.reply = "not json";
            expectCode("judge invalid body", GraphQLException.INVALID_RESPONSE, () -> GraphQLOps.judge(GraphQLTransport.execute(s.config(),
                    new GraphQLRequest("{ ok }", null, null, null, 0, true)), true));
            s.reply = "{\"data\":{\"ok\":true}}";

            // retries: a query is repeated after 503, a mutation is not
            s.calls.set(0);
            s.failFirst = 2;
            c = s.config();
            c.maxRetries = 2;
            r = GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", null, null, null, 0, true));
            eq("query retried to success", 200, r.statusCode);
            eq("query took three calls", 3, s.calls.get());
            s.calls.set(0);
            s.failFirst = 5;
            r = GraphQLTransport.execute(c, new GraphQLRequest("mutation { m }", null, null, null, 0, false));
            eq("mutation not retried", 503, r.statusCode);
            eq("mutation took one call", 1, s.calls.get());
            s.failFirst = 0;

            // a refused connection is retried even for a mutation, then reported
            final int closedPort;
            try (ServerSocket probe = new ServerSocket(0, 0, java.net.InetAddress.getByName("127.0.0.1"))) {
                closedPort = probe.getLocalPort();
            }
            c = s.config();
            c.port = closedPort;
            c.maxRetries = 1;
            final GraphQLConfig refused = c;
            expectCode("connection refused", GraphQLException.CONNECTION_FAILED,
                    () -> GraphQLTransport.execute(refused, new GraphQLRequest("mutation { m }", null, null, null, 0, false)));

            // timeouts
            s.delayMs = 1600;
            c = s.config();
            c.requestTimeoutMs = 1000;
            final GraphQLConfig slow = c;
            expectCode("timeout", GraphQLException.TIMEOUT,
                    () -> GraphQLTransport.execute(slow, new GraphQLRequest("{ ok }", null, null, null, 0, true)));
            s.delayMs = 0;

            // OAuth2: one token for many calls, one refresh after a 401
            c = s.config();
            c.authType = "OAUTH2_CLIENT_CREDENTIALS";
            c.oauthTokenUrl = "http://127.0.0.1:" + c.port + "/token";
            c.oauthClientId = "cid";
            c.oauthClientSecret = "secret";
            for (int i = 0; i < 3; i++) {
                GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", null, null, null, 0, true));
            }
            eq("token fetched once", 1, s.tokenCalls.get());
            eq("token used", "Bearer tok-1", last(s).get("Authorization").get(0));
            s.requireBearer = "Bearer tok-2";
            r = GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", null, null, null, 0, true));
            eq("token refreshed after 401", 200, r.statusCode);
            eq("two tokens fetched", 2, s.tokenCalls.get());
            s.requireBearer = null;

            // activities of one shared resource share one HTTP client
            c = s.config();
            GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", null, null, null, 0, true));
            GraphQLTransport.execute(c, new GraphQLRequest("{ ok }", null, null, null, 0, true));
            int clients = 0;
            for (Object value : c.shared.values()) {
                if (value instanceof java.net.http.HttpClient) {
                    clients++;
                }
            }
            eq("one client per shared resource", 1, clients);

            // asynchronous execution
            final GraphQLResult viaFuture = GraphQLTransport.executeAsync(s.config(),
                    new GraphQLRequest("{ ok }", null, null, null, 0, true)).get(10, java.util.concurrent.TimeUnit.SECONDS);
            eq("async result", 200, viaFuture.statusCode);
        } finally {
            s.stop();
        }
    }

    // --------------------------------------------------------------- helpers

    private static Map<String, List<String>> last(final Server s) {
        return s.headers.get(s.headers.size() - 1);
    }

    private interface Action {
        void run() throws Exception;
    }

    private static void expectCode(final String what, final String code, final Action action) {
        try {
            action.run();
        } catch (GraphQLException e) {
            eq(what + " code", code, e.getCode());
            return;
        } catch (Exception e) {
            fail(what + ": unexpected " + e);
        }
        fail(what + ": no exception");
    }

    private static void eq(final String what, final Object expected, final Object actual) {
        checks++;
        if (expected == null ? actual != null : !expected.equals(actual)) {
            fail(what + ": expected <" + expected + "> but was <" + actual + ">");
        }
    }

    private static void truthy(final String what, final boolean condition) {
        checks++;
        if (!condition) {
            fail(what);
        }
    }

    private static void fail(final String message) {
        System.err.println("FAILED: " + message);
        System.exit(1);
    }

    private GraphQLConnectorSelfTest() {
        new ArrayList<String>();
    }
}
