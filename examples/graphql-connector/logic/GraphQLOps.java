package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime.GraphQLClientResource;

/** What the four activities share: reading the shared resource and judging a response. */
final class GraphQLOps {
    private GraphQLOps() {
    }

    /** Copies the shared resource into plain settings. */
    static GraphQLConfig config(final GraphQLClientResource r) throws GraphQLException {
        if (r == null) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                    "No GraphQL Client shared resource is selected for this activity");
        }
        final GraphQLConfig c = new GraphQLConfig();
        c.scheme = r.getUseTls() ? "HTTPS" : "HTTP";
        c.sslContext = GraphQLTls.contextOf(r);
        c.host = r.getHost();
        c.port = r.getPort();
        c.basePath = r.getBasePath();
        c.endpointPath = r.getEndpointPath();
        c.wsPath = r.getWsPath();
        c.useWebSocket = r.getUseWebSocket();
        c.connectTimeoutMs = positive(r.getConnectionTimeoutMs(), 10000);
        c.requestTimeoutMs = positive(r.getRequestTimeoutMs(), 30000);
        c.followRedirects = r.getFollowRedirects();
        c.validateServerCertificate = r.getValidateServerCertificate();
        c.trustStorePath = r.getTrustStorePath();
        c.trustStorePassword = r.getTrustStorePassword();
        c.keyStorePath = r.getKeyStorePath();
        c.keyStorePassword = r.getKeyStorePassword();
        c.authType = r.getAuthType();
        c.username = r.getUsername();
        c.password = r.getPassword();
        GraphQLIdentity.apply(r, c);
        c.bearerToken = r.getBearerToken();
        c.apiKeyHeaderName = r.getApiKeyHeaderName();
        c.apiKeyValue = r.getApiKeyValue();
        c.oauthTokenUrl = r.getOauthTokenUrl();
        c.oauthClientId = r.getOauthClientId();
        c.oauthClientSecret = r.getOauthClientSecret();
        c.oauthScope = r.getOauthScope();
        c.shared = r.getSharedState();
        c.defaultHeaders = GraphQLConfig.headersFromJson(r.getDefaultHeadersJson());
        c.maxRetries = Math.max(0, r.getMaxRetries());
        c.retryBackoffMs = Math.max(0, r.getRetryBackoffMs());
        c.proxyHost = r.getProxyHost();
        c.proxyPort = r.getProxyPort();
        return c;
    }

    /**
     * Turns an HTTP answer into a result the process can use, or an exception when it is a failure:
     * an HTTP error status, a body that is not a GraphQL response, or (when asked) GraphQL errors.
     */
    static GraphQLResult judge(final GraphQLResult res, final boolean failOnGraphQLErrors) throws GraphQLException {
        if (res.statusCode >= 400) {
            throw new GraphQLException(GraphQLException.HTTP_ERROR,
                    "The GraphQL endpoint answered HTTP " + res.statusCode
                            + (res.hasErrors() ? ": " + res.firstErrorMessage() : ""),
                    res.bodyForDetails(), null);
        }
        if (res.parseError != null) {
            throw new GraphQLException(GraphQLException.INVALID_RESPONSE,
                    "The response is not a JSON object (" + res.parseError + ")", res.bodyForDetails(), null);
        }
        if (res.dataJson == null && res.errorsJson == null) {
            throw new GraphQLException(GraphQLException.INVALID_RESPONSE,
                    "The response has neither data nor errors", res.bodyForDetails(), null);
        }
        if (failOnGraphQLErrors && res.hasErrors()) {
            throw new GraphQLException(GraphQLException.GRAPHQL_ERRORS, res.firstErrorMessage(), res.errorsJson, null);
        }
        return res;
    }

    static boolean isTrue(final String value) {
        if (value == null) {
            return false;
        }
        final String v = value.trim();
        return "true".equalsIgnoreCase(v) || "1".equals(v) || "yes".equalsIgnoreCase(v);
    }

    /** {@code failOnGraphQLErrors} defaults to true when the property is empty. */
    static boolean failOnErrors(final String value) {
        return value == null || value.trim().isEmpty() || isTrue(value);
    }

    static int toInt(final String value, final int fallback) {
        try {
            return value == null || value.trim().isEmpty() ? fallback : Integer.parseInt(value.trim());
        } catch (NumberFormatException e) {
            return fallback;
        }
    }

    /** The input's operation name, else the activity's default. */
    static String firstNonBlank(final String a, final String b) {
        return GraphQLConfig.blank(a) ? b : a;
    }

    private static int positive(final int value, final int fallback) {
        return value > 0 ? value : fallback;
    }

    /** {@code dataJson} is a required output; a response without data reads as JSON null. */
    static String dataOrNull(final GraphQLResult res) {
        return res.dataJson == null ? "null" : res.dataJson;
    }

    /** True when the document starts with the {@code mutation} keyword (comments and blanks skipped). */
    static boolean isMutation(final String document) {
        if (document == null) {
            return false;
        }
        int i = 0;
        while (i < document.length()) {
            final char c = document.charAt(i);
            if (c == '#') {
                while (i < document.length() && document.charAt(i) != '\n') {
                    i++;
                }
            } else if (Character.isWhitespace(c) || c == ',' || c == '\uFEFF') {
                i++;
            } else {
                break;
            }
        }
        return document.startsWith("mutation", i);
    }
}
