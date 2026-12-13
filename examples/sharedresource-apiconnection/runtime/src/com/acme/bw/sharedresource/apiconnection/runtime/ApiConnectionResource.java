package com.acme.bw.sharedresource.apiconnection.runtime;

public interface ApiConnectionResource {
    String getBaseUrl();
    String getApiKey();
    int getTimeout();
}
