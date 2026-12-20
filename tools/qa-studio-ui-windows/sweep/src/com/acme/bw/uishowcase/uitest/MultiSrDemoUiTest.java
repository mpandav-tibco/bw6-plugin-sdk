package com.acme.bw.uishowcase.uitest;

import org.eclipse.swt.custom.CCombo;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotEditor;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotCheckBox;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Verifies the multi-sr-demo example in Studio: two shared resources
 * (ClientConnection, ListenerConnection) with their sections and fields, the
 * visibleWhen rule on ListenerConnection's SSL Client picker, and the
 * SendMessage (sync) / ReceiveMessage (starter) activity editors with their
 * shared-resource and Destination properties.
 */
public class MultiSrDemoUiTest extends ActivityEditorUiTest {

    private static final String PROJECT = "MessagingDemoDemo";

    public void testSharedResourceEditorsAndActivityProperties() {
        SWTWorkbenchBot bot = bot();

        // --- ClientConnection shared-resource editor ----------------------
        createSharedResource(bot, "Client Connection");
        Widget clientRoot = editorRoot(bot, "ClientConnection");
        waitForLabel(clientRoot, "Host", 60000);
        System.out.println("[ui-test] ClientConnection labels: " + labelTexts(clientRoot));

        assertNotNull("Connection section header missing",
                findByText(clientRoot, "Connection"));
        assertNotNull("Authentication section header missing",
                findByText(clientRoot, "Authentication"));

        Text clientHost = findAfterLabel(clientRoot, Text.class, "Host");
        assertNotNull("ClientConnection Host text missing", clientHost);
        assertEquals("ClientConnection Host default", "localhost", textInUi(clientHost));
        Spinner clientPort = findAfterLabel(clientRoot, Spinner.class, "Port");
        assertNotNull("ClientConnection Port spinner missing", clientPort);
        assertEquals("ClientConnection Port default", 5672, spinnerValueOf(clientPort));
        assertNotNull("ClientConnection Username text missing",
                findAfterLabel(clientRoot, Text.class, "Username"));
        // Password renders BW's PasswordField composite; assert its inner
        // text control is present after the label.
        assertNotNull("ClientConnection Password label missing",
                findLabelStartingWith(clientRoot, "Password"));
        assertNotNull("ClientConnection Password text missing",
                findAfterLabel(clientRoot, Text.class, "Password"));

        // --- ListenerConnection shared-resource editor --------------------
        createSharedResource(bot, "Listener Connection");
        Widget listenerRoot = editorRoot(bot, "ListenerConnection");
        waitForLabel(listenerRoot, "Use SSL", 60000);
        System.out.println("[ui-test] ListenerConnection labels: " + labelTexts(listenerRoot));

        assertNotNull("Connection section header missing",
                findByText(listenerRoot, "Connection"));
        assertNotNull("SSL/TLS section header missing",
                findByText(listenerRoot, "SSL/TLS"));

        Text listenerHost = findAfterLabel(listenerRoot, Text.class, "Host");
        assertNotNull("ListenerConnection Host text missing", listenerHost);
        assertEquals("ListenerConnection Host default", "0.0.0.0", textInUi(listenerHost));
        Spinner listenerPort = findAfterLabel(listenerRoot, Spinner.class, "Port");
        assertNotNull("ListenerConnection Port spinner missing", listenerPort);
        assertEquals("ListenerConnection Port default", 8080, spinnerValueOf(listenerPort));

        // visibleWhen: SSL Client is hidden until Use SSL is checked. The row
        // is hidden with composite.setVisible(false), so visibility must walk
        // the parent chain.
        Button useSsl = findAfterLabel(listenerRoot, Button.class, "Use SSL");
        assertNotNull("Use SSL checkbox missing", useSsl);
        assertFalse("Use SSL default", selectionOf(useSsl));
        Control sslClient = findByText(listenerRoot, "SSL Client");
        assertNotNull("SSL Client picker missing", sslClient);
        assertFalse("SSL Client must be hidden while Use SSL is off",
                visibleOf(sslClient));

        new SWTBotCheckBox(useSsl).click();
        sleep(1000);
        assertTrue("Use SSL must be checked after click", selectionOf(useSsl));
        assertTrue("SSL Client must be visible while Use SSL is on",
                visibleOf(sslClient));
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) listenerRoot,
                    "multi-sr-demo-sr-editor.png");
        }

        new SWTBotCheckBox(useSsl).click();
        sleep(1000);
        assertFalse("Use SSL must be unchecked again", selectionOf(useSsl));
        assertFalse("SSL Client must be hidden again when Use SSL is off",
                visibleOf(sslClient));

        // Both shared-resource editors are open in the workbench.
        assertNotNull("Client Connection editor missing", findEditor(bot, "ClientConnection"));
        assertNotNull("Listener Connection editor missing", findEditor(bot, "ListenerConnection"));

        // --- SendMessage (sync) activity editor -----------------------------
        openProcessEditor(bot);
        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");

        selectInOutline(bot, "SendMessage");
        sleep(3000);
        properties.show();
        Widget sendRoot = activityPropertiesRoot(properties.getWidget(), "SendMessage");
        waitForLabel(sendRoot, "Client Connection", 60000);
        System.out.println("[ui-test] SendMessage labels: " + labelTexts(sendRoot));
        assertNotNull("SendMessage Client Connection label missing",
                findLabelStartingWith(sendRoot, "Client Connection"));
        assertNotNull("SendMessage Client Connection control missing",
                findAnyAfterLabel(sendRoot, "Client Connection",
                        Text.class, CCombo.class, Button.class));
        assertNotNull("SendMessage Destination label missing",
                findLabelStartingWith(sendRoot, "Destination"));
        assertNotNull("SendMessage Destination text missing",
                findAfterLabel(sendRoot, Text.class, "Destination"));

        // --- ReceiveMessage (starter) activity editor -----------------------
        selectInOutline(bot, "ReceiveMessage");
        sleep(3000);
        properties.show();
        Widget receiveRoot = activityPropertiesRoot(properties.getWidget(), "ReceiveMessage");
        waitForLabel(receiveRoot, "Listener Connection", 60000);
        System.out.println("[ui-test] ReceiveMessage labels: " + labelTexts(receiveRoot));
        assertNotNull("ReceiveMessage Listener Connection label missing",
                findLabelStartingWith(receiveRoot, "Listener Connection"));
        assertNotNull("ReceiveMessage Listener Connection control missing",
                findAnyAfterLabel(receiveRoot, "Listener Connection",
                        Text.class, CCombo.class, Button.class));
        assertNotNull("ReceiveMessage Destination label missing",
                findLabelStartingWith(receiveRoot, "Destination"));
        assertNotNull("ReceiveMessage Destination text missing",
                findAfterLabel(receiveRoot, Text.class, "Destination"));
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
                        && findInUi(shell.widget, org.eclipse.swt.widgets.Tree.class) != null) {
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

    private boolean visibleOf(final Control control) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return effectivelyVisible(control);
            }
        });
    }
}
