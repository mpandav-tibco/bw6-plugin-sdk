package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;

/**
 * Verifies the starter-only example in Studio: the WatchEvents event source.
 *
 * <p>A starter starts a process instance per event, so it has no input
 * schema and Studio must not contribute an Input tab to its property page.
 * The generated General tab holds Event Name (default "orders") and the
 * generated Advanced tab holds Correlation Key with its tooltip.</p>
 */
public class StarterOnlyUiTest extends ActivityEditorUiTest {

    public void testStarterPropertyPage() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        selectInOutline(bot, "WatchEvents");
        sleep(3000);

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), "WatchEvents");
        waitForLabel(root, "Event Name", 60000);
        System.out.println("[ui-test] General labels: " + labelTexts(root));

        List<String> tabs = tabLabels(root);
        System.out.println("[ui-test] property tabs: " + tabs);

        // --- General tab: Event Name with its default. ---------------------
        Text eventName = findAfterLabel(root, Text.class, "Event Name");
        assertNotNull("Event Name text field missing; labels: " + labelTexts(root),
                eventName);
        assertEquals("Event Name default", "orders", textInUi(eventName));

        // --- Starter: no Input tab. ---------------------------------------
        assertFalse("A starter must not show an Input tab; tabs: " + tabs,
                containsTab(tabs, "Input"));
        assertTrue("General tab missing; tabs: " + tabs, containsTab(tabs, "General"));
        assertTrue("Advanced tab missing; tabs: " + tabs, containsTab(tabs, "Advanced"));
        assertEquals("Property tabs of a starter activity (raw: " + tabs + ")",
                "[General, Description, Advanced, OTel Attributes, Output, Fault]",
                normalizePlatformTabs(tabs).toString());

        // --- Advanced tab: Correlation Key with its tooltip. --------------
        selectTab(root, "Advanced");
        root = activityPropertiesRoot(properties.getWidget(), "WatchEvents");
        waitForLabel(root, "Correlation Key", 60000);
        System.out.println("[ui-test] Advanced labels: " + labelTexts(root));

        Text correlationKey = findAfterLabel(root, Text.class, "Correlation Key");
        assertNotNull("Correlation Key text field missing; labels: " + labelTexts(root),
                correlationKey);
        String tooltip = tooltipInUi(correlationKey);
        System.out.println("[ui-test] Correlation Key tooltip: \"" + tooltip + "\"");
        assertEquals("Correlation Key tooltip",
                "Optional field used to correlate process instances.", tooltip);

        // --- Output tab: the event payload signature. ---------------------
        selectTab(root, "Output");
        root = activityPropertiesRoot(properties.getWidget(), "WatchEvents");
        sleep(1000);
        System.out.println("[ui-test] Output dump: " + describeWidgets(root));
        List<String> outputItems = treeItemTexts(root);
        assertTrue("Output signature tree missing; items: " + outputItems,
                outputItems.contains("WatchEventsOutput"));
        for (String field : new String[] {"eventId", "payload", "receivedAt"}) {
            assertTrue("Output field missing from the signature: " + field
                    + "; items: " + outputItems, outputItems.contains(field));
        }

        // --- Fault tab: the declared fault fields (both optional). --------
        selectTab(root, "Fault");
        root = activityPropertiesRoot(properties.getWidget(), "WatchEvents");
        sleep(1000);
        System.out.println("[ui-test] Fault dump: " + describeWidgets(root));
        List<String> faultItems = treeItemTexts(root);
        assertTrue("Fault tree missing; items: " + faultItems,
                faultItems.contains("WatchEventsFault"));
        assertTrue("errorCode missing from the fault tree; items: " + faultItems,
                faultItems.contains("errorCode?"));
        assertTrue("errorMessage missing from the fault tree; items: " + faultItems,
                faultItems.contains("errorMessage?"));
    }

    /** The text of every tree item below *root*, children forced lazily. */
    private List<String> treeItemTexts(final Widget root) {
        return inUi(new UiCall<List<String>>() {
            @Override
            public List<String> call() {
                List<String> texts = new ArrayList<String>();
                for (Control control : collectControls(root)) {
                    if (control instanceof org.eclipse.swt.widgets.Tree) {
                        collectTreeItems(((org.eclipse.swt.widgets.Tree) control)
                                .getItems(), texts, 0);
                    }
                }
                return texts;
            }
        });
    }

    private void collectTreeItems(org.eclipse.swt.widgets.TreeItem[] items,
            List<String> texts, int depth) {
        if (depth > 8) {
            return;
        }
        for (org.eclipse.swt.widgets.TreeItem item : items) {
            texts.add(item.getText());
            collectTreeItems(item.getItems(), texts, depth + 1);
        }
    }

    /** Diagnostic dump of a widget tree: text-bearing controls and item texts. */
    private String describeWidgets(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder out = new StringBuilder();
                for (Control control : collectControls(root)) {
                    if (!effectivelyVisible(control)) {
                        continue;
                    }
                    String text = textOf(control);
                    if (!text.isEmpty()) {
                        out.append(control.getClass().getSimpleName())
                                .append("(\"").append(text).append("\") ");
                    }
                    if (control instanceof org.eclipse.swt.widgets.Tree) {
                        dumpTreeItems(((org.eclipse.swt.widgets.Tree) control).getItems(),
                                out, 0);
                    }
                    if (control instanceof org.eclipse.swt.widgets.Table) {
                        org.eclipse.swt.widgets.Table table =
                                (org.eclipse.swt.widgets.Table) control;
                        for (org.eclipse.swt.widgets.TableItem item : table.getItems()) {
                            StringBuilder row = new StringBuilder();
                            for (int i = 0; i < table.getColumnCount(); i++) {
                                row.append(i == 0 ? "" : ", ").append(item.getText(i));
                            }
                            out.append("TableItem([").append(row).append("]) ");
                        }
                    }
                }
                return out.toString();
            }
        });
    }

    private void dumpTreeItems(org.eclipse.swt.widgets.TreeItem[] items,
            StringBuilder out, int depth) {
        if (depth > 8) {
            return;
        }
        for (org.eclipse.swt.widgets.TreeItem item : items) {
            out.append("TreeItem(\"").append(item.getText()).append("\") ");
            if (item.getExpanded() || depth < 2) {
                dumpTreeItems(item.getItems(), out, depth + 1);
            }
        }
    }

    private boolean containsTab(List<String> tabs, String name) {
        for (String tab : tabs) {
            if (tab.startsWith(name)) {
                return true;
            }
        }
        return false;
    }

    /** The (mnemonic-stripped) labels of the property page's tab list. */
    private List<String> tabLabels(final Widget root) {
        return inUi(new UiCall<List<String>>() {
            @Override
            public List<String> call() {
                List<String> labels = new ArrayList<String>();
                for (Control control : collectControls(root)) {
                    if (!control.getClass().getSimpleName().equals("TabbedPropertyList")) {
                        continue;
                    }
                    try {
                        int count = (Integer) control.getClass()
                                .getMethod("getNumberOfElements").invoke(control);
                        Method elementAt = control.getClass()
                                .getMethod("getElementAt", int.class);
                        for (int i = 0; i < count; i++) {
                            Object item = elementAt.invoke(control, i);
                            if (item == null) {
                                continue;
                            }
                            Object tabItem = item.getClass().getMethod("getTabItem")
                                    .invoke(item);
                            Object text = tabItem.getClass().getMethod("getText")
                                    .invoke(tabItem);
                            if (text != null) {
                                labels.add(stripMnemonic(text.toString()));
                            }
                        }
                    } catch (Exception e) {
                        throw new AssertionError(e);
                    }
                }
                return labels;
            }
        });
    }

    /**
     * Selects a property-page tab by (mnemonic-stripped) label prefix. The
     * activity property page is a {@code TabbedPropertyComposite} whose tabs
     * are custom-drawn {@code TabbedPropertyList} elements (not an SWT tab
     * folder); the list exposes a protected {@code select(int)} that fires the
     * selection event the framework listens to.
     */
    private void selectTab(final Widget root, final String label) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            Boolean selected = inUi(new UiCall<Boolean>() {
                @Override
                public Boolean call() {
                    for (Control control : collectControls(root)) {
                        if (!control.getClass().getSimpleName()
                                .equals("TabbedPropertyList")) {
                            continue;
                        }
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
                                Object tabItem = item.getClass()
                                        .getMethod("getTabItem").invoke(item);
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
                    return Boolean.FALSE;
                }
            });
            if (Boolean.TRUE.equals(selected)) {
                sleep(1500);
                return;
            }
            sleep(500);
        }
        throw new AssertionError("Property tab not found: " + label);
    }

    private String textInUi(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return textOf(control);
            }
        });
    }

    private String tooltipInUi(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                String tip = control.getToolTipText();
                return tip == null ? "" : tip;
            }
        });
    }
}
