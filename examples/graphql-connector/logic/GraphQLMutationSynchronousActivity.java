package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import com.tibco.bw.palette.graphql.palette.graphql.model.graphql.GraphQLMutation;
import com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime.GraphQLClientResource;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Sends a GraphQL mutation to the endpoint of the GraphQL Client shared resource.
 *
 * <p>The HTTP answer becomes the output; a failure becomes a fault whose data
 * (errorCode, errorMessage, details) the process can read. Fault codes: INVALID_REQUEST, NOT_CONFIGURED,
 * CONNECTION_FAILED, TIMEOUT, AUTH_FAILED, HTTP_ERROR, INVALID_RESPONSE and (unless "Fail On GraphQL
 * Errors" is off) GRAPHQL_ERRORS.
 */
public class GraphQLMutationSynchronousActivity<N> extends GraphQLMutationActivityBase<N> {

    @Property
    public GraphQLMutation activityConfig;

    /** The shared resource picked in this activity's resource property; injected by BW. */
    @Property(name = "GraphqlClient")
    public GraphQLClientResource graphqlClient;

    @Override
    protected GraphQLMutationOutput execute(final GraphQLMutationInput input) throws Exception {
        try {
            final GraphQLRequest request = new GraphQLRequest(input.getQuery(), input.getVariablesJson(),
                    GraphQLOps.firstNonBlank(input.getOperationName(), activityConfig.getOperationName()),
                    input.getHeadersJson(), GraphQLOps.toInt(activityConfig.getTimeoutMs(), 0), false);
            final boolean logPayload = GraphQLOps.isTrue(activityConfig.getLogPayload());
            if (logPayload) {
                activityContext.getActivityLogger(getClass()).debug("GraphQL request: " + request.toJson());
            }
            final GraphQLResult result = GraphQLOps.judge(
                    GraphQLTransport.execute(GraphQLOps.config(graphqlClient), request),
                    GraphQLOps.failOnErrors(activityConfig.getFailOnGraphQLErrors()));
            if (logPayload) {
                activityContext.getActivityLogger(getClass()).debug(
                        "GraphQL response (HTTP " + result.statusCode + "): " + result.body);
            }
            final GraphQLMutationOutput output = new GraphQLMutationOutput();
            output.setStatusCode(result.statusCode);
            output.setDataJson(GraphQLOps.dataOrNull(result));
            output.setErrorsJson(result.errorsJson);
            output.setExtensionsJson(result.extensionsJson);
            output.setResponseJson(result.body);
            return output;
        } catch (GraphQLException e) {
            final GraphQLMutationFault fault = new GraphQLMutationFault();
            fault.setErrorCode(e.getCode());
            fault.setErrorMessage(e.getMessage());
            fault.setDetails(e.getDetails());
            throw new GraphQLMutationFaultException(e.getCode(), e.getMessage(), fault, e);
        }
    }
}
