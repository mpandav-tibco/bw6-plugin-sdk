package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import com.tibco.bw.palette.graphql.palette.graphql.model.graphql.GraphQLSubscription;
import com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime.GraphQLClientResource;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.EventSource;
import com.tibco.bw.runtime.annotation.Property;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;

/**
 * Starts a process for every event of a GraphQL subscription.
 *
 * <p>With "Use WebSocket For Subscriptions" on the shared resource the subscription runs over a
 * {@code graphql-transport-ws} connection that is reopened after it drops. Otherwise the query is polled
 * over HTTP; with "Emit Only Changes" (the default) an event is raised only when the data differs from the
 * previous poll.
 */
public class GraphQLSubscriptionEventSource<N> extends EventSource<N> implements GRAPHQLConstants {

    @Property
    public GraphQLSubscription activityConfig;

    /** The shared resource picked in this activity's resource property; injected by BW. */
    @Property(name = "GraphqlClient")
    public GraphQLClientResource graphqlClient;

    private volatile boolean started;
    private volatile Thread worker;
    private volatile GraphQLWebSocket socket;
    private volatile String lastData;

    @Override
    public void init(final EventSource.EventSourceKind kind) throws ActivityLifecycleFault {
        // nothing to prepare: the connection is made when the starter starts
    }

    @Override
    public void start() throws ActivityLifecycleFault {
        started = true;
        lastData = null;
        final Thread t = new Thread(new Runnable() {
            @Override
            public void run() {
                loop();
            }
        }, "graphql-subscription-" + eventSourceContext.getEventSourceName());
        t.setDaemon(true);
        worker = t;
        t.start();
    }

    @Override
    public void stop() {
        started = false;
        final GraphQLWebSocket s = socket;
        socket = null;
        if (s != null) {
            s.close();
        }
        final Thread t = worker;
        worker = null;
        if (t != null) {
            t.interrupt();
        }
    }

    @Override
    public void destroy() {
        stop();
    }

    @Override
    public boolean isStarted() {
        return started;
    }

    // ------------------------------------------------------------------ loop

    private void loop() {
        while (started) {
            long pauseMs = Math.max(500, GraphQLOps.toInt(activityConfig.getReconnectDelayMs(), 3000));
            try {
                final GraphQLConfig config = GraphQLOps.config(graphqlClient);
                final String query = GraphQLConfig.blank(activityConfig.getQuery()) ? "subscription { __typename }"
                        : activityConfig.getQuery();
                final String variables = activityConfig.getVariablesJson();
                final String operation = activityConfig.getOperationName();
                if (config.useWebSocket) {
                    runWebSocket(config, query, variables, operation);
                } else {
                    pauseMs = Math.max(1000, GraphQLOps.toInt(activityConfig.getPollingIntervalMs(), 5000));
                    pollOnce(config, query, variables, operation);
                }
            } catch (InterruptedException e) {
                return;
            } catch (Exception e) {
                report("GraphQL subscription problem: " + e.getMessage());
            }
            if (!started) {
                return;
            }
            try {
                Thread.sleep(pauseMs);
            } catch (InterruptedException e) {
                return;
            }
        }
    }

    private void runWebSocket(final GraphQLConfig config, final String query, final String variables, final String operation)
            throws Exception {
        final CountDownLatch ended = new CountDownLatch(1);
        final GraphQLWebSocket ws = GraphQLWebSocket.open(config, query, variables, operation, new GraphQLWebSocket.Handler() {
            @Override
            public void onNext(final String payloadJson) {
                emit(new GraphQLResult(200, payloadJson));
            }

            @Override
            public void onClosed(final String reason, final boolean error) {
                if (error && started) {
                    report("GraphQL subscription ended: " + reason);
                }
                ended.countDown();
            }
        });
        socket = ws;
        try {
            ended.await();
        } finally {
            ws.close();
            socket = null;
        }
    }

    private void pollOnce(final GraphQLConfig config, final String query, final String variables, final String operation)
            throws Exception {
        final GraphQLResult result = GraphQLOps.judge(GraphQLTransport.execute(config,
                new GraphQLRequest(query, variables, operation, null, 0, true)), false);
        final boolean onlyChanges = !"false".equalsIgnoreCase(String.valueOf(activityConfig.getEmitOnlyChanges()).trim());
        final String fingerprint = result.dataJson + "|" + result.errorsJson;
        if (onlyChanges && fingerprint.equals(lastData)) {
            return;
        }
        lastData = fingerprint;
        emit(result);
    }

    // ---------------------------------------------------------------- output

    private void emit(final GraphQLResult result) {
        try {
            final String ns = eventSourceContext.getEventSourceOutputType().getTargetNamespace();
            final N event = GraphQLXml.element(eventSourceContext.getXMLProcessingContext(), ns, "GraphQLSubscriptionOutput",
                    "eventId", UUID.randomUUID().toString(), "dataJson", GraphQLOps.dataOrNull(result),
                    "errorsJson", result.errorsJson, "payloadJson", result.body);
            if (GraphQLOps.isTrue(activityConfig.getLogPayload())) {
                eventSourceContext.getActivityLogger(getClass()).debug("GraphQL event: " + result.body);
            }
            eventSourceContext.newEvent(event);
        } catch (RuntimeException e) {
            report("GraphQL subscription could not raise an event: " + e);
        }
    }

    /** Problems of a background connection have no process to fault, so they go to the log. */
    private void report(final String message) {
        eventSourceContext.getActivityLogger(getClass()).debug(message);
        System.err.println("[graphql-subscription " + eventSourceContext.getEventSourceName() + "] " + message);
    }
}
