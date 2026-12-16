package com.acme.bw.multitools.palette.multitools.runtime.beta;

import com.acme.bw.multitools.palette.multitools.model.beta.multitools.Beta;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the Beta activity - YOURS to edit.
 *
 * Beta is the "dynamic schema" activity in this palette: by default it reads
 * the `value` field from palette.yaml and writes `doubled`, but in Studio the
 * user can pick a different input/output element in the Input/Output Editor
 * tabs. That selection is stored in the activity model and available here as
 * activityConfig.getInputElementQName() / getOutputElementQName()
 * (null means "descriptor default", which is what this implementation handles).
 * Honouring a custom element is your code's job - see the descriptor
 * reference, "Schema mode".
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (BetaInput, BetaOutput) and all BW plumbing live in
 * the generated BetaActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getFactor()  - Factor (a multiplier, as text; default "2")
 */
public class BetaSynchronousActivity<N> extends BetaActivityBase<N> {

    @Property
    public Beta activityConfig;

    @Override
    protected BetaOutput execute(final BetaInput input) throws Exception {
        if (input.getValue() == null) {
            throw new IllegalArgumentException("value must not be null");
        }
        final int factor = parseFactor();
        final BetaOutput output = new BetaOutput();
        output.setDoubled(input.getValue() * factor);
        return output;
    }

    private int parseFactor() {
        if (activityConfig == null || activityConfig.getFactor() == null) {
            return 2;
        }
        try {
            return Integer.parseInt(activityConfig.getFactor().trim());
        } catch (NumberFormatException e) {
            return 2;
        }
    }
}
