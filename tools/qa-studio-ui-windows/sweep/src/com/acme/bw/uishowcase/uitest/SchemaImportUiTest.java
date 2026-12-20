package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.eclipse.swt.SWT;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Event;
import org.eclipse.swt.widgets.Label;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Tree;
import org.eclipse.swt.widgets.TreeItem;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;

/**
 * Verifies the schema-import example in Studio: GetOrder imports its input,
 * output and fault fields from orders.xsd (which xs:includes common.xsd), and
 * LookupOrder imports them from service.wsdl. The activities declare no
 * properties, so the editor's Input/Output/Fault tabs show the imported
 * schema in their schema/mapping trees while General only has the activity
 * name.
 *
 * <p>GetOrder's imported input must contain the elements of the selected
 * global element {@code OrderRequest}: orderId, customer (customerId, segment,
 * address), items (item) and priority/discountCode. {@code segment} comes from
 * {@code SegmentType} and {@code address}'s children from {@code AddressType},
 * both defined in the included common.xsd - seeing them proves the include was
 * followed. LookupOrder's input comes from the {@code GetOrder} WSDL message
 * (orderId, includeDetails).</p>
 */
public class SchemaImportUiTest extends ActivityEditorUiTest {

    public void testImportedSchemasRenderInActivityEditor() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");

        // ================= GetOrder: XSD import =========================
        selectInOutline(bot, "GetOrder");
        sleep(3000);
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), "GetOrder");
        waitForLabel(root, "Name", 60000);
        selectTab(root, "General");
        root = activityPropertiesRoot(properties.getWidget(), "GetOrder");

        String tabs = tabNames(root);
        System.out.println("[ui-test] GetOrder tabs: " + tabs);
        for (String tab : new String[] { "General", "Input", "Output", "Fault" }) {
            assertTrue("GetOrder should have a " + tab + " tab; tabs: " + tabs,
                    tabs.contains("[" + tab + "]"));
        }

        // No declared properties: General shows only the activity name.
        assertEquals("GetOrder General tab must show no properties besides Name",
                "\"Name:\" ", visibleLabelTexts(root));
        Text name = findVisibleAfterLabel(root, Text.class, "Name");
        assertNotNull("GetOrder Name field missing; labels: " + labelTexts(root), name);
        assertEquals("GetOrder activity name", "GetOrder", textInUi(name));

        // --- Input: OrderRequest from orders.xsd (common.xsd included). ---
        selectTab(root, "Input");
        root = activityPropertiesRoot(properties.getWidget(), "GetOrder");
        expandAllTrees(root);
        Tree inputTree = findVisibleTree(root, "", "XPath Expression");
        assertNotNull("GetOrder input target tree missing", inputTree);
        Map<String, String> input = treePaths(inputTree);
        System.out.println("[ui-test] GetOrder input schema paths: " + input.keySet());

        assertPath(input, "GetOrder-input/GetOrderInput");
        assertPath(input, "GetOrder-input/GetOrderInput/orderId");
        assertPath(input, "GetOrder-input/GetOrderInput/customer");
        assertPath(input, "GetOrder-input/GetOrderInput/customer/customerId");
        assertPath(input, "GetOrder-input/GetOrderInput/customer/segment");
        assertPath(input, "GetOrder-input/GetOrderInput/customer/address");
        assertPath(input, "GetOrder-input/GetOrderInput/items/item/item");
        assertPath(input, "GetOrder-input/GetOrderInput/items/item/item/sku");
        assertPath(input, "GetOrder-input/GetOrderInput/items/item/item/quantity");
        assertPath(input, "GetOrder-input/GetOrderInput/items/item/item/unitPrice");
        assertPath(input, "GetOrder-input/GetOrderInput/priority");
        assertPath(input, "GetOrder-input/GetOrderInput/discountCode");

        // SegmentType enum (from the included common.xsd) drives the sample.
        assertEquals("segment must keep the SegmentType enum from common.xsd",
                "'GOLD'", input.get("GetOrder-input/GetOrderInput/customer/segment"));
        // AddressType children (also from common.xsd) are followed.
        assertPath(input, "GetOrder-input/GetOrderInput/customer/address/street");
        assertPath(input, "GetOrder-input/GetOrderInput/customer/address/city");
        assertPath(input, "GetOrder-input/GetOrderInput/customer/address/zip");

        // --- Output: OrderResponse. -------------------------------------
        selectTab(root, "Output");
        root = activityPropertiesRoot(properties.getWidget(), "GetOrder");
        expandAllTrees(root);
        Tree outputTree = findVisibleTree(root);
        assertNotNull("GetOrder output tree missing", outputTree);
        Map<String, String> output = treePaths(outputTree);
        System.out.println("[ui-test] GetOrder output schema paths: " + output.keySet());
        assertPath(output, "$GetOrder/GetOrderOutput");
        assertPath(output, "$GetOrder/GetOrderOutput/orderId");
        assertPath(output, "$GetOrder/GetOrderOutput/total");
        assertPath(output, "$GetOrder/GetOrderOutput/currency");

        // --- Fault: OrderFault. -----------------------------------------
        selectTab(root, "Fault");
        root = activityPropertiesRoot(properties.getWidget(), "GetOrder");
        expandAllTrees(root);
        Tree faultTree = findVisibleTree(root);
        assertNotNull("GetOrder fault tree missing", faultTree);
        Map<String, String> fault = treePaths(faultTree);
        System.out.println("[ui-test] GetOrder fault schema paths: " + fault.keySet());
        assertPath(fault, "$Activity Faults/GetOrderFault");
        // Both fault fields are minOccurs="0" in orders.xsd: the signature
        // tree marks them optional with a trailing '?'.
        assertPath(fault, "$Activity Faults/GetOrderFault/errorCode?");
        assertPath(fault, "$Activity Faults/GetOrderFault/errorMsg?");

        // ================= LookupOrder: WSDL import =====================
        selectInOutline(bot, "LookupOrder");
        sleep(3000);
        root = activityPropertiesRoot(properties.getWidget(), "LookupOrder");
        waitForLabel(root, "Name", 60000);
        selectTab(root, "General");
        root = activityPropertiesRoot(properties.getWidget(), "LookupOrder");

        tabs = tabNames(root);
        System.out.println("[ui-test] LookupOrder tabs: " + tabs);
        for (String tab : new String[] { "General", "Input", "Output", "Fault" }) {
            assertTrue("LookupOrder should have a " + tab + " tab; tabs: " + tabs,
                    tabs.contains("[" + tab + "]"));
        }
        assertEquals("LookupOrder General tab must show no properties besides Name",
                "\"Name:\" ", visibleLabelTexts(root));
        Text lookupName = findVisibleAfterLabel(root, Text.class, "Name");
        assertNotNull("LookupOrder Name field missing; labels: " + labelTexts(root),
                lookupName);
        assertEquals("LookupOrder activity name", "LookupOrder", textInUi(lookupName));

        // --- Input: the GetOrder WSDL message -> GetOrderRequest element. -
        selectTab(root, "Input");
        root = activityPropertiesRoot(properties.getWidget(), "LookupOrder");
        expandAllTrees(root);
        Tree lookupInputTree = findVisibleTree(root, "", "XPath Expression");
        assertNotNull("LookupOrder input target tree missing", lookupInputTree);
        Map<String, String> lookupInput = treePaths(lookupInputTree);
        System.out.println("[ui-test] LookupOrder input schema paths: " + lookupInput.keySet());
        assertPath(lookupInput, "LookupOrder-input/LookupOrderInput");
        assertPath(lookupInput, "LookupOrder-input/LookupOrderInput/orderId");
        assertPath(lookupInput, "LookupOrder-input/LookupOrderInput/includeDetails");
        assertEquals("includeDetails must keep the xs:boolean type from the WSDL",
                "xs:boolean('true')",
                lookupInput.get("LookupOrder-input/LookupOrderInput/includeDetails"));

        // --- Output: GetOrderResponse element from the WSDL inline types. -
        selectTab(root, "Output");
        root = activityPropertiesRoot(properties.getWidget(), "LookupOrder");
        expandAllTrees(root);
        Tree lookupOutputTree = findVisibleTree(root);
        assertNotNull("LookupOrder output tree missing", lookupOutputTree);
        Map<String, String> lookupOutput = treePaths(lookupOutputTree);
        System.out.println("[ui-test] LookupOrder output schema paths: "
                + lookupOutput.keySet());
        assertPath(lookupOutput, "$LookupOrder/LookupOrderOutput");
        assertPath(lookupOutput, "$LookupOrder/LookupOrderOutput/orderId");
        assertPath(lookupOutput, "$LookupOrder/LookupOrderOutput/total");

        // --- Fault: no faultSchema declared, so an empty fault element. ---
        selectTab(root, "Fault");
        root = activityPropertiesRoot(properties.getWidget(), "LookupOrder");
        expandAllTrees(root);
        Tree lookupFaultTree = findVisibleTree(root);
        assertNotNull("LookupOrder fault tree missing", lookupFaultTree);
        Map<String, String> lookupFault = treePaths(lookupFaultTree);
        System.out.println("[ui-test] LookupOrder fault schema paths: "
                + lookupFault.keySet());
        assertPath(lookupFault, "$Activity Faults/LookupOrderFault");
        assertEquals("LookupOrder fault element has no fields (empty fault schema); paths: "
                        + lookupFault.keySet(),
                2, lookupFault.size());
    }

    // --- assertions -------------------------------------------------------

    private void assertPath(Map<String, String> paths, String path) {
        assertTrue("Schema path not rendered: " + path + "; paths: " + paths.keySet(),
                paths.containsKey(path));
    }

    // --- tab navigation ---------------------------------------------------

    /**
     * Selects a property-page tab by (mnemonic-stripped) label prefix. The
     * activity property page is a TabbedPropertyComposite whose tabs are
     * custom-drawn TabbedPropertyList elements (see CustomTabUiTest).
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
                + "; tabs: " + tabNames(root));
    }

    private String tabNames(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder out = new StringBuilder();
                for (Control control : collectControls(root)) {
                    if (control.getClass().getSimpleName().equals("TabbedPropertyList")) {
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
                                out.append('[').append(tabItem.getClass()
                                        .getMethod("getText").invoke(tabItem)).append("] ");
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

    // --- schema tree access ----------------------------------------------

    /** First visible tree whose column headers contain all *columns*. */
    private Tree findVisibleTree(final Widget root, final String... columns) {
        return inUi(new UiCall<Tree>() {
            @Override
            public Tree call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Tree && effectivelyVisible(control)) {
                        Tree tree = (Tree) control;
                        List<String> headers = new ArrayList<String>();
                        for (int i = 0; i < tree.getColumnCount(); i++) {
                            headers.add(tree.getColumn(i).getText());
                        }
                        if (headers.containsAll(java.util.Arrays.asList(columns))) {
                            return tree;
                        }
                    }
                }
                return null;
            }
        });
    }

    /**
     * Every visible tree row as {@code full/path -> second column} (the XPath
     * expression), in document order.
     */
    private Map<String, String> treePaths(final Tree tree) {
        final Map<String, String> paths = new LinkedHashMap<String, String>();
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                for (TreeItem item : tree.getItems()) {
                    collectPaths(item, "", paths);
                }
                return null;
            }
        });
        return paths;
    }

    private void collectPaths(TreeItem item, String parent, Map<String, String> paths) {
        String text = item.getParent().getColumnCount() == 0
                ? item.getText() : item.getText(0);
        String path = parent.isEmpty() ? text : parent + "/" + text;
        String expression = item.getParent().getColumnCount() > 1
                ? item.getText(1) : "";
        paths.put(path, expression);
        for (TreeItem child : item.getItems()) {
            collectPaths(child, path, paths);
        }
    }

    /**
     * Expands every tree row; the schema trees populate nested children
     * lazily on the SWT.Expand event.
     */
    private void expandAllTrees(final Widget root) {
        for (int round = 0; round < 8; round++) {
            Boolean changed = inUi(new UiCall<Boolean>() {
                @Override
                public Boolean call() {
                    boolean expandedSomething = false;
                    for (Control control : collectControls(root)) {
                        if (!(control instanceof Tree) || !effectivelyVisible(control)) {
                            continue;
                        }
                        Tree tree = (Tree) control;
                        expandedSomething |= expandItems(tree, tree.getItems());
                    }
                    return expandedSomething;
                }
            });
            sleep(800);
            if (!Boolean.TRUE.equals(changed)) {
                return;
            }
        }
    }

    private boolean expandItems(Tree tree, TreeItem[] items) {
        boolean expanded = false;
        for (TreeItem item : items) {
            if (item.getItemCount() == 0) {
                continue;
            }
            if (!item.getExpanded()) {
                item.setExpanded(true);
                expanded = true;
            }
            // setExpanded does not always notify the viewer; send the event a
            // real click would.
            Event event = new Event();
            event.item = item;
            tree.notifyListeners(SWT.Expand, event);
            expanded |= expandItems(tree, item.getItems());
        }
        return expanded;
    }

    // --- widget text helpers ---------------------------------------------

    /** Reads a widget's text on the SWT UI thread. */
    private String textInUi(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return textOf(control);
            }
        });
    }

    /**
     * Like the base {@code findAfterLabel} but the label itself must be
     * visible too: hidden tabs stay in the widget tree, and a hidden
     * "Namespace:" label also starts with "Name".
     */
    private <T extends Control> T findVisibleAfterLabel(final Widget root,
            final Class<T> type, final String labelPrefix) {
        return inUi(new UiCall<T>() {
            @Override
            public T call() {
                for (Control control : collectControls(root)) {
                    if (!(control instanceof Label) || !effectivelyVisible(control)) {
                        continue;
                    }
                    if (!stripMnemonic(((Label) control).getText())
                            .startsWith(labelPrefix)) {
                        continue;
                    }
                    boolean afterLabel = false;
                    for (Control sibling : control.getParent().getChildren()) {
                        if (sibling == control) {
                            afterLabel = true;
                            continue;
                        }
                        if (!afterLabel) {
                            continue;
                        }
                        T match = findDescendant(sibling, type);
                        if (match != null && effectivelyVisible(match)) {
                            return match;
                        }
                    }
                }
                return null;
            }
        });
    }

    private String visibleLabelTexts(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder texts = new StringBuilder();
                for (Control control : collectControls(root)) {
                    if (control instanceof Label && effectivelyVisible(control)) {
                        String text = ((Label) control).getText();
                        if (!text.isEmpty()) {
                            texts.append('"').append(text).append("\" ");
                        }
                    }
                }
                return texts.toString();
            }
        });
    }
}
