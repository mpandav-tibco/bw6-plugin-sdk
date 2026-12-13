package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;

import org.genxdm.Model;
import org.genxdm.ProcessingContext;
import org.genxdm.io.FragmentBuilder;

import com.tibco.bw.runtime.ActivityFault;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.ProcessContext;
import com.tibco.bw.runtime.SyncActivity;
import com.tibco.bw.runtime.annotation.Property;
import com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;

/**
 * @@ACTIVITY_NAME@@ activity.
 *
 * Prices an order: validates the line items, applies discounts from the
 * discount code and the customer segment, adds tax from the activity
 * configuration and shipping, and returns a structured priced order.
 */
public class @@ACTIVITY_NAME@@SynchronousActivity<N> extends SyncActivity<N> implements @@PALETTE_UPPER@@Constants {

    private static final BigDecimal HUNDRED = new BigDecimal("100");
    private static final BigDecimal TEN_PERCENT = new BigDecimal("0.10");
    private static final BigDecimal FIVE_PERCENT = new BigDecimal("0.05");
    private static final BigDecimal EXPRESS_SHIPPING = new BigDecimal("25.00");
    private static final BigDecimal STANDARD_SHIPPING = new BigDecimal("10.00");
    private static final BigDecimal FREE_SHIPPING_THRESHOLD = new BigDecimal("500.00");

    @Property
    public @@ACTIVITY_NAME@@ activityConfig;

    @@RESOURCE_FIELD@@

    @Override
    public void init() throws ActivityLifecycleFault {
        super.init();
    }

    @Override
    public void destroy() {
        super.destroy();
    }

    @Override
    public N execute(N input, ProcessContext<N> processContext) throws ActivityFault {
        try {
            final ProcessingContext<N> pc = processContext.getXMLProcessingContext();
            final Model<N> model = pc.getModel();

            final String orderId = childText(model, input, "orderId");
            final N customer = model.getFirstChildElementByName(input, null, "customer");
            final String segment = childText(model, customer, "segment");
            final N shipping = model.getFirstChildElementByName(input, null, "shipping");
            final boolean express = Boolean.parseBoolean(childText(model, shipping, "express"));
            final String discountCode = childText(model, input, "discountCode");

            final N items = model.getFirstChildElementByName(input, null, "items");
            N item = model.getFirstChildElementByName(items, null, "item");
            if (item == null) {
                throw new ActivityFault(activityContext, "Order [" + orderId + "] contains no items");
            }

            BigDecimal subtotal = BigDecimal.ZERO;
            final List<LineItem> lines = new ArrayList<LineItem>();
            while (item != null) {
                final String sku = childText(model, item, "sku");
                final int quantity = Integer.parseInt(childText(model, item, "quantity"));
                final BigDecimal unitPrice = new BigDecimal(childText(model, item, "unitPrice"));
                if (quantity <= 0) {
                    throw new ActivityFault(activityContext, "Invalid quantity for SKU [" + sku + "]");
                }
                final BigDecimal extended = unitPrice.multiply(BigDecimal.valueOf(quantity));
                subtotal = subtotal.add(extended);
                lines.add(new LineItem(sku, quantity, unitPrice, extended));
                item = model.getNextSiblingElementByName(item, null, "item");
            }

            BigDecimal discount = BigDecimal.ZERO;
            if (discountCode != null && discountCode.toUpperCase().startsWith("SAVE")) {
                discount = discount.add(subtotal.multiply(TEN_PERCENT));
            }
            if ("GOLD".equals(segment)) {
                discount = discount.add(subtotal.multiply(FIVE_PERCENT));
            }
            if (discount.compareTo(subtotal) > 0) {
                discount = subtotal;
            }

            final BigDecimal taxable = subtotal.subtract(discount);
            final BigDecimal taxRate = new BigDecimal(
                    emptyToZero(activityConfig == null ? null : activityConfig.get@@PROPERTY_NAME_CAMEL@@()));
            final BigDecimal tax = taxable.multiply(taxRate).divide(HUNDRED, 2, RoundingMode.HALF_UP);

            BigDecimal shippingCost = express ? EXPRESS_SHIPPING : STANDARD_SHIPPING;
            if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0) {
                shippingCost = BigDecimal.ZERO;
            }

            final BigDecimal total = taxable.add(tax).add(shippingCost);
            return buildOutput(pc, orderId, segment, lines, subtotal, discount, tax, shippingCost, total);

        } catch (ActivityFault e) {
            throw e;
        } catch (Exception e) {
            throw new ActivityFault(activityContext, e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
        }
    }

    private N buildOutput(final ProcessingContext<N> pc,
                          final String orderId,
                          final String segment,
                          final List<LineItem> lines,
                          final BigDecimal subtotal,
                          final BigDecimal discount,
                          final BigDecimal tax,
                          final BigDecimal shipping,
                          final BigDecimal total) throws Exception {

        final Model<N> model = pc.getModel();
        final FragmentBuilder<N> b = pc.newFragmentBuilder();
        final String ns = activityContext.getActivityOutputType().getTargetNamespace();

        b.startDocument(null, "xml");
        b.startElement(ns, "@@ACTIVITY_NAME@@Output", "ns0");
        element(b, "orderId", orderId);
        element(b, "customerSegment", segment);
        b.startElement("", "lineItems", "");
        for (LineItem line : lines) {
            b.startElement("", "lineItem", "");
            element(b, "sku", line.sku);
            element(b, "quantity", String.valueOf(line.quantity));
            element(b, "unitPrice", money(line.unitPrice));
            element(b, "extendedPrice", money(line.extended));
            b.endElement();
        }
        b.endElement();
        element(b, "subtotal", money(subtotal));
        element(b, "discount", money(discount));
        element(b, "tax", money(tax));
        element(b, "shipping", money(shipping));
        element(b, "total", money(total));
        element(b, "currency", "USD");
        b.endElement();
        b.endDocument();

        return model.getFirstChildElement(b.getNode());
    }

    private void element(final FragmentBuilder<N> b, final String name, final String value) {
        b.startElement("", name, "");
        b.text(value == null ? "" : value);
        b.endElement();
    }

    private String childText(final Model<N> model, final N parent, final String name) {
        if (parent == null) {
            return "";
        }
        final N child = model.getFirstChildElementByName(parent, null, name);
        return child == null ? "" : model.getStringValue(child);
    }

    private String money(final BigDecimal value) {
        return value.setScale(2, RoundingMode.HALF_UP).toPlainString();
    }

    private String emptyToZero(final String value) {
        return value == null || value.trim().isEmpty() ? "0" : value.trim();
    }

    private static final class LineItem {
        private final String sku;
        private final int quantity;
        private final BigDecimal unitPrice;
        private final BigDecimal extended;

        private LineItem(String sku, int quantity, BigDecimal unitPrice, BigDecimal extended) {
            this.sku = sku;
            this.quantity = quantity;
            this.unitPrice = unitPrice;
            this.extended = extended;
        }
    }
}
