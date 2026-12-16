package com.example.schemaimport.palette.schemaimport.runtime.lookuporder;

import java.math.BigDecimal;

import com.example.schemaimport.palette.schemaimport.model.lookuporder.schemaimport.LookupOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the LookupOrder activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (LookupOrderInput, LookupOrderOutput) and all BW plumbing live in
 * the generated LookupOrderActivityBase. The fields come from the inline
 * types schema of schemas/service.wsdl: the input was selected by WSDL
 * message (inputSchema message: GetOrder) and the output by element
 * (outputSchema element: GetOrderResponse). This activity declares no
 * faultSchema, so an exception thrown here becomes a plain fault carrying
 * its message.
 *
 * Activity properties available through activityConfig:
 *   (this activity declares no properties)
 */
public class LookupOrderSynchronousActivity<N> extends LookupOrderActivityBase<N> {

    @Property
    public LookupOrder activityConfig;

    @Override
    protected LookupOrderOutput execute(final LookupOrderInput input) throws Exception {
        if (input.getOrderId() == null || input.getOrderId().isBlank()) {
            throw new IllegalArgumentException("orderId must not be empty");
        }
        // Stand-in for a real lookup through the order service: echo the id
        // and return a zero total. Replace this body with the service call;
        // keep the required orderId/total outputs set on every path.
        final LookupOrderOutput output = new LookupOrderOutput();
        output.setOrderId(input.getOrderId());
        output.setTotal(BigDecimal.ZERO);
        return output;
    }
}
