package com.example.bw.messaging.sharedresource.clientconnection.runtime;

import java.util.concurrent.ConcurrentMap;

public interface ClientConnectionResource {
    String getHost();

    int getPort();

    String getUsername();

    String getPassword();

    ConcurrentMap<String, Object> getSharedState();
}
