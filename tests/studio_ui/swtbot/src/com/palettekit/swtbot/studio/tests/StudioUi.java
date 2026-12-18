package com.palettekit.swtbot.studio.tests;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.function.BooleanSupplier;
import java.util.function.Supplier;

import org.eclipse.core.resources.IFile;
import org.eclipse.core.resources.ResourcesPlugin;
import org.eclipse.core.runtime.Path;
import org.eclipse.gef.EditPart;
import org.eclipse.gef.GraphicalViewer;
import org.eclipse.gmf.runtime.diagram.ui.parts.IDiagramWorkbenchPart;
import org.eclipse.swt.custom.CTabFolder;
import org.eclipse.swt.custom.CTabItem;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.Label;
import org.eclipse.swt.widgets.Shell;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Table;
import org.eclipse.swt.widgets.TableColumn;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.ui.IEditorPart;
import org.eclipse.ui.IViewPart;
import org.eclipse.ui.IWorkbenchPage;
import org.eclipse.ui.PlatformUI;
import org.eclipse.ui.ide.IDE;
import org.eclipse.ui.intro.IIntroManager;
import org.eclipse.ui.intro.IIntroPart;
import org.eclipse.ui.part.IPage;
import org.eclipse.ui.views.properties.PropertySheet;
import org.eclipse.ui.views.properties.tabbed.ITabDescriptor;
import org.eclipse.ui.views.properties.tabbed.TabbedPropertySheetPage;

/**
 * Helpers shared by the Studio UI tests: workbench/editor lookup, activity
 * selection, Properties view tab handling and SWT widget-tree queries.
 *
 * <p>All widget access runs on the SWT display thread. Widget-level finders
 * use labels, text and widget types (never pixel coordinates).</p>
 */
public final class StudioUi {

    public static final String PRODUCT_NAME = "TIBCO Business Studio for BusinessWorks";

    private StudioUi() {
    }

    public static <T> T getOnUiThread(Supplier<T> supplier) {
        Display display = PlatformUI.getWorkbench().getDisplay();
        if (display.getThread() == Thread.currentThread()) {
            return supplier.get();
        }
        final Object[] result = new Object[1];
        display.syncExec(() -> result[0] = supplier.get());
        @SuppressWarnings("unchecked")
        T typed = (T) result[0];
        return typed;
    }

    public static void runOnUiThread(Runnable runnable) {
        getOnUiThread(() -> {
            runnable.run();
            return null;
        });
    }

    public static SWTBotShell findMainShell(SWTWorkbenchBot bot, long timeoutMs) {
        long deadline = System.currentTimeMillis() + timeoutMs;
        while (System.currentTimeMillis() < deadline) {
            try {
                for (SWTBotShell shell : bot.shells()) {
                    try {
                        String text = shell.getText();
                        if (text != null && text.contains(PRODUCT_NAME)) {
                            return shell;
                        }
                    } catch (Exception ignored) {
                        // disposed between enumeration and read
                    }
                }
            } catch (Exception ignored) {
                // workbench shutting down
            }
            if (timeoutMs <= 1000) {
                return null;
            }
            bot.sleep(500);
        }
        return null;
    }

    public static SWTBotShell waitForShell(SWTWorkbenchBot bot, String title, long timeoutMs) {
        long deadline = System.currentTimeMillis() + timeoutMs;
        while (System.currentTimeMillis() < deadline) {
            try {
                for (SWTBotShell shell : bot.shells()) {
                    try {
                        if (title.equals(shell.getText())) {
                            return shell;
                        }
                    } catch (Exception ignored) {
                        // disposed between enumeration and read
                    }
                }
            } catch (Exception ignored) {
                // workbench shutting down
            }
            bot.sleep(250);
        }
        return null;
    }

    /**
     * Close the Welcome page. On a fresh workspace the Design perspective
     * starts minimized behind it, so every workbench view and editor is
     * unrendered until the intro is closed.
     */
    public static void closeIntro() {
        runOnUiThread(() -> {
            try {
                IIntroManager manager = PlatformUI.getWorkbench().getIntroManager();
                IIntroPart intro = manager.getIntro();
                if (intro != null) {
                    manager.closeIntro(intro);
                }
            } catch (Exception e) {
                throw new RuntimeException("Could not close the Welcome page", e);
            }
        });
    }

    public static void importProjects(String... names) throws Exception {
        for (String name : names) {
            WorkspaceSupport.importProject(name);
        }
    }

    public static IEditorPart openEditor(String projectRelativePath) throws Exception {
        final Exception[] failure = new Exception[1];
        final IEditorPart[] result = new IEditorPart[1];
        runOnUiThread(() -> {
            try {
                IWorkbenchPage page = PlatformUI.getWorkbench().getActiveWorkbenchWindow().getActivePage();
                IFile file = ResourcesPlugin.getWorkspace().getRoot()
                        .getFile(new Path("/" + projectRelativePath));
                if (!file.exists()) {
                    throw new IllegalStateException("Workspace file not found: " + projectRelativePath);
                }
                result[0] = IDE.openEditor(page, file, true);
            } catch (Exception e) {
                failure[0] = e;
            }
        });
        if (failure[0] != null) {
            throw failure[0];
        }
        return result[0];
    }

    private static GraphicalViewer viewerOf(IEditorPart editor) {
        if (editor instanceof IDiagramWorkbenchPart) {
            return ((IDiagramWorkbenchPart) editor).getDiagramGraphicalViewer();
        }
        Object adapter = editor.getAdapter(GraphicalViewer.class);
        return adapter instanceof GraphicalViewer ? (GraphicalViewer) adapter : null;
    }

    /**
     * Select an activity in a process diagram by its model name: looks up the
     * GEF edit-part registry (keys look like {@code RunShowcase(4002)}) and
     * selects the matching {@code ActivityEditPart}.
     */
    public static EditPart selectActivity(IEditorPart editor, String activityName) {
        return getOnUiThread(() -> {
            GraphicalViewer viewer = viewerOf(editor);
            if (viewer == null) {
                return null;
            }
            EditPart found = null;
            for (Object entryObject : viewer.getEditPartRegistry().entrySet()) {
                java.util.Map.Entry<?, ?> entry = (java.util.Map.Entry<?, ?>) entryObject;
                if (!(entry.getValue() instanceof EditPart)) {
                    continue;
                }
                EditPart editPart = (EditPart) entry.getValue();
                String key = String.valueOf(entry.getKey());
                if ("ActivityEditPart".equals(editPart.getClass().getSimpleName())
                        && key.contains(activityName + "(")) {
                    found = editPart;
                    break;
                }
            }
            if (found != null) {
                viewer.setSelection(new org.eclipse.jface.viewers.StructuredSelection(found));
                viewer.reveal(found);
            }
            return found;
        });
    }

    public static TabbedPropertySheetPage propertiesPage() {
        return getOnUiThread(() -> {
            IWorkbenchPage page = PlatformUI.getWorkbench().getActiveWorkbenchWindow().getActivePage();
            IViewPart part = page.findView("org.eclipse.ui.views.PropertySheet");
            if (!(part instanceof PropertySheet)) {
                return null;
            }
            IPage current = ((PropertySheet) part).getCurrentPage();
            return current instanceof TabbedPropertySheetPage ? (TabbedPropertySheetPage) current : null;
        });
    }

    public static Control propertiesControl() {
        TabbedPropertySheetPage page = propertiesPage();
        return page == null ? null : page.getControl();
    }

    public static List<String> activeTabLabels() {
        return getOnUiThread(() -> {
            TabbedPropertySheetPage page = propertiesPage();
            List<String> labels = new ArrayList<>();
            if (page != null) {
                for (ITabDescriptor descriptor : page.getActiveTabs()) {
                    labels.add(descriptor.getLabel());
                }
            }
            return labels;
        });
    }

    /** Select a Properties view tab by its visible label. */
    public static void selectTab(String label) {
        Boolean selected = getOnUiThread(() -> {
            TabbedPropertySheetPage page = propertiesPage();
            if (page == null) {
                return false;
            }
            for (ITabDescriptor descriptor : page.getActiveTabs()) {
                if (label.equals(descriptor.getLabel())) {
                    page.setSelectedTab(descriptor.getId());
                    return true;
                }
            }
            return false;
        });
        if (!selected) {
            throw new AssertionError("Properties tab not found: " + label
                    + " (available: " + activeTabLabels() + ")");
        }
    }

    /**
     * The SWT control of an open editor, taken from the editor-area tab item
     * that carries the editor title (falling back to the part's Control
     * adapter).
     */
    public static Control editorControl(IEditorPart editor) {
        return getOnUiThread(() -> {
            Shell shell = PlatformUI.getWorkbench().getActiveWorkbenchWindow().getShell();
            for (CTabFolder folder : descendants(shell, CTabFolder.class)) {
                for (CTabItem item : folder.getItems()) {
                    if (editor.getTitle().equals(item.getText()) && item.getControl() != null) {
                        return item.getControl();
                    }
                }
            }
            Object adapter = editor.getAdapter(Control.class);
            return adapter instanceof Control ? (Control) adapter : null;
        });
    }

    public static List<Control> descendants(Control root) {
        return getOnUiThread(() -> {
            List<Control> result = new ArrayList<>();
            collect(root, result);
            return result;
        });
    }

    private static void collect(Control control, List<Control> result) {
        if (control == null || control.isDisposed()) {
            return;
        }
        result.add(control);
        if (control instanceof Composite) {
            for (Control child : ((Composite) control).getChildren()) {
                collect(child, result);
            }
        }
    }

    public static <T extends Control> List<T> descendants(Control root, Class<T> type) {
        return getOnUiThread(() -> {
            List<T> result = new ArrayList<>();
            for (Control control : descendants(root)) {
                if (type.isInstance(control)) {
                    result.add(type.cast(control));
                }
            }
            return result;
        });
    }

    public static <T extends Control> List<T> visibleDescendants(Control root, Class<T> type) {
        return getOnUiThread(() -> {
            List<T> result = new ArrayList<>();
            for (Control control : descendants(root)) {
                if (type.isInstance(control) && control.isVisible()) {
                    result.add(type.cast(control));
                }
            }
            return result;
        });
    }

    public static Label findLabel(Control root, String text) {
        return getOnUiThread(() -> {
            for (Label label : visibleDescendants(root, Label.class)) {
                if (text.equals(label.getText())) {
                    return label;
                }
            }
            return null;
        });
    }

    public static Button findButton(Control root, String text) {
        return getOnUiThread(() -> {
            for (Button button : visibleDescendants(root, Button.class)) {
                if (text.equals(button.getText())) {
                    return button;
                }
            }
            return null;
        });
    }

    /**
     * The first visible non-label control after a label in the same row
     * composite, i.e. the field widget the label describes.
     */
    public static Control fieldAfterLabel(Control root, String labelText) {
        return getOnUiThread(() -> {
            Label label = findLabel(root, labelText);
            if (label == null) {
                return null;
            }
            Composite parent = label.getParent();
            Control[] children = parent.getChildren();
            int index = -1;
            for (int i = 0; i < children.length; i++) {
                if (children[i] == label) {
                    index = i;
                    break;
                }
            }
            for (int i = index + 1; i < children.length; i++) {
                Control child = children[i];
                if (!(child instanceof Label) && child.isVisible() && !child.isDisposed()) {
                    return child;
                }
            }
            return null;
        });
    }

    public static Text textFieldAfterLabel(Control root, String labelText) {
        return firstOf(fieldAfterLabel(root, labelText), Text.class);
    }

    public static Spinner spinnerAfterLabel(Control root, String labelText) {
        return firstOf(fieldAfterLabel(root, labelText), Spinner.class);
    }

    public static Button buttonAfterLabel(Control root, String labelText) {
        return firstOf(fieldAfterLabel(root, labelText), Button.class);
    }

    private static <T extends Control> T firstOf(Control root, Class<T> type) {
        if (root == null) {
            return null;
        }
        List<T> found = getOnUiThread(() -> visibleDescendants(root, type));
        return found.isEmpty() ? null : found.get(0);
    }

    public static Label resultLabel(Button button) {
        return getOnUiThread(() -> {
            Composite parent = button.getParent();
            for (Control child : parent.getChildren()) {
                if (child instanceof Label && child != button && child.isVisible()) {
                    return (Label) child;
                }
            }
            return null;
        });
    }

    public static String textOf(Text text) {
        return getOnUiThread(() -> text.getText());
    }

    public static String textOf(Label label) {
        return getOnUiThread(() -> label.getText());
    }

    public static int selectionOf(Spinner spinner) {
        return getOnUiThread(() -> spinner.getSelection());
    }

    public static boolean selectionOf(Button button) {
        return getOnUiThread(() -> button.getSelection());
    }

    public static List<String> tableColumns(Table table) {
        return getOnUiThread(() -> {
            List<String> columns = new ArrayList<>();
            for (TableColumn column : table.getColumns()) {
                columns.add(column.getText());
            }
            return columns;
        });
    }

    public static List<String> visibleLabelTexts(Control root) {
        return getOnUiThread(() -> {
            List<String> texts = new ArrayList<>();
            for (Label label : visibleDescendants(root, Label.class)) {
                texts.add(label.getText());
            }
            return texts;
        });
    }

    public static List<Integer> visibleSpinnerValues(Control root) {
        return getOnUiThread(() -> {
            List<Integer> values = new ArrayList<>();
            for (Spinner spinner : visibleDescendants(root, Spinner.class)) {
                values.add(spinner.getSelection());
            }
            return values;
        });
    }

    /**
     * Items of the TIBCO {@code CustomComboField} inside a field composite,
     * read reflectively so the test bundle needs no TIBCO design bundle.
     */
    public static List<String> comboItems(Control field) {
        return getOnUiThread(() -> {
            Control combo = findCustomCombo(field);
            if (combo == null) {
                return Collections.emptyList();
            }
            try {
                Method method = combo.getClass().getMethod("getItems");
                String[] items = (String[]) method.invoke(combo);
                return items == null ? Collections.emptyList() : Arrays.asList(items);
            } catch (Exception e) {
                throw new RuntimeException("Could not read combo items", e);
            }
        });
    }

    public static String comboText(Control field) {
        return getOnUiThread(() -> {
            Control combo = findCustomCombo(field);
            if (combo == null) {
                return null;
            }
            try {
                Method method = combo.getClass().getMethod("getText");
                return (String) method.invoke(combo);
            } catch (Exception e) {
                throw new RuntimeException("Could not read combo text", e);
            }
        });
    }

    private static Control findCustomCombo(Control field) {
        for (Control control : descendants(field)) {
            if ("com.tibco.bw.design.internal.util.CustomComboField".equals(
                    control.getClass().getName())) {
                return control;
            }
        }
        return null;
    }

    public static void waitUntil(SWTWorkbenchBot bot, String description, long timeoutMs,
            BooleanSupplier condition) {
        long deadline = System.currentTimeMillis() + timeoutMs;
        while (System.currentTimeMillis() < deadline) {
            if (condition.getAsBoolean()) {
                return;
            }
            bot.sleep(500);
        }
        throw new AssertionError("Timed out after " + timeoutMs + "ms waiting for " + description);
    }
}
