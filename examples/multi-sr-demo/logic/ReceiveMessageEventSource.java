package com.example.bw.messaging.palette.messagingdemo.runtime;

import com.example.bw.messaging.palette.messagingdemo.model.messagingdemo.ReceiveMessage;
import com.example.bw.messaging.sharedresource.listenerconnection.runtime.ListenerConnectionResource;
import com.tibco.bw.runtime.annotation.Property;

/**
 * ReceiveMessage event source (process starter) - YOURS to edit.
 *
 * <p>A starter has no input: it is the trigger that starts a process. This demo
 * version emits exactly one "listening" event when the starter starts, so a
 * learner can see a process instance appear. A real connector would open the
 * listener/socket named by the {@code ListenerConnection} shared resource here
 * (in {@code onStart}, or {@code onInit} for setup) and call {@link #emit} once
 * per incoming message, looping while {@code isStarted()} is true.
 */
public class ReceiveMessageEventSource<N> extends ReceiveMessageActivityBase<N> {

    @Property
    public ReceiveMessage activityConfig;

    /** The shared resource picked in the Listener Connection property; injected by BW. */
    @Property(name = "ListenerConnection")
    public ListenerConnectionResource listenerConnection;

    @Override
    protected void onStart() {
        if (listenerConnection == null) {
            throw new IllegalStateException(
                    "No Listener Connection shared resource is selected for this ReceiveMessage starter");
        }
        final String destination =
                activityConfig == null || activityConfig.getDestination() == null
                        ? "" : activityConfig.getDestination();
        final ReceiveMessageOutput event = new ReceiveMessageOutput();
        event.setPayload("listening on " + listenerConnection.getHost() + ":" + listenerConnection.getPort()
                + " destination=" + destination
                + " ssl=" + listenerConnection.getUseSsl()
                + (listenerConnection.getUseSsl()
                        ? " sslClient=" + (listenerConnection.getSslClient() == null
                                ? "" : listenerConnection.getSslClient())
                        : ""));
        emit(event);
    }
}
