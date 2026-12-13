package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime;

import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.EventSource;
import com.tibco.bw.runtime.annotation.Property;
import com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;

/**
 * @@ACTIVITY_NAME@@ event source (process starter).
 *
 * Implement the external trigger in start() and emit events with
 * eventSourceContext.newEvent(...).
 */
public class @@ACTIVITY_NAME@@EventSource<N> extends EventSource<N> implements @@PALETTE_UPPER@@Constants {

    @Property
    public @@ACTIVITY_NAME@@ activityConfig;

    @@RESOURCE_FIELD@@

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
