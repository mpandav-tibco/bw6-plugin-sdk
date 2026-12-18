package com.acme.bw.uishowcase.uitest;

import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.Shell;
import org.eclipse.swt.widgets.Table;
import org.eclipse.swt.widgets.TableColumn;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Tree;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotEditor;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Exploratory dump of Studio's views, menus, wizards and editors.
 * Used to discover the navigation paths the real verification test asserts.
 */
public class DiscoverStudioUiTest extends AbstractUiTest {

    public void testDumpUiStructure() {
        SWTWorkbenchBot bot = bot();
        SWTBotShell mainShell = workbenchShell(bot);
        System.out.println("[ui-test] workbench shell: " + mainShell.getText());

        for (SWTBotView view : bot.views()) {
            System.out.println("[ui-test] view: " + view.getTitle()
                    + " | " + view.getViewReference().getId());
        }
    }

    public void testDumpProjectExplorer() {
        SWTWorkbenchBot bot = bot();
        SWTBotView view = bot.viewById("org.eclipse.ui.navigator.ProjectExplorer");
        view.show();
        SWTBotTree tree = view.bot().tree();
        System.out.println("[ui-test] project explorer:");
        dumpTree(tree, "  ", 0);
    }

    public void testDumpSharedResourceWizard() {
        SWTWorkbenchBot bot = bot();
        SWTBotShell wizard = openSharedResourceWizard(bot);
        wizard.bot().button("Next >").click();
        System.out.println("[ui-test] --- wizard page after Next ---");
        dumpWidgets(wizard.widget, "");
        wizard.bot().button("Cancel").click();
    }

    public void testCreateSharedResource() {
        SWTWorkbenchBot bot = bot();
        // Seed the wizard from the project's Resources folder.
        selectProjectFolder(bot, "UIShowcaseDemo", "Resources");

        SWTBotShell wizard = openSharedResourceWizard(bot);
        wizard.bot().button("Next >").click();
        System.out.println("[ui-test] --- wizard page seeded from selection ---");
        dumpWidgets(wizard.widget, "");
        System.out.println("[ui-test] Finish enabled="
                + wizard.bot().button("&Finish").isEnabled());
        if (wizard.bot().button("&Finish").isEnabled()) {
            wizard.bot().button("&Finish").click();
            sleep(8000);
            closeWelcome(bot);
            for (SWTBotEditor editor : bot.editors()) {
                System.out.println("[ui-test] editor: " + editor.getTitle());
            }
            for (SWTBotEditor editor : bot.editors()) {
                if (editor.getTitle().toLowerCase().contains("showcase")) {
                    editor.show();
                    sleep(2000);
                    System.out.println("[ui-test] --- ShowcaseClient editor ---");
                    dumpWidgets(editor.getWidget(), "");
                }
            }
        } else {
            wizard.bot().button("Cancel").click();
        }
    }

    private void closeWelcome(SWTWorkbenchBot bot) {
        try {
            bot.viewById("org.eclipse.ui.internal.introview").close();
        } catch (RuntimeException e) {
            // No welcome view in this workspace.
        }
    }

    public void testDumpFolderBrowser() {
        SWTWorkbenchBot bot = bot();
        SWTBotShell wizard = openSharedResourceWizard(bot);
        wizard.bot().button("Next >").click();
        wizard.bot().button("Browse...").click();
        sleep(1000);
        for (SWTBotShell shell : bot.shells()) {
            if (shell.isVisible() && !shell.getText().contains("limbo")
                    && !shell.getText().contains("TIBCO Business Studio")) {
                System.out.println("[ui-test] --- folder browser: " + shell.getText() + " ---");
                dumpWidgets(shell.widget, "");
            }
        }
        bot.button("Cancel").click();
        wizard.bot().button("Cancel").click();
    }

    private SWTBotShell openSharedResourceWizard(SWTWorkbenchBot bot) {
        SWTBotShell mainShell = workbenchShell(bot);
        bot.menu(mainShell).menu("File").menu("New").menu("Other...").click();
        SWTBotShell wizard = dialogShellWithTree(bot);
        SWTBotTree tree = wizard.bot().tree(0);
        SWTBotTreeItem item = tree.expandNode("TIBCO Resource", "UI Showcase Client");
        item.select();
        return wizard;
    }

    private void sleep(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private SWTBotShell dialogShellWithTree(SWTWorkbenchBot bot) {
        long deadline = System.currentTimeMillis() + 15000;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotShell shell : bot.shells()) {
                if (shell.isVisible()
                        && !shell.getText().contains("TIBCO Business Studio")
                        && !shell.getText().contains("limbo")
                        && hasControl(shell.widget, Tree.class)) {
                    return shell;
                }
            }
            sleep(500);
        }
        throw new AssertionError("No visible wizard shell containing a tree found");
    }

    private boolean hasControl(final Control root, final Class<?> type) {
        final boolean[] found = new boolean[1];
        root.getDisplay().syncExec(new Runnable() {
            @Override
            public void run() {
                found[0] = findControl(root, type) != null;
            }
        });
        return found[0];
    }

    private Control findControl(Control root, Class<?> type) {
        if (type.isInstance(root)) {
            return root;
        }
        if (root instanceof Composite) {
            for (Control child : ((Composite) root).getChildren()) {
                Control match = findControl(child, type);
                if (match != null) {
                    return match;
                }
            }
        }
        return null;
    }

    private void dumpWidgets(final Widget widget, final String prefix) {
        final Display display = widget.getDisplay();
        display.syncExec(new Runnable() {
            @Override
            public void run() {
                if (widget instanceof Control) {
                    dumpControl((Control) widget, prefix);
                } else {
                    System.out.println("[ui-test] " + prefix + widget.getClass().getSimpleName());
                }
            }
        });
    }

    private void dumpControl(Control control, String prefix) {
        System.out.println("[ui-test] " + prefix + control.getClass().getSimpleName()
                + " " + describe(control));
        if (control instanceof Composite) {
            for (Control child : ((Composite) control).getChildren()) {
                dumpControl(child, prefix + "  ");
            }
        }
    }

    private String describe(Control control) {
        StringBuilder text = new StringBuilder();
        try {
            java.lang.reflect.Method getText = control.getClass().getMethod("getText");
            Object value = getText.invoke(control);
            if (value != null) {
                text.append('"').append(value).append('"');
            }
        } catch (Exception ignored) {
            // The widget has no text.
        }
        if (control instanceof Text) {
            text.append(" message=\"").append(((Text) control).getMessage()).append('"');
        }
        if (control instanceof Table) {
            text.append(" columns=[");
            for (TableColumn column : ((Table) control).getColumns()) {
                text.append(column.getText()).append(' ');
            }
            text.append(']');
        }
        if (control instanceof org.eclipse.swt.widgets.Tree) {
            dumpSwtTree((org.eclipse.swt.widgets.Tree) control, "    ");
        }
        if (control instanceof Button || control instanceof Text) {
            text.append(" enabled=").append(control.getEnabled())
                    .append(" visible=").append(control.getVisible());
        }
        return text.toString();
    }

    private void dumpSwtTree(org.eclipse.swt.widgets.Tree tree, String prefix) {
        int columns = tree.getColumnCount();
        for (org.eclipse.swt.widgets.TreeItem item : tree.getItems()) {
            item.setExpanded(true);
            System.out.println("[ui-test] " + prefix + "- " + describeTreeItem(item, columns));
            dumpSwtTreeItem(item, prefix + "  ", 0, columns);
        }
    }

    private void dumpSwtTreeItem(org.eclipse.swt.widgets.TreeItem item, String prefix,
            int depth, int columns) {
        if (depth > 8) {
            return;
        }
        for (org.eclipse.swt.widgets.TreeItem child : item.getItems()) {
            child.setExpanded(true);
            System.out.println("[ui-test] " + prefix + "- " + describeTreeItem(child, columns));
            dumpSwtTreeItem(child, prefix + "  ", depth + 1, columns);
        }
    }

    private String describeTreeItem(org.eclipse.swt.widgets.TreeItem item, int columns) {
        StringBuilder text = new StringBuilder();
        text.append('[').append(item.getText()).append(']');
        for (int i = 1; i < columns; i++) {
            text.append('[').append(item.getText(i)).append(']');
        }
        return text.toString();
    }

    private void dumpTree(SWTBotTree tree, String prefix, int depth) {
        if (depth > 4) {
            return;
        }
        for (SWTBotTreeItem item : tree.getAllItems()) {
            System.out.println("[ui-test] " + prefix + item.getText());
            try {
                item.expand();
                if (item.getItems().length > 0) {
                    dumpItems(item, prefix + "  ", depth + 1);
                }
            } catch (RuntimeException e) {
                // Leaf or lazily populated node.
            }
        }
    }

    private void dumpItems(SWTBotTreeItem item, String prefix, int depth) {
        if (depth > 4) {
            return;
        }
        for (SWTBotTreeItem child : item.getItems()) {
            System.out.println("[ui-test] " + prefix + child.getText());
            try {
                child.expand();
                if (child.getItems().length > 0) {
                    dumpItems(child, prefix + "  ", depth + 1);
                }
            } catch (RuntimeException e) {
                // Leaf.
            }
        }
    }
}
