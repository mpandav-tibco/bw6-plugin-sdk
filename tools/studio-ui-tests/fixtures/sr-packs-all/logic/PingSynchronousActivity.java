package com.acme.bw.srpackstest.palette.srpacksall.runtime;

import com.acme.bw.srpackstest.palette.srpacksall.model.srpacksall.Ping;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the Ping activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (PingInput, PingOutput) and all BW plumbing live in
 * the generated PingActivityBase.
 * Inside execute(...), the current job's ProcessContext is available via processContext().
 *
 * Activity properties available through activityConfig:
 *   (this activity declares no properties)
 */
public class PingSynchronousActivity<N> extends PingActivityBase<N> {

    @Property
    public Ping activityConfig;

    @Override
    protected PingOutput execute(final PingInput input) throws Exception {
        final PingOutput output = new PingOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getMessage() -> String  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setEcho(<String>)  (required)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
