package com.acme.bw.inheritancetools.palette.inherittools.runtime.submitorder;

import com.acme.bw.inheritancetools.palette.inherittools.model.submitorder.inherittools.SubmitOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the SubmitOrder activity - YOURS to edit.
 *
 * SubmitOrder extends the abstract BaseCall template in palette.yaml, so it
 * inherits the endpoint/timeout properties, the correlationId input, the
 * result output and the errorCode/errorMsg fault fields from BaseCall, and
 * adds its own detail fault field. It does not override timeout, so it keeps
 * the base default (30s; FetchOrder overrides it to 60s).
 */
public class SubmitOrderSynchronousActivity<N> extends SubmitOrderActivityBase<N> {

    @Property
    public SubmitOrder activityConfig;

    @Override
    protected SubmitOrderOutput execute(final SubmitOrderInput input) throws Exception {
        if (input.getPayload() == null || input.getPayload().isBlank()) {
            // Typed fault: errorCode/errorMsg inherited from BaseCall, detail
            // is SubmitOrder's own additional fault field.
            final SubmitOrderFault fault = new SubmitOrderFault();
            fault.setErrorCode("MISSING_PAYLOAD");
            fault.setErrorMsg("payload must not be empty");
            fault.setDetail("payload must not be empty");
            throw new SubmitOrderFaultException("MISSING_PAYLOAD", "payload must not be empty", fault);
        }
        // endpoint/timeout are inherited properties; retries is SubmitOrder's own.
        final String endpoint = activityConfig == null ? "" : activityConfig.getEndpoint();
        final String timeout = activityConfig == null ? "" : activityConfig.getTimeout();
        final String retries = activityConfig == null ? "" : activityConfig.getRetries();
        final SubmitOrderOutput output = new SubmitOrderOutput();
        output.setResult("submitted:" + input.getPayload() + " to " + endpoint
                + " (timeout " + timeout + "s, retries " + retries + ")");
        // correlationId is the input field inherited from BaseCall.
        output.setConfirmation(input.getCorrelationId());
        return output;
    }
}
