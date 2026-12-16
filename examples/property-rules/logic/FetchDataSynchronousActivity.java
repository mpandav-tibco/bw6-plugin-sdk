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
 *
 * <p>The visibleWhen/enabledWhen/requiredWhen rules in palette.yaml only
 * shape the Studio form: they hide, disable and star-mark controls while the
 * designer edits. They do not stop a process that was saved with incomplete
 * values, so this class re-checks the same conditions at run time.
 */
public class FetchDataSynchronousActivity<N> extends FetchDataActivityBase<N> {

    @Property
    public FetchData activityConfig;

    @Override
    protected FetchDataOutput execute(final FetchDataInput input) throws Exception {
        if (input.getRequestId() == null || input.getRequestId().isEmpty()) {
            throw new IllegalArgumentException("requestId must not be empty");
        }

        // activityConfig getters return the configured text: boolean
        // properties such as Use Proxy arrive as the string "true".
        final String authType = activityConfig.getAuthType();
        final boolean useProxy = "true".equals(activityConfig.getUseProxy());
        final boolean traceEnabled = "true".equals(activityConfig.getTraceEnabled());

        // activityContext is null in engine-free unit tests, which call
        // execute(input) directly; guard the logger call.
        if (activityContext != null) {
            activityContext.getActivityLogger(getClass()).debug(
                    "FetchData job=" + (processContext() == null ? null : processContext().getJobId())
                            + " requestId=" + input.getRequestId() + " authType=" + authType
                            + " useProxy=" + useProxy);
        }

        // requiredWhen only adds " *" to the Username/Password labels in
        // Studio. Enforce the same requirement here, at run time.
        if ("BASIC".equals(authType)
                && (isEmpty(activityConfig.getUsername()) || isEmpty(activityConfig.getPassword()))) {
            throw new IllegalArgumentException(
                    "username and password are required when Auth Type is BASIC");
        }

        final StringBuilder status = new StringBuilder("FETCH ")
                .append(input.getRequestId()).append(" auth=").append(authType);
        if ("BASIC".equals(authType)) {
            status.append(" user=").append(activityConfig.getUsername());
        }
        if (useProxy && !isEmpty(activityConfig.getProxyHost())) {
            status.append(" proxy=").append(activityConfig.getProxyHost());
        }
        if (traceEnabled && !isEmpty(activityConfig.getTracePath())) {
            status.append(" trace=").append(activityConfig.getTracePath());
        }

        final FetchDataOutput output = new FetchDataOutput();
        output.setStatus(status.toString());
        return output;
    }

    private static boolean isEmpty(final String value) {
        return value == null || value.isEmpty();
    }
}
