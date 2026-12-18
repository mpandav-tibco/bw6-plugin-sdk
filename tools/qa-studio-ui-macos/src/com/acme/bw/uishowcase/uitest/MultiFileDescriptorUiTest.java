package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.custom.CCombo;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Combo;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotEditor;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotCCombo;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Verifies the multifile-descriptor example in Studio. The FileSplit palette is
 * assembled from {@code ref:} fragments: HTTPConnection from
 * sharedresources/http-connection.yaml, OAuth2Client borrowed from the sr-packs
 * example, CallApi from a plain activity fragment and PollEvents from one
 * wrapped in an {@code activity:} key. The editors must render exactly the
 * labels, sections and defaults declared in those fragments.
 */
public class MultiFileDescriptorUiTest extends ActivityEditorUiTest {

    private static final String PROJECT = "FileSplitDemo";

    public void testFragmentsRenderInStudio() {
        SWTWorkbenchBot bot = bot();

        // --- HTTPConnection shared-resource editor -----------------------
        createSharedResource(bot, "HTTP Connection");
        Widget httpRoot = editorRoot(bot, "HTTPConnection");
        waitForLabel(httpRoot, "Host", 60000);
        System.out.println("[ui-test] HTTPConnection labels: " + labelTexts(httpRoot));

        assertNotNull("Connection section header missing",
                findByText(httpRoot, "Connection"));
        assertNotNull("Advanced section header missing",
                findByText(httpRoot, "Advanced"));

        Text host = findAfterLabel(httpRoot, Text.class, "Host");
        assertNotNull("HTTPConnection Host text missing", host);
        assertEquals("HTTPConnection Host default", "localhost", textInUi(host));

        Spinner port = findAfterLabel(httpRoot, Spinner.class, "Port");
        assertNotNull("HTTPConnection Port spinner missing", port);
        assertEquals("HTTPConnection Port default", 8080, spinnerValueOf(port));

        Text basePath = findAfterLabel(httpRoot, Text.class, "Base Path");
        assertNotNull("HTTPConnection Base Path text missing", basePath);
        assertEquals("HTTPConnection Base Path default", "/", textInUi(basePath));

        Button useTls = findAfterLabel(httpRoot, Button.class, "Use TLS");
        assertNotNull("HTTPConnection Use TLS checkbox missing", useTls);
        assertFalse("HTTPConnection Use TLS default", selectionOf(useTls));

        Spinner timeout = findAfterLabel(httpRoot, Spinner.class, "Timeout (ms)");
        assertNotNull("HTTPConnection Timeout (ms) spinner missing", timeout);
        assertEquals("HTTPConnection Timeout (ms) default", 30000,
                spinnerValueOf(timeout));
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) httpRoot,
                    "multifile-descriptor-sr-editor.png");
        }

        // --- OAuth2Client shared-resource editor (borrowed fragment) ------
        createSharedResource(bot, "OAuth2 Client");
        Widget oauthRoot = editorRoot(bot, "OAuth2Client");
        waitForLabel(oauthRoot, "Token URL", 60000);
        System.out.println("[ui-test] OAuth2Client labels: " + labelTexts(oauthRoot));

        assertNotNull("OAuth2Client Token URL text missing",
                findAfterLabel(oauthRoot, Text.class, "Token URL"));
        assertNotNull("OAuth2Client Client ID text missing",
                findAfterLabel(oauthRoot, Text.class, "Client ID"));
        assertNotNull("OAuth2Client Client Secret text missing",
                findAfterLabel(oauthRoot, Text.class, "Client Secret"));
        assertNotNull("OAuth2Client Scope text missing",
                findAfterLabel(oauthRoot, Text.class, "Scope"));

        CCombo grantType = findAfterLabel(oauthRoot, CCombo.class, "Grant Type");
        assertNotNull("OAuth2Client Grant Type combo missing", grantType);
        assertEquals("OAuth2Client Grant Type items",
                "[client_credentials, password, refresh_token]", itemsOf(grantType));
        assertEquals("OAuth2Client Grant Type default", "client_credentials",
                selectionOf(grantType));

        // --- CallApi activity editor (plain fragment) ---------------------
        openProcessEditor(bot);
        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");

        selectInOutline(bot, "CallApi");
        sleep(3000);
        properties.show();
        Widget callRoot = activityPropertiesRoot(properties.getWidget(), "CallApi");
        waitForLabel(callRoot, "HTTP Connection", 60000);
        System.out.println("[ui-test] CallApi labels: " + labelTexts(callRoot));

        assertNotNull("CallApi HTTP Connection label missing",
                findLabelStartingWith(callRoot, "HTTP Connection"));
        assertNotNull("CallApi HTTP Connection control missing",
                findAnyAfterLabel(callRoot, "HTTP Connection",
                        Text.class, CCombo.class, Button.class));

        Text path = findAfterLabel(callRoot, Text.class, "Path");
        assertNotNull("CallApi Path text missing", path);
        assertEquals("CallApi Path default", "/orders", textInUi(path));

        CCombo method = findAfterLabel(callRoot, CCombo.class, "Method");
        assertNotNull("CallApi Method combo missing", method);
        assertEquals("CallApi Method items", "[GET, POST, PUT, DELETE]", itemsOf(method));
        assertEquals("CallApi Method default", "GET", selectionOf(method));

        // --- PollEvents activity editor (wrapped fragment, starter) ------
        selectInOutline(bot, "PollEvents");
        sleep(3000);
        properties.show();
        Widget pollRoot = activityPropertiesRoot(properties.getWidget(), "PollEvents");
        waitForLabel(pollRoot, "OAuth2 Client", 60000);
        System.out.println("[ui-test] PollEvents labels: " + labelTexts(pollRoot));

        assertNotNull("PollEvents OAuth2 Client label missing",
                findLabelStartingWith(pollRoot, "OAuth2 Client"));
        assertNotNull("PollEvents OAuth2 Client control missing",
                findAnyAfterLabel(pollRoot, "OAuth2 Client",
                        Text.class, CCombo.class, Button.class));

        // intervalSec declares tab: advanced, so it is on the Advanced tab,
        // not General.
        selectTab(pollRoot, "Advanced");
        pollRoot = activityPropertiesRoot(properties.getWidget(), "PollEvents");
        waitForLabel(pollRoot, "Poll Interval (s)", 60000);
        System.out.println("[ui-test] PollEvents Advanced labels: "
                + labelTexts(pollRoot));
        Spinner interval = findAfterLabel(pollRoot, Spinner.class,
                "Poll Interval (s)");
        assertNotNull("PollEvents Poll Interval (s) spinner missing", interval);
        assertEquals("PollEvents Poll Interval (s) default", 30,
                spinnerValueOf(interval));
    }

    // --- navigation -------------------------------------------------------

    /** Creates a shared resource of *wizardName* in the demo project. */
    private void createSharedResource(SWTWorkbenchBot bot, String wizardName) {
        selectProjectFolder(bot, PROJECT, "Resources");

        SWTBotShell mainShell = workbenchShell(bot);
        bot.menu(mainShell).menu("File").menu("New").menu("Other...").click();
        SWTBotShell wizard = dialogShellWithTree(bot);
        SWTBotTree tree = wizard.bot().tree(0);
        SWTBotTreeItem item = null;
        long deadline = System.currentTimeMillis() + 60000;
        while (item == null && System.currentTimeMillis() < deadline) {
            try {
                item = tree.expandNode("TIBCO Resource", wizardName);
            } catch (RuntimeException e) {
                sleep(1000);
            }
        }
        assertNotNull(wizardName + " wizard not found", item);
        item.select();
        wizard.bot().button("Next >").click();
        assertTrue(wizardName + " wizard Finish must be enabled",
                wizard.bot().button("&Finish").isEnabled());
        wizard.bot().button("&Finish").click();
        sleep(6000);
    }

    private SWTBotShell dialogShellWithTree(SWTWorkbenchBot bot) {
        long deadline = System.currentTimeMillis() + 15000;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotShell shell : bot.shells()) {
                if (shell.isVisible()
                        && !shell.getText().contains("TIBCO Business Studio")
                        && !shell.getText().contains("limbo")
                        && findInUi(shell.widget,
                                org.eclipse.swt.widgets.Tree.class) != null) {
                    return shell;
                }
            }
            sleep(500);
        }
        throw new AssertionError("No visible wizard shell containing a tree found");
    }

    /** The root widget of the editor whose title contains *titlePart*. */
    private Widget editorRoot(SWTWorkbenchBot bot, String titlePart) {
        SWTBotEditor editor = waitForEditor(bot, titlePart);
        editor.show();
        sleep(1500);
        return editor.getWidget();
    }

    private SWTBotEditor findEditor(SWTWorkbenchBot bot, String titlePart) {
        for (SWTBotEditor editor : bot.editors()) {
            if (editor.getTitle().toLowerCase()
                    .contains(titlePart.toLowerCase())) {
                return editor;
            }
        }
        return null;
    }

    private SWTBotEditor waitForEditor(SWTWorkbenchBot bot, String titlePart) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            SWTBotEditor editor = findEditor(bot, titlePart);
            if (editor != null) {
                return editor;
            }
            sleep(1000);
        }
        StringBuilder titles = new StringBuilder();
        for (SWTBotEditor editor : bot.editors()) {
            titles.append('"').append(editor.getTitle()).append("\" ");
        }
        throw new AssertionError("Editor not found: " + titlePart
                + "; open editors: " + titles);
    }

    // --- tab handling -----------------------------------------------------

    /**
     * Selects a property-page tab by (mnemonic-stripped) label prefix. Tabs
     * are custom-drawn {@code TabbedPropertyList} elements, not an SWT tab
     * folder (see CustomTabUiTest).
     */
    private void selectTab(final Widget root, final String label) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            Boolean selected = inUi(new UiCall<Boolean>() {
                @Override
                public Boolean call() {
                    for (Control control : collectControls(root)) {
                        if (!control.getClass().getSimpleName()
                                .equals("TabbedPropertyList")) {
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
                                Object tabItem = item.getClass()
                                        .getMethod("getTabItem").invoke(item);
                                Object text = tabItem.getClass()
                                        .getMethod("getText").invoke(tabItem);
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
                    return Boolean.FALSE;
                }
            });
            if (Boolean.TRUE.equals(selected)) {
                sleep(1500);
                return;
            }
            sleep(500);
        }
        throw new AssertionError("Property tab not found: " + label);
    }

    // --- widget tree helpers ---------------------------------------------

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

    /** The first control of any of *types* found after a label. */
    @SafeVarargs
    private final Control findAnyAfterLabel(Widget root, String labelPrefix,
            Class<? extends Control>... types) {
        for (Class<? extends Control> type : types) {
            Control match = findAfterLabel(root, type, labelPrefix);
            if (match != null) {
                return match;
            }
        }
        return null;
    }

    // --- widget property helpers -----------------------------------------

    private String textInUi(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return textOf(control);
            }
        });
    }

    private int spinnerValueOf(final Spinner spinner) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return spinner.getSelection();
            }
        });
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

}
