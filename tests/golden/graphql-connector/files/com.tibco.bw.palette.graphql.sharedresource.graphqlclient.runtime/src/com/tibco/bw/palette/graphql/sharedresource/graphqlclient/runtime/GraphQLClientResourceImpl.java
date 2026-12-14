package com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime;

import com.tibco.bw.sharedresource.runtime.ResourceReference;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;
import java.math.BigDecimal;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class GraphQLClientResourceImpl implements GraphQLClientResource {
    private final String host;
    private final int port;
    private final String basePath;
    private final String endpointPath;
    private final int connectionTimeoutMs;
    private final int requestTimeoutMs;
    private final boolean followRedirects;
    private final boolean useWebSocket;
    private final String wsPath;
    private final String operations;
    private final boolean useTls;
    private final String sslClient;
    private final boolean validateServerCertificate;
    private final String trustStorePath;
    private final String trustStorePassword;
    private final String keyStorePath;
    private final String keyStorePassword;
    private final String authType;
    private final String username;
    private final String password;
    private final String identity;
    private final String bearerToken;
    private final String apiKeyHeaderName;
    private final String apiKeyValue;
    private final String oauthTokenUrl;
    private final String oauthClientId;
    private final String oauthClientSecret;
    private final String oauthScope;
    private final String defaultHeadersJson;
    private final int maxRetries;
    private final int retryBackoffMs;
    private final String proxyHost;
    private final int proxyPort;
    private final ConcurrentMap<String, Object> sharedState = new ConcurrentHashMap<String, Object>();
    private volatile ResourceReference sslClientReference;

    public void bindSslClientReference(ResourceReference reference) {
        this.sslClientReference = reference;
    }

    public void unbindSslClientReference() {
        this.sslClientReference = null;
    }

    @Override
    public ResourceReference getSslClientReference() {
        return sslClientReference;
    }

    private volatile ResourceReference identityReference;

    public void bindIdentityReference(ResourceReference reference) {
        this.identityReference = reference;
    }

    public void unbindIdentityReference() {
        this.identityReference = null;
    }

    @Override
    public ResourceReference getIdentityReference() {
        return identityReference;
    }

    public GraphQLClientResourceImpl(SharedResourceContext context) {
        Map<String, ?> config = context.getSharedResourceConfiguration();
        this.host = string(config, "host", "localhost");
        this.port = integer(config, "port", 443);
        this.basePath = string(config, "basePath", "");
        this.endpointPath = string(config, "endpointPath", "/graphql");
        this.connectionTimeoutMs = integer(config, "connectionTimeoutMs", 10000);
        this.requestTimeoutMs = integer(config, "requestTimeoutMs", 30000);
        this.followRedirects = bool(config, "followRedirects", true);
        this.useWebSocket = bool(config, "useWebSocket", false);
        this.wsPath = string(config, "wsPath", "/graphql");
        this.operations = string(config, "operations", "");
        this.useTls = bool(config, "useTls", true);
        this.sslClient = referenceName(config, "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration", "sslClient");
        this.validateServerCertificate = bool(config, "validateServerCertificate", true);
        this.trustStorePath = string(config, "trustStorePath", "");
        this.trustStorePassword = context.getDecryptedPasswordValue(string(config, "trustStorePassword", ""));
        this.keyStorePath = string(config, "keyStorePath", "");
        this.keyStorePassword = context.getDecryptedPasswordValue(string(config, "keyStorePassword", ""));
        this.authType = string(config, "authType", "NONE");
        this.username = string(config, "username", "");
        this.password = context.getDecryptedPasswordValue(string(config, "password", ""));
        this.identity = referenceName(config, "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/identity/subject}SubjectConfiguration", "identity");
        this.bearerToken = context.getDecryptedPasswordValue(string(config, "bearerToken", ""));
        this.apiKeyHeaderName = string(config, "apiKeyHeaderName", "X-API-Key");
        this.apiKeyValue = context.getDecryptedPasswordValue(string(config, "apiKeyValue", ""));
        this.oauthTokenUrl = string(config, "oauthTokenUrl", "");
        this.oauthClientId = string(config, "oauthClientId", "");
        this.oauthClientSecret = context.getDecryptedPasswordValue(string(config, "oauthClientSecret", ""));
        this.oauthScope = string(config, "oauthScope", "");
        this.defaultHeadersJson = string(config, "defaultHeadersJson", "{}");
        this.maxRetries = integer(config, "maxRetries", 0);
        this.retryBackoffMs = integer(config, "retryBackoffMs", 500);
        this.proxyHost = string(config, "proxyHost", "");
        this.proxyPort = integer(config, "proxyPort", 0);
    }

    private static String string(Map<String, ?> config, String key, String fallback) {
        Object value = config == null ? null : config.get(key);
        return value == null ? fallback : String.valueOf(value);
    }

    private static int integer(Map<String, ?> config, String key, int fallback) {
        try {
            return Integer.parseInt(string(config, key, String.valueOf(fallback)));
        } catch (NumberFormatException e) {
            return fallback;
        }
    }

    private static boolean bool(Map<String, ?> config, String key, boolean fallback) {
        Object value = config == null ? null : config.get(key);
        if (value == null) {
            return fallback;
        }
        return Boolean.parseBoolean(String.valueOf(value));
    }

    private static double decimal(Map<String, ?> config, String key, double fallback) {
        try {
            return Double.parseDouble(string(config, key, String.valueOf(fallback)));
        } catch (NumberFormatException e) {
            return fallback;
        }
    }

    private static BigDecimal bd(Map<String, ?> config, String key) {
        try {
            return new BigDecimal(string(config, key, "0"));
        } catch (NumberFormatException e) {
            return java.math.BigDecimal.ZERO;
        }
    }

    static String referenceName(Map<String, ?> config, String type, String attribute) {
        final Object identities = config.get(".identityReferences");
                if (identities instanceof Iterable) {
                    for (Object entry : (Iterable<?>) identities) {
                        if (entry instanceof String[]) {
                            final String[] pair = (String[]) entry;
                            if (pair.length > 1 && type.equals(pair[0]) && pair[1] != null && !pair[1].isEmpty()) {
                                return pair[1];
                            }
                        }
                    }
                }
                final String capital = Character.toUpperCase(attribute.charAt(0)) + attribute.substring(1);
                for (String key : new String[] {".resourceref." + attribute + ".value", ".resourceref." + capital + ".value"}) {
                    final Object value = config.get(key);
                    if (value instanceof String && !((String) value).isEmpty()) {
                        return (String) value;
                    }
                }
                return "";
    }

    @Override
    public String getHost() {
        return host;
    }

    @Override
    public int getPort() {
        return port;
    }

    @Override
    public String getBasePath() {
        return basePath;
    }

    @Override
    public String getEndpointPath() {
        return endpointPath;
    }

    @Override
    public int getConnectionTimeoutMs() {
        return connectionTimeoutMs;
    }

    @Override
    public int getRequestTimeoutMs() {
        return requestTimeoutMs;
    }

    @Override
    public boolean getFollowRedirects() {
        return followRedirects;
    }

    @Override
    public boolean getUseWebSocket() {
        return useWebSocket;
    }

    @Override
    public String getWsPath() {
        return wsPath;
    }

    @Override
    public String getOperations() {
        return operations;
    }

    @Override
    public boolean getUseTls() {
        return useTls;
    }

    @Override
    public String getSslClient() {
        return sslClient;
    }

    @Override
    public boolean getValidateServerCertificate() {
        return validateServerCertificate;
    }

    @Override
    public String getTrustStorePath() {
        return trustStorePath;
    }

    @Override
    public String getTrustStorePassword() {
        return trustStorePassword;
    }

    @Override
    public String getKeyStorePath() {
        return keyStorePath;
    }

    @Override
    public String getKeyStorePassword() {
        return keyStorePassword;
    }

    @Override
    public String getAuthType() {
        return authType;
    }

    @Override
    public String getUsername() {
        return username;
    }

    @Override
    public String getPassword() {
        return password;
    }

    @Override
    public String getIdentity() {
        return identity;
    }

    @Override
    public String getBearerToken() {
        return bearerToken;
    }

    @Override
    public String getApiKeyHeaderName() {
        return apiKeyHeaderName;
    }

    @Override
    public String getApiKeyValue() {
        return apiKeyValue;
    }

    @Override
    public String getOauthTokenUrl() {
        return oauthTokenUrl;
    }

    @Override
    public String getOauthClientId() {
        return oauthClientId;
    }

    @Override
    public String getOauthClientSecret() {
        return oauthClientSecret;
    }

    @Override
    public String getOauthScope() {
        return oauthScope;
    }

    @Override
    public String getDefaultHeadersJson() {
        return defaultHeadersJson;
    }

    @Override
    public int getMaxRetries() {
        return maxRetries;
    }

    @Override
    public int getRetryBackoffMs() {
        return retryBackoffMs;
    }

    @Override
    public String getProxyHost() {
        return proxyHost;
    }

    @Override
    public int getProxyPort() {
        return proxyPort;
    }

    @Override
    public ConcurrentMap<String, Object> getSharedState() {
        return sharedState;
    }

    @Override
    public String toString() {
        return "GraphQLClient [" + "host=" + host + ", " + "port=" + port + ", " + "basePath=" + basePath + ", " + "endpointPath=" + endpointPath + ", " + "connectionTimeoutMs=" + connectionTimeoutMs + ", " + "requestTimeoutMs=" + requestTimeoutMs + ", " + "followRedirects=" + followRedirects + ", " + "useWebSocket=" + useWebSocket + ", " + "wsPath=" + wsPath + ", " + "operations=" + operations + ", " + "useTls=" + useTls + ", " + "sslClient=" + sslClient + ", " + "validateServerCertificate=" + validateServerCertificate + ", " + "trustStorePath=" + trustStorePath + ", " + "keyStorePath=" + keyStorePath + ", " + "authType=" + authType + ", " + "username=" + username + ", " + "identity=" + identity + ", " + "apiKeyHeaderName=" + apiKeyHeaderName + ", " + "oauthTokenUrl=" + oauthTokenUrl + ", " + "oauthClientId=" + oauthClientId + ", " + "oauthScope=" + oauthScope + ", " + "defaultHeadersJson=" + defaultHeadersJson + ", " + "maxRetries=" + maxRetries + ", " + "retryBackoffMs=" + retryBackoffMs + ", " + "proxyHost=" + proxyHost + ", " + "proxyPort=" + proxyPort + "]";
    }
}
