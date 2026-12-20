package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Verifies the multi-tools example in Studio: one palette drawer holds two
 * activities, Alpha (inline schema, Mode default "a") and Beta (dynamic
 * schema, Factor default "2"). Both must appear in the process outline as
 * distinct activity nodes and each must open an activity editor showing its
 * declared General-tab property with its default value.
 */
public class MultiToolsUiTest extends ActivityEditorUiTest {

    public void testBothActivitiesRenderTheirDefaults() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);

        // Both activities are separate nodes in the process outline.
        SWTBotTreeItem alphaNode = outlineItem(bot, "Alpha");
        SWTBotTreeItem betaNode = outlineItem(bot, "Beta");
        assertNotNull("Alpha activity node missing from the process outline", alphaNode);
        assertNotNull("Beta activity node missing from the process outline", betaNode);
        assertNotSame("Alpha and Beta must be distinct outline nodes", alphaNode, betaNode);
        assertFalse("Alpha and Beta must be distinct outline nodes",
                alphaNode.getText().equals(betaNode.getText()));

        // Alpha: inline schema, Mode is a text field with default "a".
        alphaNode.select();
        sleep(2000);
        assertTextDefault(bot, "Alpha", "Mode", "a");

        // Beta: dynamic schema, Factor is a text field with default "2".
        // Re-resolve the node: tree items can go stale after the Alpha step,
        // and a stale select() silently leaves the Alpha page active.
        betaNode = outlineItem(bot, "Beta");
        betaNode.select();
        sleep(4000);
        assertTextDefault(bot, "Beta", "Factor", "2");
    }

    /** Selects General, waits for *label* and asserts the text field's default. */
    private void assertTextDefault(SWTWorkbenchBot bot, String activity, String label,
            String expected) {
        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), activity);
        selectTab(root, "General");
        root = activityPropertiesRoot(properties.getWidget(), activity);
        waitForLabel(root, label, 60000);
        System.out.println("[ui-test] " + activity + " labels: " + labelTexts(root));

        Text field = null;
        long deadline = System.currentTimeMillis() + 30000;
        while (field == null && System.currentTimeMillis() < deadline) {
            field = findAfterLabel(root, Text.class, label);
            if (field == null) {
                sleep(500);
            }
        }
        assertNotNull(activity + " " + label + " text field missing; labels: "
                + labelTexts(root), field);
        assertTrue(activity + " " + label + " text field not visible", visibleOf(field));
        assertEquals(activity + " " + label + " default", expected, valueOf(field));
    }

    // --- outline ----------------------------------------------------------

    /** The first outline item whose text is (or starts with) *name*. */
    private SWTBotTreeItem outlineItem(SWTWorkbenchBot bot, String name) {
        SWTBotView outline = bot.viewById("org.eclipse.ui.views.ContentOutline");
        outline.show();
        SWTBotTree tree = outline.bot().tree();
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            List<SWTBotTreeItem> items = new ArrayList<SWTBotTreeItem>();
            collect(tree, items, 0);
            for (SWTBotTreeItem item : items) {
                if (item.getText().equals(name)) {
                    return item;
                }
            }
            for (SWTBotTreeItem item : items) {
                if (item.getText().startsWith(name)) {
                    return item;
                }
            }
            sleep(1000);
        }
        throw new AssertionError("Outline item not found: " + name);
    }

    private void collect(SWTBotTree tree, List<SWTBotTreeItem> items, int depth) {
        for (SWTBotTreeItem item : tree.getAllItems()) {
            collect(item, items, depth);
        }
    }

    private void collect(SWTBotTreeItem item, List<SWTBotTreeItem> items, int depth) {
        if (depth > 5) {
            return;
        }
        items.add(item);
        try {
            item.expand();
            for (SWTBotTreeItem child : item.getItems()) {
                collect(child, items, depth + 1);
            }
        } catch (RuntimeException e) {
            // Leaf.
        }
    }

    // --- tab handling -----------------------------------------------------

    /**
     * Selects a property-page tab by (mnemonic-stripped) label prefix. Tabs
     * are custom-drawn {@code TabbedPropertyList} elements, not an SWT tab
     * folder (see CustomTabUiTest).
     */
    private void selectTab(final Widget root, final String label) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            Boolean selected = inUi(new UiCall<Boolean>() {
                @Override
                public Boolean call() {
                    for (Control control : collectControls(root)) {
                        if (!control.getClass().getSimpleName().equals("TabbedPropertyList")) {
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

    // --- widget property helpers -----------------------------------------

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
