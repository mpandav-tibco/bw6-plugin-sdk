package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Tree;
import org.eclipse.swt.widgets.TreeItem;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;

/**
 * Verifies the dynamic-schema example in Studio.
 *
 * <p>{@code RouteMessage} declares {@code schema: dynamic}, so besides the
 * General/Advanced properties Studio renders two extra property tabs, "Input
 * Editor" and "Output Editor". Each hosts a {@code RouteMessageSchemaEditorTree}
 * (a {@code SimpleSchemaTreeField}) with a "Choose a Root Element" action and a
 * schema tree. Nothing is picked on the demo instance, so the tree root is the
 * activity model itself and both element QNames are null: the default typed
 * shape (RouteMessageInput/message, RouteMessageOutput/routedMessage/routeName)
 * is what the plain Input/Output mapping tabs show until a root is picked.</p>
 */
public class DynamicSchemaUiTest extends ActivityEditorUiTest {

    public void testDynamicSchemaActivityEditor() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        selectInOutline(bot, "RouteMessage");
        sleep(3000);

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), "RouteMessage");
        waitForLabel(root, "Routing Key", 60000);
        System.out.println("[ui-test] tabs: " + tabLabels(root));
        System.out.println("[ui-test] General labels: " + labelTexts(root));

        // --- General tab: Routing Key with its default. --------------------
        Text routingKey = findAfterLabel(root, Text.class, "Routing Key");
        assertNotNull("Routing Key text field missing; labels: " + labelTexts(root), routingKey);
        assertEquals("Routing Key default", "default", textInUi(routingKey));

        // The dynamic-schema tabs must be registered on the property page.
        String tabs = tabLabels(root);
        assertTrue("Input Editor tab missing; tabs: " + tabs, tabs.contains("\"Input Editor\""));
        assertTrue("Output Editor tab missing; tabs: " + tabs, tabs.contains("\"Output Editor\""));

        // --- Advanced tab: Fail On Unknown checkbox, unchecked. ------------
        selectTab(root, "Advanced");
        root = activityPropertiesRoot(properties.getWidget(), "RouteMessage");
        waitForLabel(root, "Fail On Unknown", 60000);
        System.out.println("[ui-test] Advanced labels: " + labelTexts(root));
        Button failOnUnknown = findAfterLabel(root, Button.class, "Fail On Unknown");
        assertNotNull("Fail On Unknown checkbox missing; labels: " + labelTexts(root),
                failOnUnknown);
        assertFalse("Fail On Unknown default", selectionOf(failOnUnknown));

        // --- Input Editor: schema tree, no root element picked. ------------
        selectTab(root, "Input Editor");
        root = activityPropertiesRoot(properties.getWidget(), "RouteMessage");
        assertNotNull("Input Editor has no 'Choose a Root Element' action",
                waitForVisibleText(root, "Choose a Root Element", 30000));
        Tree inputTree = visibleSchemaEditorTree(root);
        assertNotNull("Input Editor schema tree missing", inputTree);
        System.out.println("[ui-test] Input Editor root: " + treeRootText(inputTree));
        assertEquals("Input Editor tree root items", 1, itemCountOf(inputTree));
        assertTrue("Input Editor root is not the activity model: "
                        + treeRootText(inputTree),
                treeRootText(inputTree).contains("InputElementQName: null"));
        assertEquals("Input Editor has schema children without a pick",
                0, childCountOf(inputTree));
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root,
                    "dynamic-schema-input-editor.png");
        }

        // --- Output Editor: same tree, output side. ------------------------
        selectTab(root, "Output Editor");
        root = activityPropertiesRoot(properties.getWidget(), "RouteMessage");
        assertNotNull("Output Editor has no 'Choose a Root Element' action",
                waitForVisibleText(root, "Choose a Root Element", 30000));
        Tree outputTree = visibleSchemaEditorTree(root);
        assertNotNull("Output Editor schema tree missing", outputTree);
        System.out.println("[ui-test] Output Editor root: " + treeRootText(outputTree));
        assertEquals("Output Editor tree root items", 1, itemCountOf(outputTree));
        assertTrue("Output Editor root is not the activity model: "
                        + treeRootText(outputTree),
                treeRootText(outputTree).contains("OutputElementQName: null"));
        assertEquals("Output Editor has schema children without a pick",
                0, childCountOf(outputTree));

        // --- Plain Input/Output/Fault tabs: the default typed shape. ------
        selectTab(root, "Input");
        root = activityPropertiesRoot(properties.getWidget(), "RouteMessage");
        String inputTrees = treeTexts(root);
        assertTrue("Default input shape missing; trees: " + inputTrees,
                inputTrees.contains("RouteMessageInput") && inputTrees.contains("message"));

        selectTab(root, "Output");
        root = activityPropertiesRoot(properties.getWidget(), "RouteMessage");
        String outputTrees = treeTexts(root);
        assertTrue("Default output shape missing; trees: " + outputTrees,
                outputTrees.contains("RouteMessageOutput")
                        && outputTrees.contains("routedMessage")
                        && outputTrees.contains("routeName?"));

        selectTab(root, "Fault");
        root = activityPropertiesRoot(properties.getWidget(), "RouteMessage");
        String faultTrees = treeTexts(root);
        assertTrue("Default fault shape missing; trees: " + faultTrees,
                faultTrees.contains("RouteMessageFault")
                        && faultTrees.contains("errorCode?")
                        && faultTrees.contains("errorMessage?"));
    }

    // --- tabs -------------------------------------------------------------

    /**
     * Selects a property-page tab by (mnemonic-stripped) label; an exact match
     * wins over a prefix so "Input" does not select "Input Editor". The
     * activity page's tabs are custom-drawn {@code TabbedPropertyList}
     * elements, not an SWT tab folder.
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
                            int prefixMatch = -1;
                            for (int i = 0; i < count; i++) {
                                Object item = elementAt.invoke(control, i);
                                if (item == null) {
                                    continue;
                                }
                                Object tabItem = item.getClass().getMethod("getTabItem")
                                        .invoke(item);
                                Object text = tabItem.getClass().getMethod("getText")
                                        .invoke(tabItem);
                                if (text == null) {
                                    continue;
                                }
                                String stripped = stripMnemonic(text.toString());
                                if (stripped.equals(label)) {
                                    select.invoke(control, i);
                                    return Boolean.TRUE;
                                }
                                if (prefixMatch < 0 && stripped.startsWith(label)) {
                                    prefixMatch = i;
                                }
                            }
                            if (prefixMatch >= 0) {
                                select.invoke(control, prefixMatch);
                                return Boolean.TRUE;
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
        throw new AssertionError("Property tab not found: " + label
                + "; tabs: " + tabLabels(root));
    }

    /** Mnemonic-stripped texts of the property-page tabs. */
    private String tabLabels(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder out = new StringBuilder();
                for (Control control : collectControls(root)) {
                    if (!control.getClass().getSimpleName().equals("TabbedPropertyList")) {
                        continue;
                    }
                    try {
                        int count = (Integer) control.getClass()
                                .getMethod("getNumberOfElements").invoke(control);
                        Method elementAt = control.getClass().getMethod("getElementAt", int.class);
                        for (int i = 0; i < count; i++) {
                            Object item = elementAt.invoke(control, i);
                            if (item == null) {
                                continue;
                            }
                            Object tabItem = item.getClass().getMethod("getTabItem")
                                    .invoke(item);
                            out.append('"').append(tabItem.getClass().getMethod("getText")
                                    .invoke(tabItem)).append("\" ");
                        }
                    } catch (Exception e) {
                        out.append("[tab dump failed: ").append(e).append("] ");
                    }
                }
                return out.toString();
            }
        });
    }

    // --- schema editor widgets -------------------------------------------

    /**
     * The schema tree of the visible {@code RouteMessageSchemaEditorTree}.
     * Cached property sections of previously visited tabs stay in the widget
     * tree, so match the visible editor only.
     */
    private Tree visibleSchemaEditorTree(final Widget root) {
        return inUi(new UiCall<Tree>() {
            @Override
            public Tree call() {
                for (Control control : collectControls(root)) {
                    if (control.getClass().getSimpleName().equals("RouteMessageSchemaEditorTree")
                            && effectivelyVisible(control)) {
                        return findDescendant(control, Tree.class);
                    }
                }
                return null;
            }
        });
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

    private String treeRootText(final Tree tree) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return tree.getItemCount() == 0 ? "" : tree.getItem(0).getText();
            }
        });
    }

    private int itemCountOf(final Tree tree) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return tree.getItemCount();
            }
        });
    }

    private int childCountOf(final Tree tree) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return tree.getItemCount() == 0 ? 0 : tree.getItem(0).getItemCount();
            }
        });
    }

    /** Flattened text of every tree item in the page (all trees). */
    private String treeTexts(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                List<String> texts = new ArrayList<String>();
                for (Control control : collectControls(root)) {
                    if (control instanceof Tree) {
                        collectTreeTexts((Tree) control, texts);
                    }
                }
                return String.join(" | ", texts);
            }
        });
    }

    private void collectTreeTexts(Tree tree, List<String> texts) {
        for (TreeItem item : tree.getItems()) {
            collectTreeItemTexts(item, texts);
        }
    }

    private void collectTreeItemTexts(TreeItem item, List<String> texts) {
        texts.add(item.getText());
        for (TreeItem child : item.getItems()) {
            collectTreeItemTexts(child, texts);
        }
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
}
