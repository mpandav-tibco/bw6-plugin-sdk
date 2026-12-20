package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.DateTime;
import org.eclipse.swt.widgets.Event;
import org.eclipse.swt.widgets.Label;
import org.eclipse.swt.widgets.Table;
import org.eclipse.swt.widgets.TableColumn;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.jface.viewers.TableViewer;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;
import org.eclipse.ui.PlatformUI;

/**
 * Verifies the RunShowcase activity editor renders the General tab controls
 * declared by the descriptor: property reference, file and directory pickers,
 * datetime, typed table, filtered activity reference and the button dialog.
 */
public class RunShowcaseUiTest extends AbstractUiTest {

    public void testRunShowcaseActivityEditorRendersGeneralTab() {
        SWTWorkbenchBot bot = bot();
        openMainProcess(bot);
        selectInOutline(bot, "RunShowcase");
        sleep(3000);

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget());
        waitForLabel(root, "Headers", 60000);

        // General tab: activity name.
        assertNotNull("Name label missing; labels: " + labelTexts(root),
                findLabelStartingWith(root, "Name"));
        // Shared-resource property reference field.
        assertNotNull("Showcase Client property field missing",
                findAfterLabel(root, Control.class, "Showcase Client"));
        // File and directory pickers.
        assertNotNull("Config File picker missing", findAfterLabel(root, Text.class, "Config File"));
        assertNotNull("Working Directory picker missing",
                findAfterLabel(root, Text.class, "Working Directory"));
        // Datetime control.
        DateTime runAt = findAfterLabel(root, DateTime.class, "Run At");
        assertNotNull("Run At datetime missing", runAt);

        // Typed table with the declared columns.
        Table headers = findTable(root, "Name", "Value", "Retries", "Enabled");
        assertNotNull("Headers table missing", headers);
        final Button add = findButton(root, "+");
        assertNotNull("Headers add button missing", add);
        Table viewerTable = viewerTable(add);
        assertNotNull("Headers viewer table missing", viewerTable);
        int rows = rowCountOf(viewerTable);
        new org.eclipse.swtbot.swt.finder.widgets.SWTBotButton(add).click();
        sleep(1000);
        int after = rowCountOf(viewerTable);
        assertTrue("Headers add appends a row (before=" + rows + ", after=" + after
                        + ", info=" + describeAddButton(add) + ")",
                after > rows);

        // Activity reference field, filtered to Timer/Invoke (Timer is the
        // only matching activity in the demo process).
        Control targetActivity = findAfterLabel(root, Control.class, "Target Activity");
        assertNotNull("Target Activity reference missing", targetActivity);
        assertNotNull("Activity reference default missing",
                findByText(targetActivity, "Timer"));

        // Checkbox and radio controls.
        Button compressed = findAfterLabel(root, Button.class, "Compressed");
        assertNotNull("Checkbox control missing", compressed);
        assertTrue("Checkbox default", selectionOf(compressed));
        Button atLeastOnce = findButton(root, "AT_LEAST_ONCE");
        Button exactlyOnce = findButton(root, "EXACTLY_ONCE");
        assertNotNull("Radio AT_LEAST_ONCE missing", atLeastOnce);
        assertNotNull("Radio EXACTLY_ONCE missing", exactlyOnce);
        assertTrue("Radio default", selectionOf(atLeastOnce));
        assertFalse("Radio default is exclusive", selectionOf(exactlyOnce));

        // Button control opens the handler dialog.
        Button testConnection = findButton(root, "Test Connection");
        assertNotNull("Test Connection button missing", testConnection);
        clickAsync(testConnection);
        SWTBotShell dialog = waitForShell(bot, "Button clicked", 15000);
        assertNotNull("Button handler dialog did not open", dialog);
        Label message = findLabelContaining(dialog.widget, "was clicked");
        assertNotNull("Button handler message missing", message);
        dialog.bot().button("OK").click();

        // --- table cell editing + save/reopen persistence -----------------
        TableViewer headersViewer = headersViewer(add);
        assertNotNull("Headers viewer missing", headersViewer);
        int rowIndex = after - 1;
        editTextCell(headersViewer, rowIndex, 0, "X-Test");
        editTextCell(headersViewer, rowIndex, 1, "token-123");
        editTextCell(headersViewer, rowIndex, 2, "7");
        assertEquals("Name cell after edit", "X-Test", cellText(viewerTable, rowIndex, 0));
        assertEquals("Value cell after edit", "token-123", cellText(viewerTable, rowIndex, 1));
        assertEquals("Retries cell after edit", "7", cellText(viewerTable, rowIndex, 2));
        toggleCheckboxCell(headersViewer, rowIndex, 3);
        assertEquals("Enabled cell after toggle", "true", cellText(viewerTable, rowIndex, 3));

        bot.activeEditor().save();
        sleep(2000);
        assertSavedProcessContains("X-Test", "token-123");

        bot.activeEditor().close();
        sleep(3000);

        openMainProcess(bot);
        selectInOutline(bot, "RunShowcase");
        sleep(3000);
        properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget reopenedRoot = activityPropertiesRoot(properties.getWidget());
        waitForLabel(reopenedRoot, "Headers", 60000);
        Table reopenedTable = findTable(reopenedRoot, "Name", "Value", "Retries", "Enabled");
        assertNotNull("Headers table missing after reopen", reopenedTable);
        assertEquals("Header row count after reopen", 1, rowCountOf(reopenedTable));
        assertEquals("Name persisted", "X-Test", cellText(reopenedTable, 0, 0));
        assertEquals("Value persisted", "token-123", cellText(reopenedTable, 0, 1));
        assertEquals("Retries persisted", "7", cellText(reopenedTable, 0, 2));
        assertEquals("Enabled persisted", "true", cellText(reopenedTable, 0, 3));
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) reopenedRoot,
                    "ui-showcase-activity.png");
        }
    }

    // --- navigation -------------------------------------------------------

    private void openMainProcess(SWTWorkbenchBot bot) {
        SWTBotView view = bot.viewById("org.eclipse.ui.navigator.ProjectExplorer");
        view.show();
        SWTBotTree tree = view.bot().tree();
        SWTBotTreeItem item = waitForPath(tree, "UIShowcaseDemo", "Processes",
                "uishowcasedemo", "MainProcess.bwp");
        item.doubleClick();
        sleep(8000);
        try {
            bot.viewById("org.eclipse.ui.internal.introview").close();
        } catch (RuntimeException e) {
            // No welcome view.
        }
    }

    private void selectInOutline(SWTWorkbenchBot bot, String activityPrefix) {
        SWTBotView outline = bot.viewById("org.eclipse.ui.views.ContentOutline");
        outline.show();
        SWTBotTree tree = outline.bot().tree();
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            SWTBotTreeItem item = findByPrefix(tree, activityPrefix, 0);
            if (item != null) {
                item.select();
                return;
            }
            sleep(1000);
        }
        throw new AssertionError("Outline activity not found: " + activityPrefix);
    }

    private SWTBotTreeItem findByPrefix(SWTBotTreeItem parent, String prefix, int depth) {
        if (depth > 5) {
            return null;
        }
        try {
            parent.expand();
        } catch (RuntimeException e) {
            return null;
        }
        for (SWTBotTreeItem child : parent.getItems()) {
            if (child.getText().startsWith(prefix)) {
                return child;
            }
            SWTBotTreeItem match = findByPrefix(child, prefix, depth + 1);
            if (match != null) {
                return match;
            }
        }
        return null;
    }

    private SWTBotTreeItem findByPrefix(SWTBotTree tree, String prefix, int depth) {
        for (SWTBotTreeItem item : tree.getAllItems()) {
            if (item.getText().startsWith(prefix)) {
                return item;
            }
            SWTBotTreeItem match = findByPrefix(item, prefix, depth + 1);
            if (match != null) {
                return match;
            }
        }
        return null;
    }

    private SWTBotTreeItem waitForPath(SWTBotTree tree, String... segments) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            SWTBotTreeItem item = null;
            for (SWTBotTreeItem rootItem : tree.getAllItems()) {
                if (rootItem.getText().startsWith(segments[0])) {
                    item = rootItem;
                    break;
                }
            }
            for (int i = 1; i < segments.length && item != null; i++) {
                item.expand();
                item = findChild(item, segments[i]);
            }
            if (item != null) {
                return item;
            }
            sleep(1000);
        }
        throw new AssertionError("Tree path not found: " + String.join("/", segments));
    }

    private SWTBotTreeItem findChild(SWTBotTreeItem parent, String prefix) {
        for (SWTBotTreeItem child : parent.getItems()) {
            if (child.getText().startsWith(prefix)) {
                return child;
            }
        }
        return null;
    }

    private SWTBotShell waitForShell(SWTWorkbenchBot bot, String titlePrefix, long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotShell shell : bot.shells()) {
                if (shell.isVisible() && shell.getText().startsWith(titlePrefix)) {
                    return shell;
                }
            }
            sleep(250);
        }
        return null;
    }

    private void sleep(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    // --- UI-thread plumbing ----------------------------------------------

    private interface UiCall<T> {
        T call();
    }

    private <T> T inUi(final UiCall<T> call) {
        final Object[] result = new Object[1];
        final Throwable[] error = new Throwable[1];
        PlatformUI.getWorkbench().getDisplay().syncExec(new Runnable() {
            @Override
            public void run() {
                try {
                    result[0] = call.call();
                } catch (Throwable t) {
                    error[0] = t;
                }
            }
        });
        if (error[0] != null) {
            throw new AssertionError(error[0]);
        }
        @SuppressWarnings("unchecked")
        T typed = (T) result[0];
        return typed;
    }

    private void clickAsync(final Button button) {
        button.getDisplay().asyncExec(new Runnable() {
            @Override
            public void run() {
                button.notifyListeners(org.eclipse.swt.SWT.Selection, new Event());
            }
        });
    }

    private void click(final Button button) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                button.notifyListeners(org.eclipse.swt.SWT.Selection, new Event());
                return null;
            }
        });
    }

    // --- widget tree helpers ---------------------------------------------

    private List<Control> collectControls(Widget widget) {
        List<Control> controls = new ArrayList<Control>();
        collect(widget, controls);
        return controls;
    }

    private void collect(Widget widget, List<Control> controls) {
        if (widget instanceof Control) {
            controls.add((Control) widget);
        }
        if (widget instanceof Composite) {
            for (Control child : ((Composite) widget).getChildren()) {
                collect(child, controls);
            }
        }
    }

    private <T extends Control> T findAfterLabel(final Widget root, final Class<T> type,
            final String labelPrefix) {
        return inUi(new UiCall<T>() {
            @Override
            public T call() {
                for (Control control : collectControls(root)) {
                    if (!(control instanceof Label)
                            || !stripMnemonic(((Label) control).getText()).startsWith(labelPrefix)) {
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

    private <T extends Control> T findDescendant(Control root, Class<T> type) {
        if (type.isInstance(root)) {
            return type.cast(root);
        }
        if (root instanceof Composite) {
            for (Control child : ((Composite) root).getChildren()) {
                T match = findDescendant(child, type);
                if (match != null) {
                    return match;
                }
            }
        }
        return null;
    }

    private Label findLabelStartingWith(final Widget root, final String prefix) {
        return inUi(new UiCall<Label>() {
            @Override
            public Label call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Label
                            && stripMnemonic(((Label) control).getText()).startsWith(prefix)) {
                        return (Label) control;
                    }
                }
                return null;
            }
        });
    }

    private Label findLabelContaining(final Widget root, final String part) {
        return inUi(new UiCall<Label>() {
            @Override
            public Label call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Label
                            && ((Label) control).getText().contains(part)) {
                        return (Label) control;
                    }
                }
                return null;
            }
        });
    }

    private Table findTable(final Widget root, final String... columns) {
        return inUi(new UiCall<Table>() {
            @Override
            public Table call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Table) {
                        Table table = (Table) control;
                        List<String> headers = new ArrayList<String>();
                        for (TableColumn column : table.getColumns()) {
                            headers.add(column.getText());
                        }
                        if (headers.containsAll(java.util.Arrays.asList(columns))) {
                            return table;
                        }
                    }
                }
                return null;
            }
        });
    }

    private Button findButton(final Widget root, final String text) {
        return inUi(new UiCall<Button>() {
            @Override
            public Button call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Button && text.equals(textOf(control))
                            && effectivelyVisible(control)) {
                        return (Button) control;
                    }
                }
                return null;
            }
        });
    }

    /** The property page composite whose title is the RunShowcase activity. */
    private Widget activityPropertiesRoot(final Widget viewRoot) {
        return inUi(new UiCall<Widget>() {
            @Override
            public Widget call() {
                for (Control control : collectControls(viewRoot)) {
                    if (control.getClass().getSimpleName().equals("CLabel")
                            && textOf(control).startsWith("RunShowcase")) {
                        Control current = control;
                        while (current != null) {
                            if (current.getClass().getSimpleName()
                                    .endsWith("TabbedPropertyComposite")) {
                                return current;
                            }
                            current = current.getParent();
                        }
                        return control.getParent();
                    }
                }
                return viewRoot;
            }
        });
    }

    /** The Table behind the section's TableViewer (paired with the button). */
    private Table viewerTable(final Button add) {
        final TableViewer viewer = headersViewer(add);
        if (viewer == null) {
            return null;
        }
        return inUi(new UiCall<Table>() {
            @Override
            public Table call() {
                return viewer.getTable();
            }
        });
    }

    /** The TableViewer wired to the section's Headers TableField. */
    private TableViewer headersViewer(final Button add) {
        return inUi(new UiCall<TableViewer>() {
            @Override
            public TableViewer call() {
                try {
                    for (org.eclipse.swt.widgets.Listener listener
                            : add.getListeners(org.eclipse.swt.SWT.Selection)) {
                        if (!(listener instanceof org.eclipse.swt.widgets.TypedListener)) {
                            continue;
                        }
                        Object adapter = ((org.eclipse.swt.widgets.TypedListener) listener)
                                .getEventListener();
                        java.lang.reflect.Field outer = adapter.getClass()
                                .getDeclaredField("this$0");
                        outer.setAccessible(true);
                        Object owner = outer.get(adapter);
                        if (!owner.getClass().getName().endsWith("GeneralSection")) {
                            continue;
                        }
                        java.lang.reflect.Field headersField = owner.getClass()
                                .getDeclaredField("headers");
                        headersField.setAccessible(true);
                        Object tableField = headersField.get(owner);
                        return (TableViewer) tableField.getClass().getMethod("getViewer")
                                .invoke(tableField);
                    }
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
                return null;
            }
        });
    }

    /**
     * Opens the real cell editor for a text column, types the value and
     * applies it through the viewer (same path as Enter in the editor).
     */
    private void editTextCell(final TableViewer viewer, final int rowIndex,
            final int columnIndex, final String value) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                Object element = viewer.getElementAt(rowIndex);
                assertNotNull("No table row " + rowIndex, element);
                viewer.editElement(element, columnIndex);
                return null;
            }
        });
        sleep(750);
        final Text editor = visibleCellEditorText(viewer);
        assertNotNull("Cell editor Text missing for row " + rowIndex
                + " column " + columnIndex, editor);
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                editor.setText(value);
                return null;
            }
        });
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                viewer.applyEditorValue();
                return null;
            }
        });
        sleep(750);
    }

    /**
     * Activates the checkbox cell editor; CheckboxCellEditor toggles its value
     * and applies it on activation (it has no SWT control).
     */
    private void toggleCheckboxCell(final TableViewer viewer, final int rowIndex,
            final int columnIndex) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                Object element = viewer.getElementAt(rowIndex);
                assertNotNull("No table row " + rowIndex, element);
                viewer.editElement(element, columnIndex);
                return null;
            }
        });
        sleep(750);
    }

    /** The visible cell editor Text inside the Headers TableField. */
    private Text visibleCellEditorText(final TableViewer viewer) {
        return inUi(new UiCall<Text>() {
            @Override
            public Text call() {
                Control current = viewer.getTable();
                while (current != null
                        && !current.getClass().getName().endsWith("TableField")) {
                    current = current.getParent();
                }
                Widget root = current == null ? viewer.getTable() : current;
                for (Control control : collectControls(root)) {
                    if (control instanceof Text && control.getVisible()) {
                        return (Text) control;
                    }
                }
                return null;
            }
        });
    }

    private String cellText(final Table table, final int rowIndex, final int columnIndex) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                if (rowIndex >= table.getItemCount()) {
                    return "<no row " + rowIndex + ">";
                }
                return table.getItem(rowIndex).getText(columnIndex);
            }
        });
    }

    /** Asserts the saved process file on disk contains the edited values. */
    private void assertSavedProcessContains(String... needles) {
        org.eclipse.core.resources.IFile file = org.eclipse.core.resources.ResourcesPlugin
                .getWorkspace().getRoot().getProject("UIShowcaseDemo")
                .getFile("Processes/uishowcasedemo/MainProcess.bwp");
        String saved;
        try {
            saved = new String(java.nio.file.Files.readAllBytes(
                    java.nio.file.Paths.get(file.getLocation().toOSString())),
                    java.nio.charset.StandardCharsets.UTF_8);
        } catch (java.io.IOException e) {
            throw new AssertionError("Could not read saved process file: " + e);
        }
        for (String needle : needles) {
            assertTrue("Saved process file should contain \"" + needle + "\"; headers snippet: "
                    + headersSnippet(saved), saved.contains(needle));
        }
    }

    private String headersSnippet(String process) {
        int start = process.indexOf("<headers");
        if (start < 0) {
            return "(no <headers> element)";
        }
        return process.substring(start, Math.min(process.length(), start + 400));
    }

    private String describeAddButton(final Button add) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder info = new StringBuilder();
                try {
                    for (org.eclipse.swt.widgets.Listener listener
                            : add.getListeners(org.eclipse.swt.SWT.Selection)) {
                        if (!(listener instanceof org.eclipse.swt.widgets.TypedListener)) {
                            continue;
                        }
                        Object adapter = ((org.eclipse.swt.widgets.TypedListener) listener)
                                .getEventListener();
                        java.lang.reflect.Field outer = adapter.getClass()
                                .getDeclaredField("this$0");
                        outer.setAccessible(true);
                        Object owner = outer.get(adapter);
                        if (!owner.getClass().getName().endsWith("GeneralSection")) {
                            continue;
                        }
                        info.append("section=").append(owner.getClass().getName());
                        Object input = owner.getClass().getMethod("getInput").invoke(owner);
                        info.append(" input=").append(input == null ? "null"
                                : input.getClass().getName());
                        java.lang.reflect.Field headersField = owner.getClass()
                                .getDeclaredField("headers");
                        headersField.setAccessible(true);
                        Object tableField = headersField.get(owner);
                        info.append(" tableField=").append(tableField == null ? "null"
                                : tableField.getClass().getSimpleName());
                        if (tableField != null) {
                            Object viewer = tableField.getClass().getMethod("getViewer")
                                    .invoke(tableField);
                            info.append(" viewer=").append(viewer == null ? "null"
                                    : viewer.getClass().getSimpleName());
                            if (viewer != null) {
                                Object viewerInput = viewer.getClass().getMethod("getInput")
                                        .invoke(viewer);
                                info.append(" viewerInput=").append(viewerInput == null ? "null"
                                        : viewerInput.getClass().getName() + " size="
                                                + ((java.util.Collection<?>) viewerInput).size());
                            }
                        }
                    }
                } catch (Exception e) {
                    info.append("introspection failed: ").append(e);
                }
                return info.toString();
            }
        });
    }

    private String buttonTexts(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder texts = new StringBuilder();
                for (Control control : collectControls(root)) {
                    if (control instanceof Button) {
                        texts.append('"').append(((Button) control).getText())
                                .append("\"(").append(control.getParent().getClass().getSimpleName())
                                .append(" visible=").append(effectivelyVisible(control))
                                .append(") ");
                    }
                }
                return texts.toString();
            }
        });
    }

    private String labelTexts(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder texts = new StringBuilder();
                for (Control control : collectControls(root)) {
                    if (control instanceof Label) {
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

    private Control findByText(final Widget root, final String text) {
        return inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                for (Control control : collectControls(root)) {
                    try {
                        Method getText = control.getClass().getMethod("getText");
                        Object value = getText.invoke(control);
                        if (value != null && text.equals(value.toString())) {
                            return control;
                        }
                    } catch (Exception ignored) {
                        // No text on this control.
                    }
                }
                return null;
            }
        });
    }

    private void waitForLabel(final Widget root, final String prefix, long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            if (findLabelStartingWith(root, prefix) != null) {
                return;
            }
            sleep(500);
        }
        throw new AssertionError("Label not found: " + prefix);
    }

    // --- widget property helpers -----------------------------------------

    private String textOf(Control control) {
        try {
            Method getText = control.getClass().getMethod("getText");
            Object value = getText.invoke(control);
            return value == null ? "" : value.toString();
        } catch (Exception e) {
            return "";
        }
    }

    private int rowCountOf(final Table table) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return table.getItemCount();
            }
        });
    }

    private boolean selectionOf(final Button button) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return button.getSelection();
            }
        });
    }

    private boolean effectivelyVisible(Control control) {
        Control current = control;
        while (current != null && !(current instanceof org.eclipse.swt.widgets.Shell)) {
            if (!current.getVisible()) {
                return false;
            }
            current = current.getParent();
        }
        return true;
    }

    private String stripMnemonic(String text) {
        return text == null ? "" : text.replace("&", "").trim();
    }
}
