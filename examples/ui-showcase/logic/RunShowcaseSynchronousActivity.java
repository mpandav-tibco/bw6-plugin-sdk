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
        // Demo logic: echo the request together with the property values set
        // on the General tab, so a run shows that the new controls (file,
        // directory, datetime, target activity) reached the runtime.
        output.setResponse("RunShowcase got '" + input.getRequest()
                + "' (configFile=" + activityConfig.getConfigFile()
                + ", workDir=" + activityConfig.getWorkDir()
                + ", runAt=" + activityConfig.getRunAt()
                + ", targetActivity=" + activityConfig.getTargetActivity() + ")");
        return output;
    }
}
