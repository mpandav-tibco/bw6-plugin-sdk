package com.acme.bw.tabtools.palette.tabtools.runtime.fetchreport;

import com.acme.bw.tabtools.palette.tabtools.model.fetchreport.tabtools.FetchReport;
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
        // echo the Diagnostics-tab values. debugLevel and traceFile are
        // model-only properties (tab: Diagnostics in palette.yaml): the
        // hand-written FetchReportDiagnosticsSection binds them in Studio,
        // and they arrive here through the same activityConfig getters as
        // the generated General/Advanced properties.
        // activityContext is null in engine-free unit tests, which call
        // execute(input) directly; guard the logger call.
        if (activityContext != null) {
            activityContext.getActivityLogger(getClass()).debug(
                    "FetchReport job=" + (processContext() == null ? null : processContext().getJobId())
                            + " debugLevel=" + activityConfig.getDebugLevel()
                            + " traceFile=" + activityConfig.getTraceFile());
        }
        final StringBuilder text = new StringBuilder("Report ")
                .append(input.getReportId()).append(" from ")
                .append(activityConfig.getEndpoint()).append(" (timeout ")
                .append(activityConfig.getTimeout()).append("s)");
        if (activityConfig.getTraceFile() != null && !activityConfig.getTraceFile().isEmpty()) {
            text.append(" trace to ").append(activityConfig.getTraceFile());
        }
        output.setReportText(text.toString());
        output.setDebugLevel(activityConfig.getDebugLevel());
        return output;
    }
}
