package com.acme.bw.inheritancetools.palette.inherittools.runtime.fetchorder;

import com.acme.bw.inheritancetools.palette.inherittools.model.fetchorder.inherittools.FetchOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the FetchOrder activity - YOURS to edit.
 *
 * FetchOrder extends the abstract BaseCall template in palette.yaml, so it
 * inherits the endpoint/timeout properties, the correlationId input, the
 * result output and the errorCode/errorMsg fault fields from BaseCall.
 */
public class FetchOrderSynchronousActivity<N> extends FetchOrderActivityBase<N> {

    @Property
    public FetchOrder activityConfig;

    @Override
    protected FetchOrderOutput execute(final FetchOrderInput input) throws Exception {
        final FetchOrderOutput output = new FetchOrderOutput();
        output.setResult("fetched:" + input.getOrderId());
        output.setConfirmation(input.getCorrelationId());
        return output;
    }
}
