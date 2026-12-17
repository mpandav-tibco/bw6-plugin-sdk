package com.acme.bw.eventwatcher.palette.eventwatcher.runtime.watchevents;

import com.acme.bw.eventwatcher.palette.eventwatcher.model.watchevents.eventwatcher.WatchEvents;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.ActivityLogger;
import com.tibco.bw.runtime.annotation.Property;
import java.time.LocalDateTime;

/**
 * Logic of the WatchEvents event source - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is). The event type
 * (WatchEventsOutput) and all BW plumbing live in the generated
 * WatchEventsActivityBase; call emit(...) for every event. Activity properties
 * are available through activityConfig, for example
 * {@code activityConfig.getEventName()}.
 *
 * This example copy is filled in so a demo process does something observable:
 * onStart starts a daemon thread that waits about 2 seconds, emits one demo
 * event, and then emits again every about 10 seconds while the event source
 * is started. Every emit(...) creates a new process instance. A real
 * implementation would instead subscribe to the external system named by the
 * Event Name property and emit one event per message it receives there.
 */
public class WatchEventsEventSource<N> extends WatchEventsActivityBase<N> {

    private static final long FIRST_DELAY_MS = 2000L;
    private static final long REPEAT_MS = 10000L;

    @Property
    public WatchEvents activityConfig;

    private volatile Thread worker;
    private int eventCounter;

    @Override
    protected void onStart() throws ActivityLifecycleFault {
        log("WatchEvents demo: started, first event in about 2 seconds");
        Thread thread = new Thread(this::emitDemoEvents, "watchevents-demo");
        thread.setDaemon(true);
        worker = thread;
        thread.start();
    }

    @Override
    protected void onStop() {
        stopWorker();
        log("WatchEvents demo: stopped");
    }

    @Override
    protected void onDestroy() {
        stopWorker();
    }

    private void emitDemoEvents() {
        if (!waitWhileStarted(FIRST_DELAY_MS)) {
            return;
        }
        emitDemoEvent();
        while (waitWhileStarted(REPEAT_MS)) {
            emitDemoEvent();
        }
    }

    /** Sleep in short polls so a stop is noticed promptly, not after the full delay. */
    private boolean waitWhileStarted(final long millis) {
        final long deadline = System.currentTimeMillis() + millis;
        while (isStarted()) {
            final long remaining = deadline - System.currentTimeMillis();
            if (remaining <= 0) {
                return true;
            }
            try {
                Thread.sleep(Math.min(remaining, 100L));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return false;
            }
        }
        return false;
    }

    private void emitDemoEvent() {
        try {
            final WatchEventsOutput output = new WatchEventsOutput();
            output.setEventId("demo-event-" + (++eventCounter));
            final String eventName = activityConfig == null ? null
                    : activityConfig.getEventName();
            output.setPayload(eventName == null || eventName.isEmpty() ? "orders" : eventName);
            output.setReceivedAt(LocalDateTime.now().toString());
            emit(output);
            log("WatchEvents demo: event emitted (eventId=" + output.getEventId()
                    + ", payload=" + output.getPayload() + ")");
        } catch (RuntimeException e) {
            log("WatchEvents demo: failed to emit event: " + e.getMessage());
        }
    }

    private void stopWorker() {
        final Thread thread = worker;
        worker = null;
        if (thread != null) {
            thread.interrupt();
        }
    }

    /**
     * Log through BW's activity logger when the engine has provided one
     * (its plain-text overload is {@code debug(String)}); otherwise fall
     * back to stdout so the demo is still visible in a plain console.
     */
    private void log(final String message) {
        try {
            if (eventSourceContext != null) {
                final ActivityLogger logger = eventSourceContext.getActivityLogger(getClass());
                if (logger != null) {
                    logger.debug(message);
                    return;
                }
            }
        } catch (RuntimeException ignored) {
            // fall through to stdout below
        }
        System.out.println(message);
    }
}
