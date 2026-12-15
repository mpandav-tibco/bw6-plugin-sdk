package com.acme.bw.signaltools.palette.signaltools.runtime;

import com.acme.bw.signaltools.palette.signaltools.model.signaltools.SignalReceived;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the SignalReceived event source - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * The event type (SignalReceivedOutput) and all BW plumbing live in the generated
 * SignalReceivedActivityBase; call emit(...) for every event. You may also override onInit,
 * onStop and onDestroy (no-op hooks in the base class) when the trigger needs
 * setup or teardown, and poll isStarted() while producing events.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getSignalName()  - Signal Name
 */
public class SignalReceivedEventSource<N> extends SignalReceivedActivityBase<N> {

    @Property
    public SignalReceived activityConfig;

    @Override
    protected void onStart() throws ActivityLifecycleFault {
        final SignalReceivedOutput output = new SignalReceivedOutput();
        // TODO: implement the trigger; call emit(output) for every event.
        //
        // Output (fill these before emitting; required fields must be set or
        // emit(...) raises IllegalStateException):
        //   output.setSignalId(<String>)  (required)
        //   output.setPayload(<String>)  (required)
        //
        // emit(output);   // start one process instance with this event
    }
}
