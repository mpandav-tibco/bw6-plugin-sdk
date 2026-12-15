package com.acme.bw.demotools.palette.demotools.runtime;

import com.acme.bw.demotools.palette.demotools.model.demotools.PriceOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the PriceOrder activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (PriceOrderInput, PriceOrderOutput) and all BW plumbing live in
 * the generated PriceOrderActivityBase.
 * Inside execute(...), the current job's ProcessContext is available via processContext().
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getTaxRate()  - Tax Rate (%)
 */
public class PriceOrderSynchronousActivity<N> extends PriceOrderActivityBase<N> {

    @Property
    public PriceOrder activityConfig;

    @Override
    protected PriceOrderOutput execute(final PriceOrderInput input) throws Exception {
        final PriceOrderOutput output = new PriceOrderOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getOrderId() -> String  (required)
        //   input.getCustomer() -> PriceOrderInput.Customer  (required)
        //   input.getItems() -> List<PriceOrderInput.Item>  (required)
        //   input.getDiscountCode() -> String  (optional)
        //   input.getShipping() -> PriceOrderInput.Shipping  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setOrderId(<String>)  (required)
        //   output.setCustomerSegment(<String>)  (required)
        //   output.getLineItems().add(<PriceOrderOutput.LineItem>)  (required)
        //   output.setSubtotal(<BigDecimal>)  (required)
        //   output.setDiscount(<BigDecimal>)  (required)
        //   output.setTax(<BigDecimal>)  (required)
        //   output.setShipping(<BigDecimal>)  (required)
        //   output.setTotal(<BigDecimal>)  (required)
        //   output.setCurrency(<String>)  (required)
        //
        // Throw any exception to raise an activity fault.
        // To give the process fault data, build a PriceOrderFault and throw a
        // PriceOrderFaultException(code, message, fault).
        return output;
    }
}
