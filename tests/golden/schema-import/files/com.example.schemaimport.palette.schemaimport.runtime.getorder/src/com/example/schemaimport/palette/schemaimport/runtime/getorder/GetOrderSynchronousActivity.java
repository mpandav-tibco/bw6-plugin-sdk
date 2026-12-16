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
 * the generated GetOrderActivityBase. The field shapes themselves - including
 * the nested customer/items objects below - come from schemas/orders.xsd via
 * inputSchema/outputSchema/faultSchema in palette.yaml.
 *
 * Activity properties available through activityConfig:
 *   (this activity declares no properties)
 */
public class GetOrderSynchronousActivity<N> extends GetOrderActivityBase<N> {

    @Property
    public GetOrder activityConfig;

    @Override
    protected GetOrderOutput execute(final GetOrderInput input) throws Exception {
        if (input.getOrderId() == null || input.getOrderId().isBlank()) {
            // Typed fault: the fault fields (errorCode/errorMsg) were imported
            // from OrderFault in schemas/orders.xsd (faultSchema).
            final GetOrderFault fault = new GetOrderFault();
            fault.setErrorCode("MISSING_ORDER_ID");
            fault.setErrorMsg("orderId must not be empty");
            throw new GetOrderFaultException("MISSING_ORDER_ID", "orderId must not be empty", fault);
        }
        // Total the repeating item lines imported from the XSD:
        // items (wrapper) -> item (repeating) -> quantity x unitPrice.
        BigDecimal total = BigDecimal.ZERO;
        if (input.getItems() != null) {
            for (final GetOrderInput.Items.Item item : input.getItems().getItem()) {
                final BigDecimal quantity = item.getQuantity() == null
                        ? BigDecimal.ZERO : BigDecimal.valueOf(item.getQuantity());
                final BigDecimal unitPrice = item.getUnitPrice() == null
                        ? BigDecimal.ZERO : item.getUnitPrice();
                total = total.add(quantity.multiply(unitPrice));
            }
        }
        final GetOrderOutput output = new GetOrderOutput();
        output.setOrderId(input.getOrderId());
        output.setTotal(total);
        output.setCurrency("USD");
        return output;
    }
}
