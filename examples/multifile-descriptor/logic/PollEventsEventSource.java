package com.acme.bw.filesplit.palette.filesplit.runtime;

import java.time.OffsetDateTime;

import com.acme.bw.filesplit.palette.filesplit.model.filesplit.PollEvents;
import com.acme.bw.filesplit.sharedresource.oauth2client.runtime.OAuth2ClientResource;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the PollEvents event source - YOURS to edit.
 *
 * PollEvents is a starter (event source): it has no input. Instead it emits
 * events, and every emitted event starts one process instance carrying the
 * PollEventsOutput fields below. This teaching implementation emits a single
 * sample event when the starter starts, so you can see the wiring work end
 * to end. A real implementation replaces the body of {@code onStart()} with a
 * polling loop: while {@code isStarted()}, fetch new events from the endpoint
 * described by the bound OAuth2Client resource (token URL, client id/secret),
 * call {@code emit(...)} for each one, then sleep for the Poll Interval
 * property ({@code activityConfig.getIntervalSec()}).
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * The event type (PollEventsOutput) and all BW plumbing live in the generated
 * PollEventsActivityBase; call emit(...) for every event. You may also override onInit,
 * onStop and onDestroy (no-op hooks in the base class) when the trigger needs
 * setup or teardown, and poll isStarted() while producing events.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getOauth2Client()  - OAuth2 Client
 *   activityConfig.getIntervalSec()  - Poll Interval (s)
 */
public class PollEventsEventSource<N> extends PollEventsActivityBase<N> {

    @Property
    public PollEvents activityConfig;

    /** The shared resource picked in this activity's resource property; injected by BW. */
    @Property(name = "Oauth2Client")
    public OAuth2ClientResource oauth2Client;

    @Override
    protected void onStart() throws ActivityLifecycleFault {
        final PollEventsOutput output = new PollEventsOutput();
        output.setEventId("sample-1");
        output.setPayload("{}");
        output.setReceivedAt(OffsetDateTime.now().toString());
        emit(output);   // start one process instance with this event
    }
}
