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
 * the generated LookupOrderActivityBase.
 *
 * Activity properties available through activityConfig:
 *   (this activity declares no properties)
 */
public class LookupOrderSynchronousActivity<N> extends LookupOrderActivityBase<N> {

    @Property
    public LookupOrder activityConfig;

    @Override
    protected LookupOrderOutput execute(final LookupOrderInput input) throws Exception {
        final LookupOrderOutput output = new LookupOrderOutput();
        output.setOrderId(input.getOrderId() == null ? "" : input.getOrderId());
        output.setTotal(BigDecimal.ZERO);
        return output;
    }
}
