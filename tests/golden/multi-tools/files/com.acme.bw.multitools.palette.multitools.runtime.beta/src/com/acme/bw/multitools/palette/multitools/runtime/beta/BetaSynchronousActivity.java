package com.acme.bw.multitools.palette.multitools.runtime.beta;

import com.acme.bw.multitools.palette.multitools.model.beta.multitools.Beta;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the Beta activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (BetaInput, BetaOutput) and all BW plumbing live in
 * the generated BetaActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getFactor()  - Factor
 */
public class BetaSynchronousActivity<N> extends BetaActivityBase<N> {

    @Property
    public Beta activityConfig;

    @Override
    protected BetaOutput execute(final BetaInput input) throws Exception {
        final BetaOutput output = new BetaOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getValue() -> Integer  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setDoubled(<Integer>)  (required)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
