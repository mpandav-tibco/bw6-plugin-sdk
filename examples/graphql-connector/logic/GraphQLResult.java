package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import java.util.List;
import java.util.Map;

/** The answer of a GraphQL endpoint: the HTTP status and the parts of the JSON body. */
final class GraphQLResult {
    private static final int DETAILS_LIMIT = 4000;

    final int statusCode;
    /** The response body exactly as received. */
    final String body;
    /** Raw JSON of {@code data}, or null when the response has none. */
    final String dataJson;
    /** Raw JSON of {@code errors}, or null. */
    final String errorsJson;
    /** Raw JSON of {@code extensions}, or null. */
    final String extensionsJson;
    /** Set when the body is not a JSON object. */
    final String parseError;

    GraphQLResult(final int statusCode, final String body) {
        this.statusCode = statusCode;
        this.body = body == null ? "" : body;
        String data = null;
        String errors = null;
        String extensions = null;
        String problem = null;
        try {
            final Map<String, String> members = GraphQLJson.rawMembers(this.body);
            data = members.get("data");
            errors = members.get("errors");
            extensions = members.get("extensions");
        } catch (GraphQLJson.JsonException e) {
            problem = e.getMessage();
        }
        this.dataJson = data;
        this.errorsJson = errors;
        this.extensionsJson = extensions;
        this.parseError = problem;
    }

    boolean isHttpSuccess() {
        return statusCode >= 200 && statusCode < 300;
    }

    /** True when {@code errors} is present and not an empty list or null. */
    boolean hasErrors() {
        if (errorsJson == null) {
            return false;
        }
        final String e = errorsJson.trim();
        return !e.equals("null") && !e.equals("[]");
    }

    /** Message of the first GraphQL error, or a generic text. */
    String firstErrorMessage() {
        final Object first = firstError();
        if (first instanceof Map) {
            final Object message = ((Map<?, ?>) first).get("message");
            if (message != null) {
                return String.valueOf(message);
            }
        }
        return "GraphQL response contains errors";
    }

    @SuppressWarnings("unchecked")
    private Object firstError() {
        if (errorsJson == null) {
            return null;
        }
        try {
            final Object parsed = GraphQLJson.parse(errorsJson);
            if (parsed instanceof List && !((List<Object>) parsed).isEmpty()) {
                return ((List<Object>) parsed).get(0);
            }
        } catch (GraphQLJson.JsonException ignore) {
            // reported through parseError / the raw errors text
        }
        return null;
    }

    /** The body, cut to a size that is reasonable inside a fault. */
    String bodyForDetails() {
        return body.length() <= DETAILS_LIMIT ? body : body.substring(0, DETAILS_LIMIT) + "...";
    }
}
