package com.acme.bw.demotools.palette.demotools.runtime.priceorder;

import java.math.BigDecimal;
import java.math.RoundingMode;

import com.acme.bw.demotools.palette.demotools.model.priceorder.demotools.PriceOrder;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the PriceOrder activity - YOURS to edit.
 *
 * Prices an order: validates the line items, applies discounts from the
 * discount code and the customer segment, adds tax from the activity
 * configuration and shipping, and returns a structured priced order.
 *
 * PaletteKit created this file once and never overwrites it. The input and
 * output types (PriceOrderInput, PriceOrderOutput) and all BW plumbing live in
 * the generated PriceOrderActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getTaxRate()  - Tax Rate (%)
 */
public class PriceOrderSynchronousActivity<N> extends PriceOrderActivityBase<N> {

    private static final BigDecimal HUNDRED = new BigDecimal("100");
    private static final BigDecimal TEN_PERCENT = new BigDecimal("0.10");
    private static final BigDecimal FIVE_PERCENT = new BigDecimal("0.05");
    private static final BigDecimal EXPRESS_SHIPPING = new BigDecimal("25.00");
    private static final BigDecimal STANDARD_SHIPPING = new BigDecimal("10.00");
    private static final BigDecimal FREE_SHIPPING_THRESHOLD = new BigDecimal("500.00");

    @Property
    public PriceOrder activityConfig;

    @Override
    protected PriceOrderOutput execute(final PriceOrderInput input) throws Exception {
        final String segment = input.getCustomer() == null ? null : input.getCustomer().getSegment();
        final boolean express = input.getShipping() != null
                && Boolean.TRUE.equals(input.getShipping().getExpress());

        if (input.getItems().isEmpty()) {
            // Typed fault: the process can read errorCode/errorMsg from the fault variable.
            final PriceOrderFault fault = new PriceOrderFault();
            fault.setErrorCode("EMPTY_ORDER");
            fault.setErrorMsg("Order [" + input.getOrderId() + "] contains no items");
            throw new PriceOrderFaultException(fault.getErrorCode(), fault.getErrorMsg(), fault);
        }

        final PriceOrderOutput output = new PriceOrderOutput();
        BigDecimal subtotal = BigDecimal.ZERO;
        for (PriceOrderInput.Item item : input.getItems()) {
            final int quantity = item.getQuantity() == null ? 0 : item.getQuantity();
            if (quantity <= 0 || item.getUnitPrice() == null) {
                final PriceOrderFault fault = new PriceOrderFault();
                fault.setErrorCode(quantity <= 0 ? "INVALID_QUANTITY" : "MISSING_PRICE");
                fault.setErrorMsg(quantity <= 0
                        ? "Invalid quantity for SKU [" + item.getSku() + "]"
                        : "Missing unit price for SKU [" + item.getSku() + "]");
                fault.setSku(item.getSku());
                throw new PriceOrderFaultException(fault.getErrorCode(), fault.getErrorMsg(), fault);
            }
            final BigDecimal extended = item.getUnitPrice().multiply(BigDecimal.valueOf(quantity));
            subtotal = subtotal.add(extended);

            final PriceOrderOutput.LineItem line = new PriceOrderOutput.LineItem();
            line.setSku(item.getSku());
            line.setQuantity(quantity);
            line.setUnitPrice(money(item.getUnitPrice()));
            line.setExtendedPrice(money(extended));
            output.getLineItems().add(line);
        }

        BigDecimal discount = BigDecimal.ZERO;
        final String code = input.getDiscountCode();
        if (code != null && code.toUpperCase().startsWith("SAVE")) {
            discount = discount.add(subtotal.multiply(TEN_PERCENT));
        }
        if ("GOLD".equals(segment)) {
            discount = discount.add(subtotal.multiply(FIVE_PERCENT));
        }
        if (discount.compareTo(subtotal) > 0) {
            discount = subtotal;
        }

        final BigDecimal taxable = subtotal.subtract(discount);
        final BigDecimal taxRate = activityConfig == null ? BigDecimal.ZERO : parseRate(activityConfig.getTaxRate());
        final BigDecimal tax = taxable.multiply(taxRate).divide(HUNDRED, 2, RoundingMode.HALF_UP);

        BigDecimal shippingCost = express ? EXPRESS_SHIPPING : STANDARD_SHIPPING;
        if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0) {
            shippingCost = BigDecimal.ZERO;
        }

        output.setOrderId(input.getOrderId() == null ? "" : input.getOrderId());
        output.setCustomerSegment(segment == null ? "" : segment);
        output.setSubtotal(money(subtotal));
        output.setDiscount(money(discount));
        output.setTax(money(tax));
        output.setShipping(money(shippingCost));
        output.setTotal(money(taxable.add(tax).add(shippingCost)));
        output.setCurrency("USD");
        return output;
    }

    private static BigDecimal money(final BigDecimal value) {
        return value.setScale(2, RoundingMode.HALF_UP);
    }

    private static BigDecimal parseRate(final String value) {
        return value == null || value.trim().isEmpty() ? BigDecimal.ZERO : new BigDecimal(value.trim());
    }
}
