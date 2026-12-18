package com.acme.bw.uishowcase.uitest;

import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.Table;
import org.eclipse.swt.widgets.TableColumn;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Exploratory dump of the RunShowcase activity editor: process outline and
 * the properties view shown when the activity is selected.
 */
public class DiscoverActivityUiTest extends AbstractUiTest {

    public void testDumpProcessEditorAndProperties() {
        SWTWorkbenchBot bot = bot();
        openMainProcess(bot);

        SWTBotView outline = bot.viewById("org.eclipse.ui.views.ContentOutline");
        outline.show();
        SWTBotTree tree = outline.bot().tree();
        System.out.println("[ui-test] --- outline ---");
        dumpTree(tree, "  ", 0);

        SWTBotTreeItem activity = null;
        for (SWTBotTreeItem item : allItems(tree, 0)) {
            if (item.getText().startsWith("RunShowcase")) {
                activity = item;
                break;
            }
        }
        System.out.println("[ui-test] activity item: "
                + (activity == null ? "<not found>" : activity.getText()));
        if (activity == null) {
            return;
        }
        activity.select();
        sleep(3000);
        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        System.out.println("[ui-test] --- properties view ---");
        dumpWidgets(properties.getWidget(), "");
    }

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
            if (item != null) {
                for (int i = 1; i < segments.length && item != null; i++) {
                    item.expand();
                    item = findChild(item, segments[i]);
                }
                if (item != null) {
                    return item;
                }
            }
            sleep(1000);
        }
        System.out.println("[ui-test] --- project tree at timeout ---");
        dumpTree(tree, "  ", 0);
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

    private List<SWTBotTreeItem> allItems(SWTBotTree tree, int depth) {
        List<SWTBotTreeItem> items = new ArrayList<SWTBotTreeItem>();
        for (SWTBotTreeItem item : tree.getAllItems()) {
            collect(item, items, depth);
        }
        return items;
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

    private void sleep(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private void dumpWidgets(final Widget widget, final String prefix) {
        widget.getDisplay().syncExec(new Runnable() {
            @Override
            public void run() {
                dumpControl(widget, prefix);
            }
        });
    }

    private void dumpControl(Widget widget, String prefix) {
        System.out.println("[ui-test] " + prefix + widget.getClass().getSimpleName()
                + " " + describe(widget));
        if (widget instanceof Composite) {
            for (Control child : ((Composite) widget).getChildren()) {
                dumpControl(child, prefix + "  ");
            }
        }
    }

    private String describe(Widget widget) {
        StringBuilder text = new StringBuilder();
        try {
            java.lang.reflect.Method getText = widget.getClass().getMethod("getText");
            Object value = getText.invoke(widget);
            if (value != null) {
                text.append('"').append(value).append('"');
            }
        } catch (Exception ignored) {
            // No text.
        }
        if (widget instanceof Text) {
            text.append(" message=\"").append(((Text) widget).getMessage()).append('"');
        }
        if (widget instanceof Table) {
            text.append(" columns=[");
            for (TableColumn column : ((Table) widget).getColumns()) {
                text.append(column.getText()).append(' ');
            }
            text.append(']');
        }
        if (widget instanceof Button || widget instanceof Text) {
            text.append(" enabled=").append(((Control) widget).getEnabled())
                    .append(" visible=").append(((Control) widget).getVisible());
        }
        return text.toString();
    }

    private void dumpTree(SWTBotTree tree, String prefix, int depth) {
        if (depth > 5) {
            return;
        }
        for (SWTBotTreeItem item : tree.getAllItems()) {
            System.out.println("[ui-test] " + prefix + item.getText());
            try {
                item.expand();
                for (SWTBotTreeItem child : item.getItems()) {
                    dumpItem(child, prefix + "  ", depth + 1);
                }
            } catch (RuntimeException e) {
                // Leaf.
            }
        }
    }

    private void dumpItem(SWTBotTreeItem item, String prefix, int depth) {
        if (depth > 5) {
            return;
        }
        System.out.println("[ui-test] " + prefix + item.getText());
        try {
            item.expand();
            for (SWTBotTreeItem child : item.getItems()) {
                dumpItem(child, prefix + "  ", depth + 1);
            }
        } catch (RuntimeException e) {
            // Leaf.
        }
    }
}
