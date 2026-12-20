package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;

/**
 * Verifies the async-activity example in Studio.
 *
 * <p>{@code SubmitJob} is declared with {@code kind: async}. Studio renders
 * the standard mid-process activity property page for it - General,
 * Description, Advanced, OTel Attributes, Input, Output, Fault - with no
 * async/callback-specific tab or section: the asynchronous contract is a
 * runtime concern (the activity returns and BW resumes the process through
 * the async callback). The Input tab is present because an async activity
 * still consumes input, unlike a process starter such as the demo's Timer,
 * which has no Input tab.</p>
 */
public class AsyncActivityUiTest extends ActivityEditorUiTest {

    public void testSubmitJobAsyncPropertyPage() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        selectInOutline(bot, "SubmitJob");
        sleep(3000);

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), "SubmitJob");
        waitForLabel(root, "Poll Interval (ms)", 60000);

        List<String> tabs = tabLabels(root);
        System.out.println("[ui-test] property tabs: " + tabs);
        System.out.println("[ui-test] General dump: " + describeWidgets(root));
        assertEquals("Property tabs of the async activity SubmitJob (raw: " + tabs + ")",
                "[General, Description, Advanced, OTel Attributes, Input, Output, Fault]",
                normalizePlatformTabs(tabs).toString());

        // --- General tab: Name and the int spinner with its default. ------
        Text name = findAfterLabel(root, Text.class, "Name");
        assertNotNull("Name text field missing; labels: " + labelTexts(root), name);
        assertEquals("Name", "SubmitJob", textInUi(name));
        Spinner pollInterval = findAfterLabel(root, Spinner.class, "Poll Interval (ms)");
        assertNotNull("Poll Interval (ms) spinner missing; labels: " + labelTexts(root),
                pollInterval);
        assertEquals("Poll Interval (ms) default", 1000, spinnerSelection(pollInterval));

        // --- Advanced tab: Timeout (s) spinner with its default. ----------
        selectTab(root, "Advanced");
        root = activityPropertiesRoot(properties.getWidget(), "SubmitJob");
        waitForLabel(root, "Timeout (s)", 60000);
        System.out.println("[ui-test] Advanced dump: " + describeWidgets(root));
        Spinner timeout = findAfterLabel(root, Spinner.class, "Timeout (s)");
        assertNotNull("Timeout (s) spinner missing; labels: " + labelTexts(root), timeout);
        assertEquals("Timeout (s) default", 60, spinnerSelection(timeout));

        // --- Input tab: async activities consume input. -------------------
        selectTab(root, "Input");
        root = activityPropertiesRoot(properties.getWidget(), "SubmitJob");
        sleep(1000);
        System.out.println("[ui-test] Input dump: " + describeWidgets(root));
        List<String> inputItems = treeItemTexts(root);
        assertTrue("Input signature tree missing; items: " + inputItems,
                inputItems.contains("SubmitJobInput"));
        assertTrue("jobPayload missing from the input tree; items: " + inputItems,
                inputItems.contains("jobPayload"));
        assertNotNull("Input tab has no 'XPath Expression' section",
                waitForVisibleText(root, "XPath Expression", 30000));

        // --- Output tab: resumed-process output signature. ----------------
        selectTab(root, "Output");
        root = activityPropertiesRoot(properties.getWidget(), "SubmitJob");
        sleep(1000);
        System.out.println("[ui-test] Output dump: " + describeWidgets(root));
        List<String> outputItems = treeItemTexts(root);
        assertTrue("Output signature tree missing; items: " + outputItems,
                outputItems.contains("SubmitJobOutput"));
        for (String field : new String[] {"jobId", "result"}) {
            assertTrue("Output field missing from the signature: " + field
                    + "; items: " + outputItems, outputItems.contains(field));
        }

        // --- Fault tab: the declared fault fields (both optional). --------
        selectTab(root, "Fault");
        root = activityPropertiesRoot(properties.getWidget(), "SubmitJob");
        sleep(1000);
        System.out.println("[ui-test] Fault dump: " + describeWidgets(root));
        List<String> faultItems = treeItemTexts(root);
        assertTrue("Fault tree missing; items: " + faultItems,
                faultItems.contains("SubmitJobFault"));
        assertTrue("errorCode missing from the fault tree; items: " + faultItems,
                faultItems.contains("errorCode?"));
        assertTrue("errorMessage missing from the fault tree; items: " + faultItems,
                faultItems.contains("errorMessage?"));

        // --- Contrast: a starter (Timer) has no Input tab. ----------------
        selectInOutline(bot, "Timer");
        sleep(3000);
        root = activityPropertiesRoot(properties.getWidget(), "Timer");
        List<String> starterTabs = tabLabels(root);
        System.out.println("[ui-test] Timer (starter) tabs: " + starterTabs
                + " General dump: " + describeWidgets(root));
        assertFalse("A starter must not show an Input tab; tabs: " + starterTabs,
                containsTab(starterTabs, "Input"));
        assertTrue("The async activity must show an Input tab; tabs: " + tabs,
                containsTab(tabs, "Input"));
    }

    // --- helpers ----------------------------------------------------------

    private int spinnerSelection(final Spinner spinner) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return spinner.getSelection();
            }
        });
    }

    /** The text of every tree item below *root*. */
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

    private boolean containsTab(List<String> tabs, String name) {
        for (String tab : tabs) {
            if (tab.startsWith(name)) {
                return true;
            }
        }
        return false;
    }

    /** Waits for a visible control whose text contains *needle*. */
    private Control waitForVisibleText(final Widget root, final String needle,
            long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            Control found = inUi(new UiCall<Control>() {
                @Override
                public Control call() {
                    for (Control control : collectControls(root)) {
                        if (textOf(control).contains(needle) && effectivelyVisible(control)) {
                            return control;
                        }
                    }
                    return null;
                }
            });
            if (found != null) {
                return found;
            }
            sleep(500);
        }
        return null;
    }

    private String textInUi(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return textOf(control);
            }
        });
    }

    /** Diagnostic dump of a widget tree: visible text-bearing controls and items. */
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
                    String simple = control.getClass().getSimpleName();
                    if (!text.isEmpty()) {
                        out.append(simple).append("(\"").append(text).append("\") ");
                    } else if (control instanceof Spinner) {
                        out.append(simple).append("(selection=")
                                .append(((Spinner) control).getSelection()).append(") ");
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
            dumpTreeItems(item.getItems(), out, depth + 1);
        }
    }

    // --- tabs -------------------------------------------------------------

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
}
