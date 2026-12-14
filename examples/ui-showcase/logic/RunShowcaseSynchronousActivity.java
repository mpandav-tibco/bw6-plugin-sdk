package com.acme.bw.uishowcase.palette.uishowcase.runtime;

import com.acme.bw.uishowcase.palette.uishowcase.model.uishowcase.RunShowcase;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the RunShowcase activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (RunShowcaseInput, RunShowcaseOutput) and all BW plumbing live in
 * the generated RunShowcaseActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getShowcaseClient()  - Showcase Client
 */
public class RunShowcaseSynchronousActivity<N> extends RunShowcaseActivityBase<N> {

    @Property
    public RunShowcase activityConfig;

    @Override
    protected RunShowcaseOutput execute(final RunShowcaseInput input) throws Exception {
        final RunShowcaseOutput output = new RunShowcaseOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getRequest() -> String  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setResponse(<String>)  (required)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
