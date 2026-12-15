package com.acme.bw.propertyrules.palette.propertyrules.runtime;

import com.acme.bw.propertyrules.palette.propertyrules.model.propertyrules.FetchData;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the FetchData activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (FetchDataInput, FetchDataOutput) and all BW plumbing live in
 * the generated FetchDataActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getAuthType()  - Auth Type
 *   activityConfig.getUsername()  - Username
 *   activityConfig.getPassword()  - Password
 *   activityConfig.getUseProxy()  - Use Proxy
 *   activityConfig.getProxyHost()  - Proxy Host
 *   activityConfig.getTraceEnabled()  - Trace Enabled
 *   activityConfig.getTracePath()  - Trace Path
 *   activityConfig.getDiagnosticNote()  - Diagnostic Note
 */
public class FetchDataSynchronousActivity<N> extends FetchDataActivityBase<N> {

    @Property
    public FetchData activityConfig;

    @Override
    protected FetchDataOutput execute(final FetchDataInput input) throws Exception {
        final FetchDataOutput output = new FetchDataOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getRequestId() -> String  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setStatus(<String>)  (required)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
