package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.custom.CCombo;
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
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotEditor;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotCCombo;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotCheckBox;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotText;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;
import org.eclipse.ui.PlatformUI;

/**
 * Verifies the ShowcaseClient shared-resource editor renders and behaves as
 * the descriptor declares: every section, control, conditional rule, value
 * map and the test-connection button.
 */
public class ShowcaseClientUiTest extends AbstractUiTest {

    public void testSharedResourceEditorRendersDescriptorFields() {
        SWTWorkbenchBot bot = bot();
        createSharedResource(bot);
        findShowcaseEditor(bot);
        Widget root = findShellWithLabel(bot, "Scheme", 60000);
        System.out.println("[ui-test] editor shell: " + titleOf((Shell) root));

        // --- Connection section -------------------------------------------
        assertNotNull("Scheme label missing", findLabelStartingWith(root, "Scheme"));
        CCombo scheme = findAfterLabel(root, CCombo.class, "Scheme");
        assertNotNull("Scheme combo missing", scheme);
        assertEquals("Scheme items", "[HTTP, HTTPS]", itemsOf(scheme));
        assertEquals("Scheme default", "HTTPS", selectionOf(scheme));

        Text endpoint = waitForTextAfterLabel(root, "Endpoint", "https://api.example.com", 30000);
        assertEquals("Endpoint placeholder", "https://api.example.com", messageOf(endpoint));

        setTextWithModify(endpoint, "bad");
        assertEquals("Endpoint validation tooltip", "Endpoint must start with http:// or https://",
                tooltipOf(endpoint));
        setTextWithModify(endpoint, "https://api.example.com");
        assertEquals("Endpoint tooltip cleared", "", tooltipOf(endpoint));

        Spinner port = findAfterLabel(root, Spinner.class, "Port");
        assertNotNull("Port spinner missing", port);
        assertEquals("Port default", 443, selectionOf(port));
        assertEquals("Port minimum", 1, minOf(port));
        assertEquals("Port maximum", 65535, maxOf(port));

        new SWTBotCCombo(scheme).setSelection("HTTP");
        assertEquals("Port follows scheme HTTP", 8080, selectionOf(port));
        new SWTBotCCombo(scheme).setSelection("HTTPS");
        assertEquals("Port follows scheme HTTPS", 443, selectionOf(port));

        Text region = waitForTextAfterLabel(root, "Region", "us-east-1", 30000);
        assertFalse("Region must be read-only", enabledOf(region));

        CCombo mode = waitForComboAfterLabel(root, "Mode", "NONE", 30000);
        assertEquals("Mode items", "[NONE, TOKEN]", itemsOf(mode));

        // Declared priority order in the Connection section (palette.yaml):
        // Scheme 100, Endpoint 90, Port 80, Region 70, Mode 60, Token 50,
        // Manual Hint 45, Default Headers 40, Notes 30, Retries 20,
        // Certificate File 10. Token and Manual Hint are hidden in NONE mode.
        assertVerticalOrder(root, "Scheme", "Endpoint", "Port", "Region", "Mode",
                "Default Headers", "Notes", "Retries", "Certificate File");

        // Conditional rules in NONE mode.
        assertNull("Token must be hidden in NONE mode", findAfterLabel(root, Text.class, "Token"));
        assertNull("Manual Hint must be hidden in NONE mode",
                findAfterLabel(root, Text.class, "Manual Hint"));
        Text notes = findAfterLabel(root, Text.class, "Notes");
        assertNotNull("Notes text missing", notes);
        assertFalse("Notes must be disabled in NONE mode", enabledOf(notes));

        new SWTBotCCombo(mode).setSelection("TOKEN");
        Text token = findAfterLabel(root, Text.class, "Token");
        assertNotNull("Token must be visible in TOKEN mode", token);
        assertTrue("Token must be enabled in TOKEN mode", enabledOf(token));
        java.util.List<String> tokenLabels = labelTextsStartingWith(root, "Token");
        assertTrue("Token label must show required marker; labels: " + tokenLabels,
                tokenLabels.stream().anyMatch(t -> t.startsWith("Token *")));
        assertNotNull("Manual Hint must be visible in TOKEN mode",
                findAfterLabel(root, Text.class, "Manual Hint"));
        assertTrue("Notes must be enabled in TOKEN mode", enabledOf(notes));

        // The newly visible fields keep their declared priority slots:
        // Mode 60 > Token 50 > Manual Hint 45 > Default Headers 40.
        assertVerticalOrder(root, "Mode", "Token", "Manual Hint", "Default Headers");

        Table headers = findTable(root, "Name", "Value");
        assertNotNull("Default Headers table missing", headers);
        int headerRows = rowCountOf(headers);
        Button headersAdd = findButton(root, "+");
        assertNotNull("Headers add button missing", headersAdd);
        click(headersAdd);
        assertEquals("Headers add appends a row", headerRows + 1, rowCountOf(headers));

        Spinner retries = waitForSpinnerAfterLabel(root, "Retries", 3, 30000);

        Text certificate = findAfterLabel(root, Text.class, "Certificate File");
        assertNotNull("Certificate text missing", certificate);
        assertNotNull("Certificate browse button missing", findButton(root, "Browse..."));

        assertNull("Hidden Legacy Host must not render", findLabelStartingWith(root, "Legacy Host"));
        assertNotNull("Tenant text missing", findAfterLabel(root, Text.class, "Tenant"));

        // --- TLS section ---------------------------------------------------
        Button useTls = findAfterLabel(root, Button.class, "Use TLS");
        assertNotNull("Use TLS checkbox missing", useTls);
        assertTrue("Use TLS default", selectionOf(useTls));
        Control sslClient = findByText(root, "SSL Client");
        assertNotNull("SSL Client link missing", sslClient);
        assertTrue("SSL Client visible while TLS is on", visibleOf(sslClient));
        assertNotNull("Identity Provider link missing", findByText(root, "Identity Provider"));

        new SWTBotCheckBox(useTls).click();
        assertFalse("Use TLS must be unchecked after click", selectionOf(useTls));
        assertFalse("SSL Client hidden when TLS is off (parent chain: "
                        + parentChain(sslClient) + ")",
                visibleOf(sslClient));
        new SWTBotCheckBox(useTls).click();

        // --- Diagnostics section ------------------------------------------
        Text debugLevel = waitForTextAfterLabel(root, "Debug Level", "INFO", 30000);
        assertNotNull("Trace File text missing", findAfterLabel(root, Text.class, "Trace File"));

        // --- Advanced section ---------------------------------------------
        Control auditTrail = findSection(root, "Audit Trail");
        assertNotNull("Audit Trail group missing", auditTrail);
        assertFalse("Audit Trail must start collapsed", isExpanded(auditTrail));
        setExpanded(auditTrail, true);
        assertNotNull("Audit Path text missing", findAfterLabel(root, Text.class, "Audit Path"));
        assertNotNull("Audit User text missing", findAfterLabel(root, Text.class, "Audit User"));

        Table tags = findTable(root, "Tag", "Enabled");
        assertNotNull("Tags table missing", tags);
        int tagRows = rowCountOf(tags);
        Button tagsAdd = findButton(root, "Add");
        assertNotNull("Tags Add button missing", tagsAdd);
        click(tagsAdd);
        assertEquals("Tags Add appends a row", tagRows + 1, rowCountOf(tags));

        // --- Test Connection section --------------------------------------
        Button testConnection = findButton(root, "Test Connection");
        assertNotNull("Test Connection button missing", testConnection);
        click(testConnection);
        Label result = findLabelAfterButton(root, "Test Connection");
        assertNotNull("Test Connection result label missing", result);
        waitForText(result, "Endpoint configuration is valid", 15000);
        assertTrue("Test Connection result: " + textOf(result),
                textOf(result).startsWith("OK: Endpoint configuration is valid: api.example.com:443"));
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root, "ui-showcase-sr-editor.png");
        }
    }

    // --- navigation -------------------------------------------------------

    private void createSharedResource(SWTWorkbenchBot bot) {
        // Seed the wizard from the project's Resources folder.
        selectProjectFolder(bot, "UIShowcaseDemo", "Resources");

        SWTBotShell mainShell = workbenchShell(bot);
        bot.menu(mainShell).menu("File").menu("New").menu("Other...").click();
        SWTBotShell wizard = dialogShellWithTree(bot);
        SWTBotTree tree = wizard.bot().tree(0);
        SWTBotTreeItem item = null;
        long deadline = System.currentTimeMillis() + 60000;
        while (item == null && System.currentTimeMillis() < deadline) {
            try {
                item = tree.expandNode("TIBCO Resource", "UI Showcase Client");
            } catch (RuntimeException e) {
                sleep(1000);
            }
        }
        assertNotNull("UI Showcase Client wizard not found", item);
        item.select();
        wizard.bot().button("Next >").click();
        assertTrue("Resource wizard Finish must be enabled",
                wizard.bot().button("&Finish").isEnabled());
        wizard.bot().button("&Finish").click();
        sleep(5000);
    }

    private void findShowcaseEditor(SWTWorkbenchBot bot) {
        try {
            bot.viewById("org.eclipse.ui.internal.introview").close();
        } catch (RuntimeException e) {
            // No welcome view in this workspace.
        }
        long deadline = System.currentTimeMillis() + 30000;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotEditor editor : bot.editors()) {
                if (editor.getTitle().toLowerCase().contains("showcase")) {
                    System.out.println("[ui-test] editor: " + editor.getTitle());
                    editor.show();
                    return;
                }
            }
            sleep(500);
        }
        throw new AssertionError("ShowcaseClient editor did not open");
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

    /** Runs a widget query on the UI thread and returns its result. */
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

    private java.util.List<String> labelTextsStartingWith(final Widget root, final String prefix) {
        return inUi(new UiCall<java.util.List<String>>() {
            @Override
            public java.util.List<String> call() {
                java.util.List<String> texts = new java.util.ArrayList<String>();
                for (Control control : collectControls(root)) {
                    if (control instanceof Label) {
                        String text = stripMnemonic(((Label) control).getText());
                        if (text.startsWith(prefix)) {
                            texts.add(text);
                        }
                    }
                }
                return texts;
            }
        });
    }

    private Control findByText(final Widget root, final String text) {
        return inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                for (Control control : collectControls(root)) {
                    if (text.equals(stripMnemonic(textViaReflection(control)))) {
                        return control;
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
                    if (control instanceof Button && text.equals(textViaReflection(control))) {
                        return (Button) control;
                    }
                }
                return null;
            }
        });
    }

    private Control findSection(final Widget root, final String title) {
        return inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                for (Control control : collectControls(root)) {
                    if (control.getClass().getName().equals("org.eclipse.ui.forms.widgets.Section")
                            && title.equals(textViaReflection(control))) {
                        return control;
                    }
                }
                return null;
            }
        });
    }

    private Label findLabelAfterButton(final Widget root, final String buttonText) {
        return inUi(new UiCall<Label>() {
            @Override
            public Label call() {
                boolean seen = false;
                for (Control control : collectControls(root)) {
                    if (control instanceof Button
                            && buttonText.equals(stripMnemonic(textViaReflection(control)))) {
                        seen = true;
                    } else if (seen && control instanceof Label) {
                        return (Label) control;
                    }
                }
                return null;
            }
        });
    }

    /**
     * Asserts the visible labels starting with the given prefixes are laid out
     * in the same order (top-to-bottom, left-to-right within a row). Positions
     * are read on the UI thread as display coordinates, so the assertion is
     * independent of the surrounding layout's nesting.
     */
    private void assertVerticalOrder(final Widget root, final String... labelPrefixes) {
        final java.util.Map<String, int[]> positions =
                inUi(new UiCall<java.util.Map<String, int[]>>() {
            @Override
            public java.util.Map<String, int[]> call() {
                java.util.Map<String, int[]> found =
                        new java.util.LinkedHashMap<String, int[]>();
                // Scope to the Connection section (the parent of the first
                // label) so same-named labels elsewhere cannot match.
                Composite scope = null;
                for (Control control : collectControls(root)) {
                    if (control instanceof Label
                            && stripMnemonic(((Label) control).getText())
                                    .startsWith(labelPrefixes[0])
                            && effectivelyVisible(control)) {
                        scope = control.getParent();
                        break;
                    }
                }
                if (scope == null) {
                    return found;
                }
                for (String prefix : labelPrefixes) {
                    for (Control control : collectControls(scope)) {
                        if (control instanceof Label
                                && stripMnemonic(((Label) control).getText())
                                        .startsWith(prefix)
                                && effectivelyVisible(control)) {
                            org.eclipse.swt.graphics.Rectangle bounds = control.getBounds();
                            org.eclipse.swt.graphics.Point where = control.toDisplay(0, 0);
                            found.put(prefix, new int[] {
                                    where.x + bounds.width / 2,
                                    where.y + bounds.height / 2 });
                            break;
                        }
                    }
                }
                return found;
            }
        });

        StringBuilder observed = new StringBuilder();
        for (String prefix : labelPrefixes) {
            int[] at = positions.get(prefix);
            observed.append('\n').append(prefix).append(": ")
                    .append(at == null ? "<not visible>"
                            : "x=" + at[0] + " y=" + at[1]);
        }
        System.out.println("[ui-test] priority order positions:" + observed);

        for (int i = 0; i + 1 < labelPrefixes.length; i++) {
            String upper = labelPrefixes[i];
            String lower = labelPrefixes[i + 1];
            int[] a = positions.get(upper);
            int[] b = positions.get(lower);
            assertNotNull("Priority-ordered label not visible: " + upper
                    + " (expected above " + lower + ")" + observed, a);
            assertNotNull("Priority-ordered label not visible: " + lower
                    + " (expected below " + upper + ")" + observed, b);
            boolean inOrder = a[1] < b[1] || (a[1] == b[1] && a[0] < b[0]);
            assertTrue("Expected \"" + upper + "\" before \"" + lower
                    + "\" by declared priority, but rendered positions are"
                    + observed, inOrder);
        }
    }

    private Widget findShellWithLabel(SWTWorkbenchBot bot, String prefix, long timeoutMillis) {
        final Display display = bot.getDisplay();
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            List<Shell> shells = shellsOf(display);
            for (Shell shell : shells) {
                if (findLabelStartingWith(shell, prefix) != null) {
                    return shell;
                }
            }
            sleep(500);
        }
        StringBuilder report = new StringBuilder();
        for (Shell shell : shellsOf(display)) {
            report.append("\nSHELL \"").append(titleOf(shell)).append("\" ")
                    .append(collectControls(shell).size()).append(" controls\n");
            int shown = 0;
            for (Control control : collectControls(shell)) {
                String text = textViaReflection(control).replace('\n', ' ').replace('\r', ' ');
                if (text.isEmpty()) {
                    continue;
                }
                if (text.length() > 80) {
                    text = text.substring(0, 80) + "...";
                }
                report.append("  ").append(control.getClass().getSimpleName())
                        .append(" \"").append(text).append("\"\n");
                if (++shown >= 150) {
                    report.append("  ...\n");
                    break;
                }
            }
        }
        throw new AssertionError("Label not found in any shell: " + prefix + "; shells: " + report);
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

    // --- widget property helpers -----------------------------------------

    private String textOf(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return textViaReflection(control);
            }
        });
    }

    private String textViaReflection(Control control) {
        try {
            Method getText = control.getClass().getMethod("getText");
            Object value = getText.invoke(control);
            return value == null ? "" : value.toString();
        } catch (Exception e) {
            return "";
        }
    }

    private void setTextWithModify(final Text text, final String value) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                text.setText(value);
                text.notifyListeners(org.eclipse.swt.SWT.Modify,
                        new org.eclipse.swt.widgets.Event());
                return null;
            }
        });
    }

    private String messageOf(final Text text) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return text.getMessage();
            }
        });
    }

    private String tooltipOf(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return control.getToolTipText() == null ? "" : control.getToolTipText();
            }
        });
    }

    private boolean enabledOf(final Control control) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return control.getEnabled();
            }
        });
    }

    private boolean visibleOf(final Control control) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return effectivelyVisible(control);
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

    private boolean effectivelyVisible(Control control) {
        Control current = control;
        while (current != null && !(current instanceof Shell)) {
            if (!current.getVisible()) {
                return false;
            }
            current = current.getParent();
        }
        return true;
    }

    private String itemsOf(final CCombo combo) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return java.util.Arrays.toString(combo.getItems());
            }
        });
    }

    private String selectionOf(final CCombo combo) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return combo.getText();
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

    private int selectionOf(final Spinner spinner) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return spinner.getSelection();
            }
        });
    }

    private int minOf(final Spinner spinner) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return spinner.getMinimum();
            }
        });
    }

    private int maxOf(final Spinner spinner) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return spinner.getMaximum();
            }
        });
    }

    private int rowCountOf(final Table table) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return table.getItemCount();
            }
        });
    }

    private void click(final Button button) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                button.notifyListeners(org.eclipse.swt.SWT.Selection,
                        new org.eclipse.swt.widgets.Event());
                return null;
            }
        });
    }

    private boolean isExpanded(final Control section) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                try {
                    return (Boolean) section.getClass().getMethod("isExpanded").invoke(section);
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
            }
        });
    }

    private void setExpanded(final Control section, final boolean expanded) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                try {
                    section.getClass().getMethod("setExpanded", boolean.class)
                            .invoke(section, expanded);
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
                return null;
            }
        });
    }

    private Text waitForTextAfterLabel(final Widget root, final String labelPrefix,
            final String expected, long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        Text candidate = null;
        while (System.currentTimeMillis() < deadline) {
            candidate = findAfterLabel(root, Text.class, labelPrefix);
            if (candidate != null && expected.equals(textOf(candidate))) {
                return candidate;
            }
            sleep(250);
        }
        throw new AssertionError("Text after label \"" + labelPrefix + "\" not set to "
                + expected + " (was " + (candidate == null ? "<no widget>" : textOf(candidate)) + ")");
    }

    private CCombo waitForComboAfterLabel(final Widget root, final String labelPrefix,
            final String expected, long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        CCombo candidate = null;
        while (System.currentTimeMillis() < deadline) {
            candidate = findAfterLabel(root, CCombo.class, labelPrefix);
            if (candidate != null && expected.equals(selectionOf(candidate))) {
                return candidate;
            }
            sleep(250);
        }
        throw new AssertionError("Combo after label \"" + labelPrefix + "\" not selected as "
                + expected + " (was " + (candidate == null ? "<no widget>" : selectionOf(candidate)) + ")");
    }

    private Spinner waitForSpinnerAfterLabel(final Widget root, final String labelPrefix,
            final int expected, long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        Spinner candidate = null;
        while (System.currentTimeMillis() < deadline) {
            candidate = findAfterLabel(root, Spinner.class, labelPrefix);
            if (candidate != null && expected == selectionOf(candidate)) {
                return candidate;
            }
            sleep(250);
        }
        throw new AssertionError("Spinner after label \"" + labelPrefix + "\" not set to "
                + expected + " (was " + (candidate == null ? "<no widget>" : String.valueOf(selectionOf(candidate))) + ")");
    }

    private void waitForText(final Label label, final String expectedPart, long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            if (textOf(label).contains(expectedPart)) {
                return;
            }
            sleep(250);
        }
    }

    private String stripMnemonic(String text) {
        return text == null ? "" : text.replace("&", "").trim();
    }
}
