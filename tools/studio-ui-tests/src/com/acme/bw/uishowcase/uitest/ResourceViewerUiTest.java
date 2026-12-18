package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.core.resources.IFile;
import org.eclipse.core.resources.IProject;
import org.eclipse.core.resources.IResource;
import org.eclipse.core.resources.ResourcesPlugin;
import org.eclipse.swt.SWT;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.Event;
import org.eclipse.swt.widgets.Label;
import org.eclipse.swt.widgets.Shell;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotEditor;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotButton;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTable;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotText;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Verifies the resource-viewer controls of the ShowcaseClient shared-resource
 * editor in real Studio: the {@code SSL Client} field (default
 * {@code resourceViewer: resource}) and the {@code Identity Provider} field
 * ({@code resourceViewer: identity}).
 *
 * <p>For each field the test creates the backing shared resource, selects it
 * through the viewer's Browse button and then activates the viewer's
 * ImageHyperlink; the hyperlink must open the editor of the referenced
 * resource (BW's {@code SRHyperLinkOpener} resolves the name and calls
 * {@code IDE.openEditor}).</p>
 */
public class ResourceViewerUiTest extends ActivityEditorUiTest {

    static {
        // Three shared-resource editors and two picker round trips exceed the
        // default five-minute watchdog. run.sh still caps the run at ten
        // minutes.
        if (System.getProperty("uitest.watchdog.seconds") == null) {
            System.setProperty("uitest.watchdog.seconds", "540");
        }
    }

    private static final String PROJECT = "UIShowcaseDemo";
    private static final String FOLDER = "Resources";
    private static final String IDENTITY = "IdentityViewerTarget";
    private static final String SSL = "SslViewerTarget";

    public void testResourceViewerLinksOpenReferencedResources() {
        SWTWorkbenchBot bot = bot();

        // Create the two resources the viewers point at first: the picker only
        // lists resources that already exist in the workspace index.
        createSharedResource(bot, "Identity Provider", IDENTITY);
        closeEditorsContaining(bot, IDENTITY);
        forceIndex(findResourceFile(IDENTITY));
        createSharedResource(bot, "SSL Client Configuration", SSL);
        closeEditorsContaining(bot, SSL);
        forceIndex(findResourceFile(SSL));

        // The ShowcaseClient editor hosts both resource viewers.
        createSharedResource(bot, "UI Showcase Client", null);
        Widget root = findShellWithLabel(bot, "Scheme", 60000);
        System.out.println("[ui-test] editor shell: " + titleOf((Shell) root));

        checkViewerLink(bot, root, "Identity Provider", IDENTITY);
        checkViewerLink(bot, root, "SSL Client", SSL);
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root, "resource-viewer.png");
        }
    }

    /**
     * Selects *resourceName* through the Browse button of the viewer labelled
     * *label*, then activates the viewer hyperlink and asserts the referenced
     * resource's editor opens.
     */
    private void checkViewerLink(SWTWorkbenchBot bot, Widget root, final String label,
            final String resourceName) {
        System.out.println("[ui-test] === resource viewer: " + label + " -> " + resourceName + " ===");
        final Control link = findByText(root, label);
        assertNotNull("No hyperlink rendered for " + label + "; widgets: " + describeWidgets(root),
                link);
        final Control row = inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                return link.getParent();
            }
        });
        Button browse = findFirstButton(row);
        assertNotNull("Browse button missing next to " + label + "; widgets: "
                + describeWidgets(row), browse);

        clickAsync(browse);
        selectResourceInPicker(bot, resourceName);

        Text field = findFirstText(row);
        assertNotNull("Resource text field missing next to " + label, field);
        waitForTextValue(field, resourceName, 30000);
        assertTrue("Viewer hyperlink for " + label
                        + " must be enabled once a resource is selected; parent chain: "
                        + parentChain(link),
                enabledOf(link));

        activateHyperlink(link);
        SWTBotEditor editor = waitForEditor(bot, resourceName, 60000);
        assertNotNull("Hyperlink " + label + " did not open the editor of " + resourceName,
                editor);
        System.out.println("[ui-test] " + label + " hyperlink opened editor: "
                + editor.getTitle());
        editor.close();
        sleep(500);
    }

    // --- creating shared resources ---------------------------------------

    /**
     * Creates a shared resource with the given wizard entry (under the
     * "TIBCO Resource" category) and, when non-null, renames it. The wizard
     * opens the new resource's editor before returning.
     */
    private void createSharedResource(SWTWorkbenchBot bot, String wizardName,
            String resourceName) {
        System.out.println("[ui-test] creating shared resource: " + wizardName
                + (resourceName == null ? "" : " (" + resourceName + ")"));
        selectProjectFolder(bot, PROJECT, FOLDER);

        SWTBotShell mainShell = workbenchShell(bot);
        bot.menu(mainShell).menu("File").menu("New").menu("Other...").click();
        SWTBotShell wizard = dialogShellWithTree(bot);
        SWTBotTree tree = wizard.bot().tree(0);
        SWTBotTreeItem item = findWizardNode(tree, "TIBCO Resource", wizardName, 60000);
        item.select();
        wizard.bot().button("Next >").click();
        sleep(2000);

        if (resourceName != null) {
            setResourceName(wizard, resourceName);
        }
        SWTBotButton finish = wizard.bot().button("&Finish");
        long deadline = System.currentTimeMillis() + 30000;
        while (!finish.isEnabled() && System.currentTimeMillis() < deadline) {
            sleep(500);
        }
        assertTrue("Resource wizard Finish must be enabled for " + wizardName,
                finish.isEnabled());
        finish.click();
        sleep(6000);
    }

    /** Expands *category* and returns the first child whose text starts with *name*. */
    private SWTBotTreeItem findWizardNode(SWTBotTree tree, String category, String name,
            long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            try {
                SWTBotTreeItem parent = tree.expandNode(category);
                for (SWTBotTreeItem child : parent.getItems()) {
                    if (stripMnemonic(child.getText()).startsWith(name)) {
                        return child;
                    }
                }
            } catch (RuntimeException e) {
                // The tree is still being populated.
            }
            sleep(1000);
        }
        throw new AssertionError("Wizard node not found: " + category + " > " + name);
    }

    /** Fills the "Resource Name" field of the shared-resource wizard page. */
    private void setResourceName(SWTBotShell wizard, String name) {
        Text nameText = findAfterLabel(wizard.widget, Text.class, "Resource Name");
        if (nameText == null) {
            List<Text> texts = inUi(new UiCall<List<Text>>() {
                @Override
                public List<Text> call() {
                    List<Text> found = new ArrayList<Text>();
                    for (Control control : collectControls(wizard.widget)) {
                        if (control instanceof Text) {
                            found.add((Text) control);
                        }
                    }
                    return found;
                }
            });
            System.out.println("[ui-test] wizard text fields: " + texts.size());
            assertFalse("No text field on the resource wizard page", texts.isEmpty());
            nameText = texts.get(texts.size() - 1);
        }
        setText(nameText, name);
        sleep(500);
    }

    // --- workspace index --------------------------------------------------

    /** Locates the shared-resource file created for *namePart* under Resources. */
    private IFile findResourceFile(String namePart) {
        IProject project = ResourcesPlugin.getWorkspace().getRoot().getProject(PROJECT);
        IFile file = findFile(project.getFolder(FOLDER), namePart);
        assertNotNull("Shared-resource file not found for " + namePart, file);
        return file;
    }

    private IFile findFile(org.eclipse.core.resources.IContainer container, String namePart) {
        try {
            for (IResource member : container.members()) {
                if (member instanceof IFile && member.getName().contains(namePart)) {
                    return (IFile) member;
                }
                if (member instanceof org.eclipse.core.resources.IContainer) {
                    IFile nested = findFile((org.eclipse.core.resources.IContainer) member,
                            namePart);
                    if (nested != null) {
                        return nested;
                    }
                }
            }
        } catch (org.eclipse.core.runtime.CoreException e) {
            throw new AssertionError(e);
        }
        return null;
    }

    /**
     * Re-indexes a resource created during the Studio session. The SR index is
     * updated on working-copy save events, and a wizard-created resource is
     * not always picked up before the picker (and the viewer hyperlink, which
     * resolves the name through the same index) queries it.
     */
    private void forceIndex(IFile file) {
        try {
            Class<?> pluginClass = Class.forName("com.tibco.xpd.resources.XpdResourcesPlugin");
            Object plugin = pluginClass.getMethod("getDefault").invoke(null);
            Object workingCopy = pluginClass.getMethod("getWorkingCopy", IResource.class)
                    .invoke(plugin, file);
            Object indexer = pluginClass.getMethod("getIndexerService").invoke(plugin);
            Class<?> workingCopyClass = Class.forName("com.tibco.xpd.resources.WorkingCopy");
            Method index = indexer.getClass().getMethod("index", workingCopyClass);
            index.invoke(indexer, workingCopy);
            System.out.println("[ui-test] indexed: " + file.getFullPath());
        } catch (Exception e) {
            System.out.println("[ui-test] index refresh failed for " + file + ": " + e);
        }
    }

    // --- picker -----------------------------------------------------------

    /**
     * Selects *resourceName* in the shared-resource picker that the Browse
     * button opened and confirms with OK.
     */
    private void selectResourceInPicker(SWTWorkbenchBot bot, String resourceName) {
        SWTBotShell picker = waitForShellStartingWith(bot, "Select", 60000);
        assertNotNull("Shared-resource picker did not open for " + resourceName, picker);
        System.out.println("[ui-test] picker: " + picker.getText());
        sleep(3000);

        System.out.println("[ui-test] picker list before filter: " + listDump(picker.widget));

        SWTBotText filter = picker.bot().text(0);
        filter.setText("*" + resourceName + "*");
        int row = -1;
        Control details = null;
        long deadline = System.currentTimeMillis() + 30000;
        while (System.currentTimeMillis() < deadline) {
            row = findRow(picker.bot().table(), resourceName);
            details = findLabelLikeContaining(picker.widget, resourceName);
            if (row >= 0 || details != null) {
                break;
            }
            sleep(1000);
        }
        System.out.println("[ui-test] picker list after filter: " + listDump(picker.widget));
        assertTrue("Resource not listed in picker: " + resourceName + "; list: "
                        + listDump(picker.widget) + "; widgets: "
                        + describeWidgets(picker.widget),
                row >= 0 || details != null);
        if (row >= 0) {
            picker.bot().table().getTableItem(row).select();
        } else {
            // The filter selects the first match; the details label shows it.
            System.out.println("[ui-test] selecting first filtered match: "
                    + textOf(details));
        }
        picker.bot().button("OK").click();
        sleep(1500);
    }

    private int findRow(SWTBotTable table, String name) {
        for (int row = 0; row < table.rowCount(); row++) {
            for (int column = 0; column < table.columnCount(); column++) {
                String cell = table.cell(row, column);
                if (cell != null && cell.contains(name)) {
                    return row;
                }
            }
        }
        return -1;
    }

    /** Item counts and texts of every Table/Tree in the picker (debug output). */
    private String listDump(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder out = new StringBuilder();
                for (Control control : collectControls(root)) {
                    if (control instanceof org.eclipse.swt.widgets.Table) {
                        org.eclipse.swt.widgets.Table table =
                                (org.eclipse.swt.widgets.Table) control;
                        out.append("Table rows=").append(table.getItemCount()).append(' ');
                        for (int row = 0; row < table.getItemCount(); row++) {
                            out.append('[');
                            for (int column = 0; column < table.getColumnCount(); column++) {
                                out.append(table.getItem(row).getText(column)).append('|');
                            }
                            out.append("] ");
                        }
                    } else if (control instanceof org.eclipse.swt.widgets.Tree) {
                        org.eclipse.swt.widgets.Tree tree = (org.eclipse.swt.widgets.Tree) control;
                        out.append("Tree roots=").append(tree.getItemCount()).append(' ');
                        for (org.eclipse.swt.widgets.TreeItem item : tree.getItems()) {
                            out.append('[').append(item.getText()).append("] ");
                        }
                    }
                }
                return out.toString();
            }
        });
    }

    /** First Label/CLabel/hyperlink whose text contains *part*. */
    private Control findLabelLikeContaining(final Widget root, final String part) {
        return inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                for (Control control : collectControls(root)) {
                    String className = control.getClass().getSimpleName();
                    boolean labelLike = control instanceof Label
                            || className.endsWith("CLabel")
                            || className.endsWith("Hyperlink");
                    if (labelLike && textOf(control).contains(part)) {
                        return control;
                    }
                }
                return null;
            }
        });
    }

    private SWTBotShell waitForShellStartingWith(SWTWorkbenchBot bot, String prefix,
            long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotShell shell : bot.shells()) {
                if (shell.isVisible() && shell.getText().startsWith(prefix)) {
                    return shell;
                }
            }
            sleep(500);
        }
        return null;
    }

    // --- editors ----------------------------------------------------------

    private void closeEditorsContaining(SWTWorkbenchBot bot, String titlePart) {
        for (SWTBotEditor editor : new ArrayList<SWTBotEditor>(bot.editors())) {
            if (editor.getTitle().contains(titlePart)) {
                System.out.println("[ui-test] closing editor: " + editor.getTitle());
                editor.close();
                sleep(1000);
            }
        }
    }

    private SWTBotEditor waitForEditor(SWTWorkbenchBot bot, String titlePart,
            long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotEditor editor : bot.editors()) {
                if (editor.getTitle().contains(titlePart)) {
                    return editor;
                }
            }
            sleep(500);
        }
        return null;
    }

    // --- hyperlink --------------------------------------------------------

    /**
     * Fires the hyperlink's activate handler - the same listener a mouse click
     * invokes - with reflection because the forms widget's protected
     * {@code handleActivate(Event)} has no public equivalent.
     */
    private void activateHyperlink(final Control link) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                try {
                    Method activate = null;
                    Class<?> type = link.getClass();
                    while (type != null && activate == null) {
                        try {
                            activate = type.getDeclaredMethod("handleActivate", Event.class);
                        } catch (NoSuchMethodException e) {
                            type = type.getSuperclass();
                        }
                    }
                    assertNotNull("No handleActivate on " + link.getClass().getName(), activate);
                    activate.setAccessible(true);
                    Event event = new Event();
                    event.widget = link;
                    activate.invoke(link, event);
                } catch (Exception e) {
                    throw new AssertionError(e);
                }
                return null;
            }
        });
        sleep(1000);
    }

    // --- widget helpers ---------------------------------------------------

    private Button findFirstButton(final Widget root) {
        return inUi(new UiCall<Button>() {
            @Override
            public Button call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Button && effectivelyVisible(control)) {
                        return (Button) control;
                    }
                }
                return null;
            }
        });
    }

    private Text findFirstText(final Widget root) {
        return inUi(new UiCall<Text>() {
            @Override
            public Text call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Text && effectivelyVisible(control)) {
                        return (Text) control;
                    }
                }
                return null;
            }
        });
    }

    private void setText(final Text text, final String value) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                text.setText(value);
                text.notifyListeners(SWT.Modify, new Event());
                return null;
            }
        });
    }

    private void waitForTextValue(final Text text, final String expected, long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            String value = inUi(new UiCall<String>() {
                @Override
                public String call() {
                    return text.getText();
                }
            });
            if (value != null && value.contains(expected)) {
                return;
            }
            sleep(500);
        }
        throw new AssertionError("Text field was not set to " + expected);
    }

    private boolean enabledOf(final Control control) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return control.getEnabled();
            }
        });
    }

    private String parentChain(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder chain = new StringBuilder();
                Control current = control;
                while (current != null) {
                    chain.append(current.getClass().getSimpleName());
                    if (!current.getVisible()) {
                        chain.append("(hidden)");
                    }
                    chain.append(" <- ");
                    current = current.getParent();
                }
                return chain.toString();
            }
        });
    }

    private String describeWidgets(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder out = new StringBuilder();
                int shown = 0;
                for (Control control : collectControls(root)) {
                    String text = textOf(control).replace('\n', ' ').replace('\r', ' ');
                    String tip = control.getToolTipText() == null ? ""
                            : control.getToolTipText().replace('\n', ' ');
                    if (text.isEmpty() && tip.isEmpty()) {
                        continue;
                    }
                    if (text.length() > 60) {
                        text = text.substring(0, 60) + "...";
                    }
                    out.append(control.getClass().getSimpleName())
                            .append("(text=\"").append(text).append('"');
                    if (!tip.isEmpty()) {
                        out.append(", tooltip=\"").append(tip).append('"');
                    }
                    out.append(") ");
                    if (++shown >= 120) {
                        out.append("...");
                        break;
                    }
                }
                return out.toString();
            }
        });
    }

    // --- shell discovery --------------------------------------------------

    private Widget findShellWithLabel(SWTWorkbenchBot bot, String prefix, long timeoutMillis) {
        final Display display = bot.getDisplay();
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            for (Shell shell : shellsOf(display)) {
                if (findLabelStartingWith(shell, prefix) != null) {
                    return shell;
                }
            }
            sleep(500);
        }
        throw new AssertionError("Label not found in any shell: " + prefix);
    }

    private List<Shell> shellsOf(final Display display) {
        return inUi(new UiCall<List<Shell>>() {
            @Override
            public List<Shell> call() {
                List<Shell> shells = new ArrayList<Shell>();
                for (Shell shell : display.getShells()) {
                    shells.add(shell);
                }
                return shells;
            }
        });
    }

    private String titleOf(final Shell shell) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return shell.getText();
            }
        });
    }

    private SWTBotShell dialogShellWithTree(SWTWorkbenchBot bot) {
        long deadline = System.currentTimeMillis() + 15000;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotShell shell : bot.shells()) {
                if (shell.isVisible()
                        && !shell.getText().contains("TIBCO Business Studio")
                        && !shell.getText().contains("limbo")
                        && findInUi(shell.widget, org.eclipse.swt.widgets.Tree.class) != null) {
                    return shell;
                }
            }
            sleep(500);
        }
        throw new AssertionError("No visible wizard shell containing a tree found");
    }

    private <T extends Control> T findInUi(final Widget root, final Class<T> type) {
        return inUi(new UiCall<T>() {
            @Override
            public T call() {
                for (Control control : collectControls(root)) {
                    if (type.isInstance(control)) {
                        return type.cast(control);
                    }
                }
                return null;
            }
        });
    }
}
