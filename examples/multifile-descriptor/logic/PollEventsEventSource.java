package com.acme.bw.filesplit.palette.filesplit.runtime;

import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.EventSource;
import com.tibco.bw.runtime.annotation.Property;
import com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource;
import com.acme.bw.filesplit.palette.filesplit.model.filesplit.PollEvents;

/**
 * PollEvents event source (process starter).
 *
 * Implement the external trigger in start() and emit events with
 * eventSourceContext.newEvent(...).
 */
public class PollEventsEventSource<N> extends EventSource<N> implements FILESPLITConstants {
    @Property
    public PollEvents activityConfig;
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
