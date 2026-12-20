package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.Label;
import org.eclipse.swt.widgets.Shell;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotEditor;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Verifies the inheritance example in Studio: the concrete activities show
 * the properties they inherit from the abstract {@code BaseCall} template
 * merged with their own, and the concrete {@code ApiConnection} shared
 * resource editor shows the fields inherited from {@code BaseConnection}.
 *
 * <p>FetchOrder overrides the inherited Advanced-tab Timeout to 60, while
 * SubmitOrder keeps the base default 30. Both inherit Endpoint and the
 * API Connection reference from BaseCall; Retries is each child's own
 * property (3 and 5). The API Connection property is a module-property
 * capable reference control ({@code PropertyField}: a custom combo plus an
 * add button), not a plain text box.</p>
 */
public class InheritanceUiTest extends ActivityEditorUiTest {

    public void testInheritedActivityProperties() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();

        // --- FetchOrder: inherited Endpoint/API Connection + own Retries. --
        selectInOutline(bot, "FetchOrder");
        sleep(3000);
        Widget root = activityPropertiesRoot(properties.getWidget(), "FetchOrder");
        waitForLabel(root, "API Connection", 60000);
        System.out.println("[ui-test] FetchOrder General labels: " + labelTexts(root));

        assertNotNull("Inherited API Connection label missing",
                findVisibleLabelStartingWith(root, "API Connection"));
        assertNotNull("Inherited Endpoint label missing",
                findVisibleLabelStartingWith(root, "Endpoint"));
        assertNotNull("Own Retries label missing",
                findVisibleLabelStartingWith(root, "Retries"));

        Text endpoint = findAfterLabel(root, Text.class, "Endpoint");
        assertNotNull("Endpoint text control missing", endpoint);
        assertEquals("Inherited Endpoint default", "https://example.com", textInUi(endpoint));

        Spinner retries = findAfterLabel(root, Spinner.class, "Retries");
        assertNotNull("Retries spinner missing", retries);
        assertEquals("FetchOrder own Retries default", 3, spinnerValue(retries));

        // The API Connection row is a PropertyField: the module-property
        // capable reference control (custom combo + add button), unlike the
        // plain Endpoint text box.
        Control apiConnection = findAfterLabel(root, Control.class, "API Connection");
        assertNotNull("API Connection reference control missing", apiConnection);
        String apiClass = apiConnection.getClass().getName();
        assertTrue("API Connection must extend PropertyField, was " + apiClass,
                hasSuperclassNamed(apiConnection, "PropertyField"));
        Control combo = findDescendantByClassName(apiConnection, "CustomComboField");
        assertNotNull("API Connection module-property combo missing in " + apiClass,
                combo);
        assertNotNull("API Connection combo arrow/add button missing",
                findButtonDescendant(apiConnection));

        // --- FetchOrder Advanced tab: overridden Timeout default 60. -------
        selectTab(root, "Advanced");
        root = activityPropertiesRoot(properties.getWidget(), "FetchOrder");
        waitForLabel(root, "Timeout", 60000);
        System.out.println("[ui-test] FetchOrder Advanced labels: " + labelTexts(root));
        Spinner timeout = findAfterLabel(root, Spinner.class, "Timeout (seconds)");
        assertNotNull("FetchOrder Timeout spinner missing", timeout);
        assertEquals("FetchOrder overrides inherited Timeout", 60, spinnerValue(timeout));

        // --- SubmitOrder: own Retries 5, inherited Timeout unchanged 30. ---
        selectInOutline(bot, "SubmitOrder");
        sleep(3000);
        root = activityPropertiesRoot(properties.getWidget(), "SubmitOrder");
        selectTab(root, "General");
        root = activityPropertiesRoot(properties.getWidget(), "SubmitOrder");
        waitForLabel(root, "Retries", 60000);
        System.out.println("[ui-test] SubmitOrder General labels: " + labelTexts(root));

        assertNotNull("Inherited API Connection label missing on SubmitOrder",
                findVisibleLabelStartingWith(root, "API Connection"));
        assertNotNull("Inherited Endpoint label missing on SubmitOrder",
                findVisibleLabelStartingWith(root, "Endpoint"));
        Spinner submitRetries = findAfterLabel(root, Spinner.class, "Retries");
        assertNotNull("SubmitOrder Retries spinner missing", submitRetries);
        assertEquals("SubmitOrder own Retries default", 5, spinnerValue(submitRetries));

        selectTab(root, "Advanced");
        root = activityPropertiesRoot(properties.getWidget(), "SubmitOrder");
        waitForLabel(root, "Timeout", 60000);
        System.out.println("[ui-test] SubmitOrder Advanced labels: " + labelTexts(root));
        Spinner submitTimeout = findAfterLabel(root, Spinner.class, "Timeout (seconds)");
        assertNotNull("SubmitOrder Timeout spinner missing", submitTimeout);
        assertEquals("SubmitOrder inherits base Timeout", 30, spinnerValue(submitTimeout));
    }

    public void testApiConnectionSharedResourceEditor() {
        SWTWorkbenchBot bot = bot();
        createApiConnection(bot);
        findApiConnectionEditor(bot);
        Widget root = findShellWithLabel(bot, "Host", 60000);
        System.out.println("[ui-test] API Connection editor shell: "
                + titleOf((Shell) root));
        System.out.println("[ui-test] API Connection labels: " + labelTexts(root));

        // Inherited from BaseConnection.
        Text host = findAfterLabel(root, Text.class, "Host");
        assertNotNull("Inherited Host control missing", host);
        assertEquals("Inherited Host default", "localhost", textInUi(host));

        Spinner timeout = findAfterLabel(root, Spinner.class, "Timeout (ms)");
        assertNotNull("Inherited Timeout (ms) spinner missing", timeout);
        assertEquals("Inherited Timeout (ms) default", 30000, spinnerValue(timeout));

        // Port overridden by ApiConnection (base default is 8080).
        Spinner port = findAfterLabel(root, Spinner.class, "Port");
        assertNotNull("Port spinner missing", port);
        assertEquals("Overridden Port default", 8443, spinnerValue(port));

        // ApiConnection's own password field.
        Control apiKeyRow = findAfterLabel(root, Control.class, "API Key");
        assertNotNull("API Key row missing", apiKeyRow);
        Text apiKey = findPasswordText(apiKeyRow);
        assertNotNull("API Key password text missing in " + describeControls(apiKeyRow),
                apiKey);
        char echo = echoCharOf(apiKey);
        int style = styleOf(apiKey);
        System.out.println("[ui-test] API Key text: echo=" + (int) echo
                + " style=0x" + Integer.toHexString(style));
        assertTrue("API Key must be masked (echo=" + (int) echo
                        + ", style=0x" + Integer.toHexString(style) + ")",
                echo != 0 || (style & org.eclipse.swt.SWT.PASSWORD) != 0);
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root, "inheritance-sr-editor.png");
        }
    }

    // --- shared resource creation ---------------------------------------

    private void createApiConnection(SWTWorkbenchBot bot) {
        // Seed the wizard from the module's Resources folder. The workspace
        // also holds InheritToolsDemo.application, which shares the prefix,
        // so match the module project exactly (a decoration may follow).
        selectResourcesFolder(bot);

        SWTBotShell mainShell = workbenchShell(bot);
        bot.menu(mainShell).menu("File").menu("New").menu("Other...").click();
        SWTBotShell wizard = dialogShellWithTree(bot);
        SWTBotTree tree = wizard.bot().tree(0);
        SWTBotTreeItem item = null;
        long deadline = System.currentTimeMillis() + 60000;
        while (item == null && System.currentTimeMillis() < deadline) {
            try {
                item = tree.expandNode("TIBCO Resource", "API Connection");
            } catch (RuntimeException e) {
                sleep(1000);
            }
        }
        assertNotNull("API Connection wizard not found", item);
        item.select();
        wizard.bot().button("Next >").click();
        assertTrue("Resource wizard Finish must be enabled",
                wizard.bot().button("&Finish").isEnabled());
        wizard.bot().button("&Finish").click();
        sleep(5000);
    }

    private void selectResourcesFolder(SWTWorkbenchBot bot) {
        SWTBotView view = bot.viewById("org.eclipse.ui.navigator.ProjectExplorer");
        view.show();
        SWTBotTree tree = view.bot().tree();
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotTreeItem project : tree.getAllItems()) {
                String text = project.getText();
                if (!text.startsWith("InheritToolsDemo")
                        || text.startsWith("InheritToolsDemo.")) {
                    continue;
                }
                project.expand();
                for (SWTBotTreeItem child : project.getItems()) {
                    if (child.getText().startsWith("Resources")) {
                        child.select();
                        return;
                    }
                }
            }
            sleep(500);
        }
        throw new AssertionError("InheritToolsDemo/Resources not found in Project Explorer");
    }

    private void findApiConnectionEditor(SWTWorkbenchBot bot) {
        try {
            bot.viewById("org.eclipse.ui.internal.introview").close();
        } catch (RuntimeException e) {
            // No welcome view in this workspace.
        }
        long deadline = System.currentTimeMillis() + 30000;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotEditor editor : bot.editors()) {
                String title = editor.getTitle();
                if (title == null) {
                    continue;
                }
                title = title.toLowerCase();
                if (title.contains("apiconnection") || title.contains("api connection")) {
                    System.out.println("[ui-test] editor: " + editor.getTitle());
                    editor.show();
                    return;
                }
            }
            sleep(500);
        }
        throw new AssertionError("ApiConnection editor did not open");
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

    // --- property tab selection -----------------------------------------

    /**
     * Selects a tabbed-properties tab by label prefix. The tab strip is the
     * internal {@code TabbedPropertyList} (a painted composite without child
     * widgets per tab), so its protected {@code select(int)} is invoked for
     * the matching {@code ITabItem}.
     */
    private void selectTab(final Widget root, final String label) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            Boolean selected = inUi(new UiCall<Boolean>() {
                @Override
                public Boolean call() {
                    for (Control control : collectControls(root)) {
                        if (!effectivelyVisible(control)
                                || !control.getClass().getName()
                                        .endsWith("TabbedPropertyList")) {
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
                                Object tab = item;
                                try {
                                    tab = item.getClass().getMethod("getTabItem")
                                            .invoke(item);
                                } catch (NoSuchMethodException ignored) {
                                    // Already an ITabItem.
                                }
                                Object text = tab.getClass().getMethod("getText")
                                        .invoke(tab);
                                if (text != null && stripMnemonic(text.toString())
                                        .startsWith(label)) {
                                    select.invoke(control, i);
                                    return Boolean.TRUE;
                                }
                            }
                        } catch (Exception e) {
                            throw new RuntimeException(e);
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
                + "; labels: " + labelTexts(root));
    }

    // --- widget discovery -----------------------------------------------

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

    private Control findDescendantByClassName(final Widget root, final String simpleName) {
        return inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                for (Control control : collectControls(root)) {
                    if (control.getClass().getSimpleName().equals(simpleName)) {
                        return control;
                    }
                }
                return null;
            }
        });
    }

    /** Whether the control's class or one of its superclasses has this simple name. */
    private boolean hasSuperclassNamed(Control control, String simpleName) {
        for (Class<?> type = control.getClass(); type != null; type = type.getSuperclass()) {
            if (type.getSimpleName().equals(simpleName)) {
                return true;
            }
        }
        return false;
    }

    private Button findButtonDescendant(final Widget root) {
        return inUi(new UiCall<Button>() {
            @Override
            public Button call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Button) {
                        return (Button) control;
                    }
                }
                return null;
            }
        });
    }

    /** The inner Text of the first BW PasswordField under *root*. */
    private Text findPasswordText(final Widget root) {
        return inUi(new UiCall<Text>() {
            @Override
            public Text call() {
                for (Control control : collectControls(root)) {
                    if (!hasSuperclassNamed(control, "PasswordField")) {
                        continue;
                    }
                    try {
                        Object text = control.getClass().getMethod("getPasswordText")
                                .invoke(control);
                        if (text instanceof Text) {
                            return (Text) text;
                        }
                    } catch (Exception e) {
                        throw new RuntimeException(e);
                    }
                }
                return null;
            }
        });
    }

    private String describeControls(final Widget root) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                StringBuilder out = new StringBuilder();
                for (Control control : collectControls(root)) {
                    out.append(control.getClass().getSimpleName());
                    String text = textOf(control);
                    if (!text.isEmpty()) {
                        out.append("(\"").append(text).append("\")");
                    }
                    if (control instanceof Text) {
                        Text field = (Text) control;
                        out.append("[echo=").append((int) field.getEchoChar())
                                .append(",style=0x")
                                .append(Integer.toHexString(field.getStyle())).append(']');
                    }
                    out.append(' ');
                }
                return out.toString();
            }
        });
    }

    // --- widget value helpers -------------------------------------------

    private String textInUi(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return textOf(control);
            }
        });
    }

    private int spinnerValue(final Spinner spinner) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return spinner.getSelection();
            }
        });
    }

    private char echoCharOf(final Text text) {
        return inUi(new UiCall<Character>() {
            @Override
            public Character call() {
                return text.getEchoChar();
            }
        });
    }

    private int styleOf(final Control control) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return control.getStyle();
            }
        });
    }
}
