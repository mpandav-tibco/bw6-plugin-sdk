package com.acme.bw.connect.sharedresource.apiconnection.runtime;

import java.util.concurrent.ConcurrentMap;

public interface ApiConnectionResource {
    String getBaseUrl();

    String getApiKey();

    int getTimeout();

    ConcurrentMap<String, Object> getSharedState();
}
