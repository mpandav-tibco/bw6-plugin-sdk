package com.acme.bw.eventwatcher.palette.eventwatcher.runtime;

import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.EventSource;
import com.tibco.bw.runtime.annotation.Property;
import com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource;
import com.acme.bw.eventwatcher.palette.eventwatcher.model.eventwatcher.WatchEvents;

/**
 * WatchEvents event source (process starter).
 *
 * Implement the external trigger in start() and emit events with
 * eventSourceContext.newEvent(...).
 */
public class WatchEventsEventSource<N> extends EventSource<N> implements EVENTWATCHERConstants {
    @Property
    public WatchEvents activityConfig;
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
