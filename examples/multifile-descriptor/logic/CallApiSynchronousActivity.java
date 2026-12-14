package com.acme.bw.filesplit.palette.filesplit.runtime;

import com.acme.bw.filesplit.palette.filesplit.model.filesplit.CallApi;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the CallApi activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (CallApiInput, CallApiOutput) and all BW plumbing live in
 * the generated CallApiActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getHttpConnection()  - HTTP Connection
 *   activityConfig.getPath()  - Path
 *   activityConfig.getMethod()  - Method
 */
public class CallApiSynchronousActivity<N> extends CallApiActivityBase<N> {

    @Property
    public CallApi activityConfig;

    @Override
    protected CallApiOutput execute(final CallApiInput input) throws Exception {
        final CallApiOutput output = new CallApiOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getRequestBody() -> String  (optional)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setStatusCode(<Integer>)  (required)
        //   output.setResponseBody(<String>)  (required)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
