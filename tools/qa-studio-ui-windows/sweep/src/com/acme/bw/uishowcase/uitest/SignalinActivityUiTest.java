package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Verifies the signalin-activity example in Studio: the SignalReceived
 * activity of kind {@code signalin}.
 *
 * <p>A Signal-In is an event source that waits inside a running process, so
 * (like a starter) it has no input schema and Studio must not contribute an
 * Input tab. Unlike a starter it cannot create a process instance: the demo
 * process places it after a Timer. The generated General tab holds Signal
 * Name (default "order-received").</p>
 */
public class SignalinActivityUiTest extends ActivityEditorUiTest {

    public void testSignalInPropertyPage() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        String outline = outlineTexts(bot);
        System.out.println("[ui-test] outline: " + outline);
        // A Signal-In is not a starter: the demo process must place it after
        // the Timer, which is the activity that creates the process instance.
        assertTrue("Timer starter missing from the process outline: " + outline,
                outline.contains("[Timer]"));
        assertTrue("SignalReceived missing from the process outline: " + outline,
                outline.contains("[SignalReceived]"));
        assertTrue("SignalReceived must follow the Timer starter: " + outline,
                outline.indexOf("[Timer]") < outline.indexOf("[SignalReceived]"));
        selectInOutline(bot, "SignalReceived");
        sleep(3000);

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), "SignalReceived");
        waitForLabel(root, "Signal Name", 60000);
        System.out.println("[ui-test] General labels: " + labelTexts(root));

        List<String> tabs = tabLabels(root);
        System.out.println("[ui-test] property tabs: " + tabs);

        // --- General tab: Signal Name with its default. -------------------
        Text signalName = findAfterLabel(root, Text.class, "Signal Name");
        assertNotNull("Signal Name text field missing; labels: " + labelTexts(root),
                signalName);
        assertEquals("Signal Name default", "order-received", textInUi(signalName));

        // --- Event source: no Input tab, Event tab instead of Advanced. ---
        assertFalse("A Signal-In must not show an Input tab; tabs: " + tabs,
                containsTab(tabs, "Input"));
        assertTrue("General tab missing; tabs: " + tabs, containsTab(tabs, "General"));
        assertTrue("Output tab missing; tabs: " + tabs, containsTab(tabs, "Output"));
        assertTrue("Event tab missing; tabs: " + tabs, containsTab(tabs, "Event"));
        assertEquals("Property tabs of a Signal-In activity (raw: " + tabs + ")",
                "[General, Description, Event, OTel Attributes, Output, Fault]",
                normalizePlatformTabs(tabs).toString());

        // --- Output tab: the signal payload signature. --------------------
        selectTab(root, "Output");
        root = activityPropertiesRoot(properties.getWidget(), "SignalReceived");
        sleep(1000);
        System.out.println("[ui-test] Output dump: " + describeWidgets(root));
        List<String> outputItems = treeItemTexts(root);
        assertTrue("Output signature tree missing; items: " + outputItems,
                outputItems.contains("SignalReceivedOutput"));
        for (String field : new String[] {"signalId", "payload"}) {
            assertTrue("Output field missing from the signature: " + field
                    + "; items: " + outputItems, outputItems.contains(field));
        }

        // --- Event tab: event-source configuration. ----------------------
        selectTab(root, "Event");
        root = activityPropertiesRoot(properties.getWidget(), "SignalReceived");
        sleep(1000);
        System.out.println("[ui-test] Event labels: " + labelTexts(root));
        System.out.println("[ui-test] Event dump: " + describeWidgets(root));
        // The Event tab is Studio's event-source configuration (a plain
        // activity has none): Event Timeout with its default, plus the
        // activity timeout.
        Text eventTimeout = findAfterLabel(root, Text.class, "Event Timeout");
        assertNotNull("Event Timeout text field missing; labels: " + labelTexts(root),
                eventTimeout);
        assertEquals("Event Timeout default", "60", textInUi(eventTimeout));
        assertNotNull("Activity Timeout label missing",
                findVisibleLabelStartingWith(root, "Activity Timeout"));

        // --- Fault tab: no fault fields declared. ------------------------
        selectTab(root, "Fault");
        root = activityPropertiesRoot(properties.getWidget(), "SignalReceived");
        sleep(1000);
        System.out.println("[ui-test] Fault dump: " + describeWidgets(root));
        List<String> faultItems = treeItemTexts(root);
        assertTrue("Fault tree missing; items: " + faultItems,
                faultItems.contains("SignalReceivedFault"));
        assertTrue("Timeout fault missing; items: " + faultItems,
                faultItems.contains("ActivityTimedOutException"));
    }

    /** Diagnostic dump of the process outline tree. */
    private String outlineTexts(SWTWorkbenchBot bot) {
        SWTBotView outline = bot.viewById("org.eclipse.ui.views.ContentOutline");
        outline.show();
        StringBuilder out = new StringBuilder();
        collectTreeItems(outline.bot().tree().getAllItems(), out, 0);
        return out.toString();
    }

    private void collectTreeItems(SWTBotTreeItem[] items, StringBuilder out, int depth) {
        if (depth > 5) {
            return;
        }
        for (SWTBotTreeItem item : items) {
            out.append('[').append(item.getText()).append("] ");
            try {
                item.expand();
            } catch (RuntimeException e) {
                continue;
            }
            collectTreeItems(item.getItems(), out, depth + 1);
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
}
