package com.acme.bw.connect.palette.acmeconnect.runtime;

import com.acme.bw.connect.palette.acmeconnect.model.acmeconnect.TransformOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the TransformOrder activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (TransformOrderInput, TransformOrderOutput) and all BW plumbing live in
 * the generated TransformOrderActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getStrictMode()  - Strict mode
 *   activityConfig.getRetryCount()  - Retry Count
 */
public class TransformOrderSynchronousActivity<N> extends TransformOrderActivityBase<N> {

    @Property
    public TransformOrder activityConfig;

    @Override
    protected TransformOrderOutput execute(final TransformOrderInput input) throws Exception {
        final TransformOrderOutput output = new TransformOrderOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getOrderId() -> String  (required)
        //   input.getItems() -> List<TransformOrderInput.Item>  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setOrderId(<String>)  (required)
        //   output.setItemCount(<Integer>)  (required)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
