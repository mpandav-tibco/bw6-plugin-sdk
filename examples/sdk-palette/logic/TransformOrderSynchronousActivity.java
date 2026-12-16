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
        // Real (demo) logic for this example: pass the order id through and
        // count the items. In strict mode (the default, "true" in the
        // General tab) an order with no items, or an item without a sku,
        // faults instead of being passed on.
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
        final boolean strict = !"false".equalsIgnoreCase(activityConfig.getStrictMode());
        final int itemCount = input.getItems() == null ? 0 : input.getItems().size();
        if (strict && itemCount == 0) {
            throw new IllegalArgumentException("order " + input.getOrderId() + " has no items");
        }
        if (input.getItems() != null) {
            for (final TransformOrderInput.Item item : input.getItems()) {
                if (strict && (item.getSku() == null || item.getSku().isEmpty())) {
                    throw new IllegalArgumentException(
                            "order " + input.getOrderId() + " has an item without a sku");
                }
            }
        }
        final TransformOrderOutput output = new TransformOrderOutput();
        output.setOrderId(input.getOrderId());
        output.setItemCount(itemCount);
        return output;
    }
}
