package com.acme.bw.multitools.palette.multitools.runtime.alpha;

import com.acme.bw.multitools.palette.multitools.model.alpha.multitools.Alpha;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the Alpha activity - YOURS to edit.
 *
 * Alpha is the "inline schema" activity in this palette: the input/output
 * fields below are fixed in palette.yaml, so there are no Input/Output
 * Editor tabs and the logic always reads `text` and always writes `result`.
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
        final String text = input.getText();
        if (text == null || text.isEmpty()) {
            // Any exception thrown here becomes an activity fault in the process.
            throw new IllegalArgumentException("text must not be empty");
        }
        final String mode = activityConfig == null || activityConfig.getMode() == null
                ? "a" : activityConfig.getMode();
        final AlphaOutput output = new AlphaOutput();
        output.setResult(mode + ": " + text);
        return output;
    }
}
