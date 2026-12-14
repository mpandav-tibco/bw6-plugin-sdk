package com.acme.bw.multitools.palette.multitools.runtime.alpha;

import com.acme.bw.multitools.palette.multitools.model.alpha.multitools.Alpha;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the Alpha activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (AlphaInput, AlphaOutput) and all BW plumbing live in
 * the generated AlphaActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getMode()  - Mode
 */
public class AlphaSynchronousActivity<N> extends AlphaActivityBase<N> {

    @Property
    public Alpha activityConfig;

    @Override
    protected AlphaOutput execute(final AlphaInput input) throws Exception {
        final AlphaOutput output = new AlphaOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getText() -> String  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setResult(<String>)  (required)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
