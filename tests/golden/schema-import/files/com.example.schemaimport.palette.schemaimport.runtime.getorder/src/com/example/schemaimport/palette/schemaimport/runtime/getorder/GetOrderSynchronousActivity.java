package com.example.schemaimport.palette.schemaimport.runtime.getorder;

import java.math.BigDecimal;

import com.example.schemaimport.palette.schemaimport.model.getorder.schemaimport.GetOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the GetOrder activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (GetOrderInput, GetOrderOutput) and all BW plumbing live in
 * the generated GetOrderActivityBase.
 *
 * Activity properties available through activityConfig:
 *   (this activity declares no properties)
 */
public class GetOrderSynchronousActivity<N> extends GetOrderActivityBase<N> {

    @Property
    public GetOrder activityConfig;

    @Override
    protected GetOrderOutput execute(final GetOrderInput input) throws Exception {
        final GetOrderOutput output = new GetOrderOutput();
        output.setOrderId(input.getOrderId() == null ? "" : input.getOrderId());
        output.setTotal(BigDecimal.ZERO);
        output.setCurrency("USD");
        return output;
    }
}
