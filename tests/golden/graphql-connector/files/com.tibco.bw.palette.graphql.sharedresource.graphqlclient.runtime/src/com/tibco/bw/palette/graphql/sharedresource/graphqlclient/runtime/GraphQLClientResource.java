package com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime;

import java.util.concurrent.ConcurrentMap;

public interface GraphQLClientResource {
    String getScheme();

    String getHost();

    int getPort();

    String getBasePath();

    String getEndpointPath();

    int getConnectionTimeoutMs();

    int getRequestTimeoutMs();

    boolean getFollowRedirects();

    boolean getUseWebSocket();

    String getWsPath();

    boolean getValidateServerCertificate();

    String getTrustStorePath();

    String getTrustStorePassword();

    String getKeyStorePath();

    String getKeyStorePassword();

    String getAuthType();

    String getUsername();

    String getPassword();

    String getBearerToken();

    String getApiKeyHeaderName();

    String getApiKeyValue();

    String getOauthTokenUrl();

    String getOauthClientId();

    String getOauthClientSecret();

    String getOauthScope();

    String getDefaultHeadersJson();

    int getMaxRetries();

    int getRetryBackoffMs();

    String getProxyHost();

    int getProxyPort();

    ConcurrentMap<String, Object> getSharedState();
}
