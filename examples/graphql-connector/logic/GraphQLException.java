package com.tibco.bw.palette.graphql.palette.graphql.runtime;

/**
 * A failure of a GraphQL call that the activities turn into a fault: a short {@code code} the process
 * can branch on, a message and optional details (for example the response body).
 */
final class GraphQLException extends Exception {
    private static final long serialVersionUID = 1L;

    static final String INVALID_REQUEST = "INVALID_REQUEST";
    static final String NOT_CONFIGURED = "NOT_CONFIGURED";
    static final String CONNECTION_FAILED = "CONNECTION_FAILED";
    static final String TIMEOUT = "TIMEOUT";
    static final String HTTP_ERROR = "HTTP_ERROR";
    static final String INVALID_RESPONSE = "INVALID_RESPONSE";
    static final String GRAPHQL_ERRORS = "GRAPHQL_ERRORS";
    static final String AUTH_FAILED = "AUTH_FAILED";
    static final String CANCELLED = "CANCELLED";

    private final String code;
    private final String details;

    GraphQLException(final String code, final String message) {
        this(code, message, null, null);
    }

    GraphQLException(final String code, final String message, final String details, final Throwable cause) {
        super(message, cause);
        this.code = code;
        this.details = details;
    }

    String getCode() {
        return code;
    }

    /** More context for the fault (a response body, the GraphQL errors), or null. */
    String getDetails() {
        return details;
    }
}
