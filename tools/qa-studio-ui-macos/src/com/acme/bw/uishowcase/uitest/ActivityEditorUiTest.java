package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Event;
import org.eclipse.swt.widgets.Label;
import org.eclipse.swt.widgets.Table;
import org.eclipse.swt.widgets.TableColumn;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;
import org.eclipse.ui.PlatformUI;

/**
 * Reusable plumbing for tests of a generated activity editor: open the demo
 * process, select an activity in the outline and query its properties page.
 *
 * <p>Widget access always runs on the SWT UI thread; only the first SWTBot
 * construction needs to happen there, see {@link AbstractUiTest}.</p>
 */
public abstract class ActivityEditorUiTest extends AbstractUiTest {

    /** Opens the first {@code .bwp} in Project Explorer and closes Welcome. */
    protected void openProcessEditor(SWTWorkbenchBot bot) {
        SWTBotView view = bot.viewById("org.eclipse.ui.navigator.ProjectExplorer");
        view.show();
        SWTBotTree tree = view.bot().tree();
        long deadline = System.currentTimeMillis() + 60000;
        SWTBotTreeItem process = null;
        while (process == null && System.currentTimeMillis() < deadline) {
            process = findTreeItemContaining(tree, ".bwp", 0);
            if (process == null) {
                sleep(1000);
            }
        }
        assertNotNull("No .bwp found in the demo workspace", process);
        System.out.println("[ui-test] opening process: " + process.getText());
        process.doubleClick();
        sleep(8000);
        try {
            bot.viewById("org.eclipse.ui.internal.introview").close();
        } catch (RuntimeException e) {
            // No welcome view.
        }
    }

    /** Selects the first outline item whose text starts with *prefix*. */
    protected void selectInOutline(SWTWorkbenchBot bot, String prefix) {
        SWTBotView outline = bot.viewById("org.eclipse.ui.views.ContentOutline");
        outline.show();
        SWTBotTree tree = outline.bot().tree();
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            SWTBotTreeItem item = findByPrefix(tree, prefix, 0);
            if (item != null) {
                item.select();
                return;
            }
            sleep(1000);
        }
        throw new AssertionError("Outline item not found: " + prefix);
    }

    /**
     * The property page composite whose title starts with *activityPrefix*.
     *
     * <p>The Tabbed Properties title is a {@code CLabel}, not a plain
     * {@code Label}, so it must be matched explicitly; waiting only for
     * {@code Label} widgets times out even though the page is visible.</p>
     */
    protected Widget activityPropertiesRoot(final Widget viewRoot, final String activityPrefix) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            Widget root = inUi(new UiCall<Widget>() {
                @Override
                public Widget call() {
                    for (Control control : collectControls(viewRoot)) {
                        boolean titled = control instanceof org.eclipse.swt.custom.CLabel
                                || control instanceof Label;
                        if (!titled || !textOf(control).startsWith(activityPrefix)) {
                            continue;
                        }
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
                    return null;
                }
            });
            if (root != null) {
                return root;
            }
            sleep(500);
        }
        throw new AssertionError("Activity property page not found: " + activityPrefix
                + "; labels: " + labelTexts(viewRoot));
    }

    // --- navigation -------------------------------------------------------

    private SWTBotTreeItem findTreeItemContaining(SWTBotTree tree, String needle, int depth) {
        for (SWTBotTreeItem item : tree.getAllItems()) {
            if (item.getText().contains(needle)) {
                return item;
            }
            SWTBotTreeItem match = findTreeItemContaining(item, needle, depth + 1);
            if (match != null) {
                return match;
            }
        }
        return null;
    }

    private SWTBotTreeItem findTreeItemContaining(SWTBotTreeItem parent, String needle,
            int depth) {
        if (depth > 6) {
            return null;
        }
        try {
            parent.expand();
        } catch (RuntimeException e) {
            return null;
        }
        for (SWTBotTreeItem child : parent.getItems()) {
            if (child.getText().contains(needle)) {
                return child;
            }
            SWTBotTreeItem match = findTreeItemContaining(child, needle, depth + 1);
            if (match != null) {
                return match;
            }
        }
        return null;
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

    protected SWTBotShell waitForShell(SWTWorkbenchBot bot, String titlePrefix,
            long timeoutMillis) {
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

    protected void sleep(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    // --- UI-thread plumbing ----------------------------------------------

    protected interface UiCall<T> {
        T call();
    }

    protected <T> T inUi(final UiCall<T> call) {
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

    protected void clickAsync(final Button button) {
        button.getDisplay().asyncExec(new Runnable() {
            @Override
            public void run() {
                button.notifyListeners(org.eclipse.swt.SWT.Selection, new Event());
            }
        });
    }

    // --- widget tree helpers ---------------------------------------------

    protected List<Control> collectControls(Widget widget) {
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

    protected <T extends Control> T findAfterLabel(final Widget root, final Class<T> type,
            final String labelPrefix) {
        return inUi(new UiCall<T>() {
            @Override
            public T call() {
                for (Control control : collectControls(root)) {
                    if (!(control instanceof Label)
                            || !stripMnemonic(((Label) control).getText())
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

    protected <T extends Control> T findDescendant(Control root, Class<T> type) {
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

    protected Label findLabelStartingWith(final Widget root, final String prefix) {
        return inUi(new UiCall<Label>() {
            @Override
            public Label call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Label
                            && stripMnemonic(((Label) control).getText())
                                    .startsWith(prefix)) {
                        return (Label) control;
                    }
                }
                return null;
            }
        });
    }

    /**
     * Like {@link #findLabelStartingWith(Widget, String)} but ignores labels
     * whose row is hidden (visibleWhen sets the row invisible, not the label
     * itself).
     */
    protected Label findVisibleLabelStartingWith(final Widget root, final String prefix) {
        return inUi(new UiCall<Label>() {
            @Override
            public Label call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Label
                            && stripMnemonic(((Label) control).getText())
                                    .startsWith(prefix)
                            && effectivelyVisible(control)) {
                        return (Label) control;
                    }
                }
                return null;
            }
        });
    }

    protected Label findLabelContaining(final Widget root, final String part) {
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

    protected Table findTable(final Widget root, final String... columns) {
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

    protected Button findButton(final Widget root, final String text) {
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

    protected Control findByText(final Widget root, final String text) {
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

    protected String labelTexts(final Widget root) {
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

    protected void waitForLabel(final Widget root, final String prefix, long timeoutMillis) {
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

    protected String textOf(Control control) {
        try {
            Method getText = control.getClass().getMethod("getText");
            Object value = getText.invoke(control);
            return value == null ? "" : value.toString();
        } catch (Exception e) {
            return "";
        }
    }

    protected int rowCountOf(final Table table) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return table.getItemCount();
            }
        });
    }

    protected boolean selectionOf(final Button button) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return button.getSelection();
            }
        });
    }

    protected boolean effectivelyVisible(Control control) {
        Control current = control;
        while (current != null && !(current instanceof org.eclipse.swt.widgets.Shell)) {
            if (!current.getVisible()) {
                return false;
            }
            current = current.getParent();
        }
        return true;
    }

    protected String stripMnemonic(String text) {
        return text == null ? "" : text.replace("&", "").trim();
    }
}
