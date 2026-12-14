package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import com.tibco.bw.palette.graphql.palette.graphql.model.graphql.GraphQLAsyncRequest;
import com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime.GraphQLClientResource;
import com.tibco.bw.runtime.ActivityFault;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.ActivityRetryableFault;
import com.tibco.bw.runtime.AsyncActivity;
import com.tibco.bw.runtime.AsyncActivityCompletionNotifier;
import com.tibco.bw.runtime.AsyncActivityController;
import com.tibco.bw.runtime.ProcessContext;
import com.tibco.bw.runtime.annotation.Property;
import java.io.Serializable;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import javax.xml.namespace.QName;
import org.genxdm.Model;
import org.genxdm.ProcessingContext;

/**
 * Sends a GraphQL operation without holding the process engine's thread: the HTTP call runs on a pool
 * thread, the job is parked as pending and resumes when the answer (or the failure) arrives.
 */
public class GraphQLAsyncRequestAsynchronousActivity<N> extends AsyncActivity<N> implements GRAPHQLConstants {

    @Property
    public GraphQLAsyncRequest activityConfig;

    /** The shared resource picked in this activity's resource property; injected by BW. */
    @Property(name = "GraphqlClient")
    public GraphQLClientResource graphqlClient;

    /** Finished calls waiting for postExecute, by job id. */
    private final Map<String, Outcome> outcomes = new ConcurrentHashMap<String, Outcome>();

    private static final class Outcome {
        final GraphQLResult result;
        final GraphQLException failure;

        Outcome(final GraphQLResult result, final GraphQLException failure) {
            this.result = result;
            this.failure = failure;
        }
    }

    @Override
    public void init() throws ActivityLifecycleFault {
        super.init();
    }

    @Override
    public void destroy() {
        outcomes.clear();
        super.destroy();
    }

    @Override
    public void execute(final N input, final ProcessContext<N> processContext, final AsyncActivityController controller)
            throws ActivityFault, ActivityRetryableFault {
        final ProcessingContext<N> pc = processContext.getXMLProcessingContext();
        final Model<N> model = pc.getModel();
        try {
            final String query = GraphQLXml.text(model, input, "query");
            final GraphQLConfig config = GraphQLOps.config(graphqlClient);
            final GraphQLRequest request = new GraphQLRequest(query, GraphQLXml.text(model, input, "variablesJson"),
                    GraphQLOps.firstNonBlank(GraphQLXml.text(model, input, "operationName"), activityConfig.getOperationName()),
                    GraphQLXml.text(model, input, "headersJson"), GraphQLOps.toInt(activityConfig.getTimeoutMs(), 0),
                    !GraphQLOps.isMutation(query));
            final boolean failOnErrors = GraphQLOps.failOnErrors(activityConfig.getFailOnGraphQLErrors());
            final boolean logPayload = GraphQLOps.isTrue(activityConfig.getLogPayload());
            if (logPayload) {
                activityContext.getActivityLogger(getClass()).debug("GraphQL request: " + request.toJson());
            }
            final String jobId = UUID.randomUUID().toString();
            final long waitMs = (request.timeoutMs > 0 ? request.timeoutMs : config.requestTimeoutMs)
                    * (1L + config.maxRetries) + 10000L;
            final AsyncActivityCompletionNotifier notifier = controller.setPending(waitMs);
            GraphQLTransport.executeAsync(config, request).whenComplete((result, error) -> {
                Outcome outcome;
                if (error != null) {
                    final Throwable cause = error instanceof java.util.concurrent.CompletionException && error.getCause() != null
                            ? error.getCause() : error;
                    outcome = new Outcome(null, cause instanceof GraphQLException ? (GraphQLException) cause
                            : new GraphQLException(GraphQLException.CONNECTION_FAILED, String.valueOf(cause.getMessage()), null, cause));
                } else {
                    try {
                        outcome = new Outcome(GraphQLOps.judge(result, failOnErrors), null);
                        if (logPayload) {
                            activityContext.getActivityLogger(getClass()).debug(
                                    "GraphQL response (HTTP " + result.statusCode + "): " + result.body);
                        }
                    } catch (GraphQLException e) {
                        outcome = new Outcome(null, e);
                    }
                }
                outcomes.put(jobId, outcome);
                notifier.setReady(jobId);
            });
        } catch (GraphQLException e) {
            throw fault(pc, e);
        }
    }

    @Override
    public N postExecute(final Serializable jobId, final ProcessContext<N> processContext) throws ActivityFault {
        final ProcessingContext<N> pc = processContext.getXMLProcessingContext();
        final Outcome outcome = outcomes.remove(String.valueOf(jobId));
        if (outcome == null) {
            throw fault(pc, new GraphQLException(GraphQLException.CANCELLED, "The GraphQL call has no result (job " + jobId + ")"));
        }
        if (outcome.failure != null) {
            throw fault(pc, outcome.failure);
        }
        final GraphQLResult r = outcome.result;
        return GraphQLXml.element(pc, activityContext.getActivityOutputType().getTargetNamespace(), "GraphQLAsyncRequestOutput",
                "statusCode", String.valueOf(r.statusCode), "dataJson", GraphQLOps.dataOrNull(r),
                "errorsJson", r.errorsJson, "extensionsJson", r.extensionsJson, "responseJson", r.body);
    }

    @Override
    public void cancel(final ProcessContext<N> processContext) {
        // the pooled HTTP call is bounded by its own timeout; its late result is dropped with the job
    }

    private ActivityFault fault(final ProcessingContext<N> pc, final GraphQLException e) {
        final String ns = activityContext.getActivityOutputType() == null ? ""
                : activityContext.getActivityOutputType().getTargetNamespace();
        final N data = GraphQLXml.element(pc, ns, "GraphQLAsyncRequestFault",
                "errorCode", e.getCode(), "errorMessage", e.getMessage(), "details", e.getDetails());
        return new ActivityFault(activityContext, e.getCode(), e.getMessage(), data,
                new QName(ns, "GraphQLAsyncRequestFault"), e);
    }
}
