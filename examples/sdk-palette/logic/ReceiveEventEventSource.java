package com.acme.bw.connect.palette.acmeconnect.runtime;

import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.EventSource;
import com.tibco.bw.runtime.annotation.Property;
import com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource;
import com.acme.bw.connect.palette.acmeconnect.model.acmeconnect.ReceiveEvent;

/**
 * ReceiveEvent event source (process starter).
 *
 * Implement the external trigger in start() and emit events with
 * eventSourceContext.newEvent(...).
 */
public class ReceiveEventEventSource<N> extends EventSource<N> implements ACMECONNECTConstants {
    @Property
    public ReceiveEvent activityConfig;
    private volatile boolean started;

    @Override
    public void init(final EventSource.EventSourceKind kind) throws ActivityLifecycleFault {
        // TODO: read configuration and prepare the trigger
    }

    @Override
    public void start() throws ActivityLifecycleFault {
        started = true;
        // TODO: emit an event, for example:
        // eventSourceContext.newEvent(output);
    }

    @Override
    public void stop() {
        started = false;
    }

    @Override
    public void destroy() {
        // TODO: release resources
    }

    @Override
    public boolean isStarted() {
        return started;
    }
}
