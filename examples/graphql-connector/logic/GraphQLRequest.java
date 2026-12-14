package com.tibco.bw.palette.graphql.palette.graphql.runtime;

/** One GraphQL operation to send. Blank optional parts are left out of the request. */
final class GraphQLRequest {
    final String query;
    final String variablesJson;
    final String operationName;
    final String headersJson;
    /** 0 uses the client's request timeout. */
    final int timeoutMs;
    /** A query can be repeated after a failure; a mutation must not be unless it never left the machine. */
    final boolean idempotent;

    GraphQLRequest(final String query, final String variablesJson, final String operationName,
            final String headersJson, final int timeoutMs, final boolean idempotent) {
        this.query = query;
        this.variablesJson = variablesJson;
        this.operationName = operationName;
        this.headersJson = headersJson;
        this.timeoutMs = timeoutMs;
        this.idempotent = idempotent;
    }

    /** The JSON body of the HTTP request. */
    String toJson() throws GraphQLException {
        if (GraphQLConfig.blank(query)) {
            throw new GraphQLException(GraphQLException.INVALID_REQUEST, "The GraphQL query is empty");
        }
        final StringBuilder sb = new StringBuilder("{\"query\":").append(GraphQLJson.quote(query));
        if (!GraphQLConfig.blank(variablesJson)) {
            final Object parsed;
            try {
                parsed = GraphQLJson.parse(variablesJson);
            } catch (GraphQLJson.JsonException e) {
                throw new GraphQLException(GraphQLException.INVALID_REQUEST,
                        "variablesJson is not valid JSON: " + e.getMessage());
            }
            if (parsed != null && !(parsed instanceof java.util.Map)) {
                throw new GraphQLException(GraphQLException.INVALID_REQUEST,
                        "variablesJson must be a JSON object");
            }
            sb.append(",\"variables\":").append(variablesJson.trim());
        }
        if (!GraphQLConfig.blank(operationName)) {
            sb.append(",\"operationName\":").append(GraphQLJson.quote(operationName.trim()));
        }
        return sb.append('}').toString();
    }
}
