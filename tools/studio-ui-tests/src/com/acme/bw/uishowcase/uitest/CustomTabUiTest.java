package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;

import org.eclipse.swt.SWT;
import org.eclipse.swt.custom.CTabFolder;
import org.eclipse.swt.custom.CTabItem;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Event;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.TabFolder;
import org.eclipse.swt.widgets.TabItem;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;

/**
 * Verifies the FetchReport activity editor of the custom-tab example: the
 * generated General and Advanced tabs plus the hand-written Diagnostics tab.
 *
 * <p>The Diagnostics tab is provided by
 * {@code FetchReportDiagnosticsSection} from the example's
 * {@code logic/design/}: it creates a "Debug Level" and a "Trace File" label
 * with a text box and an attribute binding field each, bound to the model-only
 * properties {@code debugLevel} and {@code traceFile}. The test asserts those
 * controls are rendered with the model values and that editing the text box
 * updates the model (the value survives a tab switch, which re-binds the
 * section from the model).</p>
 */
public class CustomTabUiTest extends ActivityEditorUiTest {

    public void testGeneratedAndCustomTabs() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        selectInOutline(bot, "FetchReport");
        sleep(3000);

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), "FetchReport");
        waitForLabel(root, "Endpoint", 60000);
        System.out.println("[ui-test] General labels: " + labelTexts(root));

        // --- General tab: generated text control with its default. --------
        Text endpoint = findAfterLabel(root, Text.class, "Endpoint");
        assertNotNull("Endpoint text field missing; labels: " + labelTexts(root), endpoint);
        assertEquals("Endpoint default", "https://example.com/reports", textInUi(endpoint));

        // --- Advanced tab: generated int control with its default. --------
        selectTab(root, "Advanced");
        root = activityPropertiesRoot(properties.getWidget(), "FetchReport");
        waitForLabel(root, "Timeout", 60000);
        System.out.println("[ui-test] Advanced labels: " + labelTexts(root));
        Spinner timeout = findAfterLabel(root, Spinner.class, "Timeout (seconds)");
        assertNotNull("Timeout spinner missing; labels: " + labelTexts(root), timeout);
        assertEquals("Timeout default", "30", textInUi(timeout));

        // --- Diagnostics tab: the hand-written section. -------------------
        selectTab(root, "Diagnostics");
        root = activityPropertiesRoot(properties.getWidget(), "FetchReport");
        waitForLabel(root, "Debug Level", 60000);
        System.out.println("[ui-test] Diagnostics labels: " + labelTexts(root));

        assertNotNull("Debug Level label missing from the custom tab",
                findVisibleLabelStartingWith(root, "Debug Level"));
        assertNotNull("Trace File label missing from the custom tab",
                findVisibleLabelStartingWith(root, "Trace File"));

        final Text debugLevel = findAfterLabel(root, Text.class, "Debug Level");
        assertNotNull("Debug Level text field missing", debugLevel);
        final Text traceFile = findAfterLabel(root, Text.class, "Trace File");
        assertNotNull("Trace File text field missing", traceFile);

        assertEquals("Debug Level model value", "INFO", textInUi(debugLevel));
        // The demo generator fills a sample for properties without a default,
        // so Trace File shows the model's persisted value rather than "".
        String initialTrace = textInUi(traceFile);
        assertNotNull("Trace File model value", initialTrace);
        System.out.println("[ui-test] initial Trace File: \"" + initialTrace + "\"");

        // Editing the hand-written control updates the model: the section is
        // re-bound on every tab activation, so the value only survives the
        // round trip if the binding committed it.
        setTextWithModify(traceFile, "trace.log");
        sleep(1000);

        selectTab(root, "Advanced");
        root = activityPropertiesRoot(properties.getWidget(), "FetchReport");
        waitForLabel(root, "Timeout", 60000);

        selectTab(root, "Diagnostics");
        root = activityPropertiesRoot(properties.getWidget(), "FetchReport");
        waitForLabel(root, "Trace File", 60000);
        Text traceAgain = findAfterLabel(root, Text.class, "Trace File");
        assertNotNull("Trace File text field missing after tab round trip", traceAgain);
        assertEquals("Trace File edit persisted in the model", "trace.log", textInUi(traceAgain));

        Text debugAgain = findAfterLabel(root, Text.class, "Debug Level");
        assertNotNull("Debug Level text field missing after tab round trip", debugAgain);
        assertEquals("Debug Level model value after round trip", "INFO", textInUi(debugAgain));
    }

    /**
     * Selects a property-page tab by (mnemonic-stripped) label prefix.
     *
     * <p>The activity property page is a {@code TabbedPropertyComposite}
     * whose tabs are custom-drawn {@code TabbedPropertyList} elements (not an
     * SWT tab folder). The list exposes {@code getElementAt(int)} returning
     * the tab descriptor, and a protected {@code select(int)} that fires the
     * selection event the framework listens to.</p>
     */
    private void selectTab(final Widget root, final String label) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            Boolean selected = inUi(new UiCall<Boolean>() {
                @Override
                public Boolean call() {
                    for (Control control : collectControls(root)) {
                        if (control.getClass().getSimpleName().equals("TabbedPropertyList")) {
                            try {
                                int count = (Integer) control.getClass()
                                        .getMethod("getNumberOfElements").invoke(control);
                                Method elementAt = control.getClass()
                                        .getMethod("getElementAt", int.class);
                                Method select = control.getClass()
                                        .getDeclaredMethod("select", int.class);
                                select.setAccessible(true);
                                for (int i = 0; i < count; i++) {
                                    Object item = elementAt.invoke(control, i);
                                    if (item == null) {
                                        continue;
                                    }
                                    Object tabItem = item.getClass().getMethod("getTabItem")
                                            .invoke(item);
                                    Object text = tabItem.getClass().getMethod("getText")
                                            .invoke(tabItem);
                                    if (text != null && stripMnemonic(text.toString())
                                            .startsWith(label)) {
                                        select.invoke(control, i);
                                        return Boolean.TRUE;
                                    }
                                }
                            } catch (Exception e) {
                                throw new AssertionError(e);
                            }
                        }
                    }
                    return Boolean.FALSE;
                }
            });
            if (Boolean.TRUE.equals(selected)) {
                sleep(1500);
                return;
            }
            sleep(500);
        }
        throw new AssertionError("Property tab not found: " + label
                + "; widgets: " + describeWidgets(root));
    }

    /** Diagnostic dump of a widget tree: text-bearing controls and tab items. */
    private String describeWidgets(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder out = new StringBuilder();
                for (Control control : collectControls(root)) {
                    String text = textOf(control);
                    if (!text.isEmpty() || control instanceof CTabFolder
                            || control instanceof TabFolder) {
                        out.append(control.getClass().getSimpleName());
                        if (!text.isEmpty()) {
                            out.append("(\"").append(text).append("\")");
                        }
                        out.append(' ');
                    }
                    if (control instanceof CTabFolder) {
                        for (CTabItem item : ((CTabFolder) control).getItems()) {
                            out.append("[CTabItem \"").append(item.getText()).append("\"] ");
                        }
                    }
                    if (control instanceof TabFolder) {
                        for (TabItem item : ((TabFolder) control).getItems()) {
                            out.append("[TabItem \"").append(item.getText()).append("\"] ");
                        }
                    }
                    if (control.getClass().getSimpleName().equals("TabbedPropertyList")) {
                        try {
                            int count = (Integer) control.getClass()
                                    .getMethod("getNumberOfElements").invoke(control);
                            Method elementAt = control.getClass()
                                    .getMethod("getElementAt", int.class);
                            for (int i = 0; i < count; i++) {
                                Object item = elementAt.invoke(control, i);
                                if (item != null) {
                                    Object tabItem = item.getClass()
                                            .getMethod("getTabItem").invoke(item);
                                    out.append("[Tab \"")
                                            .append(tabItem.getClass().getMethod("getText")
                                                    .invoke(tabItem))
                                            .append("\"] ");
                                }
                            }
                        } catch (Exception e) {
                            out.append("[tab dump failed: ").append(e).append("] ");
                        }
                    }
                }
                return out.toString();
            }
        });
    }

    /** Reads a widget's text on the SWT UI thread. */
    private String textInUi(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return textOf(control);
            }
        });
    }

    private void setTextWithModify(final Text text, final String value) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                text.setText(value);
                text.notifyListeners(SWT.Modify, new Event());
                return null;
            }
        });
    }
}
