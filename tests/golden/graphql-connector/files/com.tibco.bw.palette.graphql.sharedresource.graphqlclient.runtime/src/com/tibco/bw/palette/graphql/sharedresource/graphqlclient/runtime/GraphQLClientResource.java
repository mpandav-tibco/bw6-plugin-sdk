package com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime;

import com.tibco.bw.sharedresource.runtime.ResourceReference;
import java.util.concurrent.ConcurrentMap;

public interface GraphQLClientResource {
    String getHost();

    int getPort();

    String getBasePath();

    String getEndpointPath();

    int getConnectionTimeoutMs();

    int getRequestTimeoutMs();

    boolean getFollowRedirects();

    boolean getUseWebSocket();

    String getWsPath();

    String getOperations();

    boolean getUseTls();

    String getSslClient();

    boolean getValidateServerCertificate();

    String getTrustStorePath();

    String getTrustStorePassword();

    String getKeyStorePath();

    String getKeyStorePassword();

    String getAuthType();

    String getUsername();

    String getPassword();

    String getIdentity();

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

    ResourceReference getSslClientReference();

    ResourceReference getIdentityReference();

    ConcurrentMap<String, Object> getSharedState();
}
