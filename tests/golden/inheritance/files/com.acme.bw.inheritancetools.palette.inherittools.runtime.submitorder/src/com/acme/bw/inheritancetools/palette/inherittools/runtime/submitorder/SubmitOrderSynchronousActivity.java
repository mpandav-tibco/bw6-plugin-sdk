package com.acme.bw.inheritancetools.palette.inherittools.runtime.submitorder;

import com.acme.bw.inheritancetools.palette.inherittools.model.submitorder.inherittools.SubmitOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the SubmitOrder activity - YOURS to edit.
 *
 * SubmitOrder extends the abstract BaseCall template in palette.yaml, so it
 * inherits the endpoint/timeout properties, the correlationId input, the
 * result output and the errorCode/errorMsg fault fields from BaseCall, and
 * adds its own detail fault field.
 */
public class SubmitOrderSynchronousActivity<N> extends SubmitOrderActivityBase<N> {

    @Property
    public SubmitOrder activityConfig;

    @Override
    protected SubmitOrderOutput execute(final SubmitOrderInput input) throws Exception {
        final SubmitOrderOutput output = new SubmitOrderOutput();
        output.setResult("submitted:" + input.getPayload());
        output.setConfirmation(input.getCorrelationId());
        return output;
    }
}
