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
        // Demo logic: build a report line from the General-tab properties and
        // echo the Diagnostics-tab debug level (a custom tab property that the
        // hand-written section edits).
        output.setReportText("Report " + input.getReportId() + " from "
                + activityConfig.getEndpoint() + " (timeout "
                + activityConfig.getTimeout() + "s)");
        output.setDebugLevel(activityConfig.getDebugLevel());
        return output;
    }
}
