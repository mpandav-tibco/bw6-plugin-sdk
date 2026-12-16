package com.acme.bw.inheritancetools.palette.inherittools.runtime.fetchorder;

import com.acme.bw.inheritancetools.palette.inherittools.model.fetchorder.inherittools.FetchOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the FetchOrder activity - YOURS to edit.
 *
 * FetchOrder extends the abstract BaseCall template in palette.yaml, so it
 * inherits the endpoint/timeout properties, the correlationId input, the
 * result output and the errorCode/errorMsg fault fields from BaseCall. Its
 * own timeout property overrides the base default (60s here, 30s on
 * SubmitOrder), and retries is an addition of this activity only.
 */
public class FetchOrderSynchronousActivity<N> extends FetchOrderActivityBase<N> {

    @Property
    public FetchOrder activityConfig;

    @Override
    protected FetchOrderOutput execute(final FetchOrderInput input) throws Exception {
        if (input.getOrderId() == null || input.getOrderId().isBlank()) {
            // Typed fault from the fault fields inherited from BaseCall.
            final FetchOrderFault fault = new FetchOrderFault();
            fault.setErrorCode("MISSING_ORDER_ID");
            fault.setErrorMsg("orderId must not be empty");
            throw new FetchOrderFaultException("MISSING_ORDER_ID", "orderId must not be empty", fault);
        }
        // endpoint/timeout are inherited properties; retries is FetchOrder's own.
        final String endpoint = activityConfig == null ? "" : activityConfig.getEndpoint();
        final String timeout = activityConfig == null ? "" : activityConfig.getTimeout();
        final String retries = activityConfig == null ? "" : activityConfig.getRetries();
        final FetchOrderOutput output = new FetchOrderOutput();
        output.setResult("fetched:" + input.getOrderId() + " from " + endpoint
                + " (timeout " + timeout + "s, retries " + retries + ")");
        // correlationId is the input field inherited from BaseCall.
        output.setConfirmation(input.getCorrelationId());
        return output;
    }
}
