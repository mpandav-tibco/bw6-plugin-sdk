package com.acme.bw.signaltools.palette.signaltools.runtime.signalreceived;

import com.acme.bw.signaltools.palette.signaltools.model.signalreceived.signaltools.SignalReceived;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.ActivityLogger;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the SignalReceived event source - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is). This example copy is filled
 * in so the demo process does something: {@code onStart} starts a daemon
 * thread that waits about 3 seconds, emits one demo signal, and then emits
 * again every about 10 seconds while the event source is started.
 *
 * The event type (SignalReceivedOutput) and all BW plumbing live in the
 * generated SignalReceivedActivityBase; call emit(...) for every event.
 * Activity properties are available through activityConfig, for example
 * {@code activityConfig.getSignalName()}.
 */
public class SignalReceivedEventSource<N> extends SignalReceivedActivityBase<N> {

    private static final long FIRST_DELAY_MS = 3000L;
    private static final long REPEAT_MS = 10000L;

    @Property
    public SignalReceived activityConfig;

    private volatile Thread worker;

    @Override
    protected void onStart() throws ActivityLifecycleFault {
        log("SignalReceived demo: started, first signal in about 3 seconds");
        Thread thread = new Thread(this::emitDemoSignals, "signalreceived-demo");
        thread.setDaemon(true);
        worker = thread;
        thread.start();
    }

    @Override
    protected void onStop() {
        stopWorker();
        log("SignalReceived demo: stopped");
    }

    @Override
    protected void onDestroy() {
        stopWorker();
    }

    private void emitDemoSignals() {
        if (!waitWhileStarted(FIRST_DELAY_MS)) {
            return;
        }
        emitDemoSignal();
        while (waitWhileStarted(REPEAT_MS)) {
            emitDemoSignal();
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

    private void emitDemoSignal() {
        try {
            final SignalReceivedOutput output = new SignalReceivedOutput();
            output.setSignalId("demo-signal-1");
            final String signalName = activityConfig == null ? null
                    : activityConfig.getSignalName();
            output.setPayload(signalName == null ? "" : signalName);
            emit(output);
            log("SignalReceived demo: signal emitted (signalId=demo-signal-1, payload="
                    + output.getPayload() + ")");
        } catch (RuntimeException e) {
            log("SignalReceived demo: failed to emit signal: " + e.getMessage());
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
