package com.acme.bw.uishowcase.uitest;

import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;

/**
 * Verifies the demo-tools example in Studio: the PriceOrder activity's single
 * scalar property "Tax Rate (%)" renders as a visible text field holding its
 * default value.
 */
public class DemoToolsUiTest extends ActivityEditorUiTest {

    public void testPriceOrderTaxRateRendersDefault() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        selectInOutline(bot, "PriceOrder");
        sleep(3000);

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), "PriceOrder");
        waitForLabel(root, "Tax Rate (%)", 60000);
        System.out.println("[ui-test] labels: " + labelTexts(root));

        Text taxRate = null;
        long deadline = System.currentTimeMillis() + 30000;
        while (taxRate == null && System.currentTimeMillis() < deadline) {
            taxRate = findAfterLabel(root, Text.class, "Tax Rate (%)");
            if (taxRate == null) {
                sleep(500);
            }
        }
        assertNotNull("Tax Rate (%) text field missing; labels: " + labelTexts(root), taxRate);
        assertTrue("Tax Rate (%) text field not visible", visibleOf(taxRate));
        assertEquals("Tax Rate (%) default", "8.25", valueOf(taxRate));
    }

    /** Visibility must be read on the SWT UI thread. */
    private boolean visibleOf(final Text text) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return effectivelyVisible(text);
            }
        });
    }

    /** Reads a widget's text on the SWT UI thread. */
    private String valueOf(final Text text) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return text.getText();
            }
        });
    }
}
