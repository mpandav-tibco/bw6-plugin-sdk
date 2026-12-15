package com.acme.bw.tabtools.palette.tabtools.runtime;

import com.acme.bw.tabtools.palette.tabtools.model.tabtools.FetchReport;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the FetchReport activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (FetchReportInput, FetchReportOutput) and all BW plumbing live in
 * the generated FetchReportActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getEndpoint()  - Endpoint
 *   activityConfig.getTimeout()  - Timeout (seconds)
 *   activityConfig.getDebugLevel()  - Debug Level
 *   activityConfig.getTraceFile()  - Trace File
 */
public class FetchReportSynchronousActivity<N> extends FetchReportActivityBase<N> {

    @Property
    public FetchReport activityConfig;

    @Override
    protected FetchReportOutput execute(final FetchReportInput input) throws Exception {
        final FetchReportOutput output = new FetchReportOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getReportId() -> String  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setReportText(<String>)  (required)
        //   output.setDebugLevel(<String>)  (optional)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
