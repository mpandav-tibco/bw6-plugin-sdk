package com.acme.bw.dynamictools.palette.dynamictools.runtime;

import com.acme.bw.dynamictools.palette.dynamictools.model.dynamictools.RouteMessage;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the RouteMessage activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (RouteMessageInput, RouteMessageOutput) and all BW plumbing live in
 * the generated RouteMessageActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getRoutingKey()  - Routing Key
 *   activityConfig.getFailOnUnknown()  - Fail On Unknown
 */
public class RouteMessageSynchronousActivity<N> extends RouteMessageActivityBase<N> {

    @Property
    public RouteMessage activityConfig;

    @Override
    protected RouteMessageOutput execute(final RouteMessageInput input) throws Exception {
        final RouteMessageOutput output = new RouteMessageOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   (no input fields)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   (no output fields)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
