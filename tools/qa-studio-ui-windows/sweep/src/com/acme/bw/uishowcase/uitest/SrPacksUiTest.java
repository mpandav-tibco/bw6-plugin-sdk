package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.swt.custom.CCombo;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotEditor;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Verifies all eight shared-resource fragments from {@code examples/sr-packs}
 * render in Studio. The fixture palette
 * {@code tools/qa-studio-ui-windows/fixtures/sr-packs-all} refs every fragment, so
 * each one becomes a real Shared Resource type with its own New-wizard entry
 * and editor. For every fragment the test creates the resource through the
 * wizard and asserts the field labels and declared defaults/enums of the
 * fragment YAML.
 *
 * <p>{@code examples/sr-packs} itself is not a palette (no palette.yaml), so
 * this is the only way to exercise the fragments in Studio.</p>
 */
public class SrPacksUiTest extends ActivityEditorUiTest {

    private static final String PROJECT = "SrPacksAllDemo";
    private static final String PALETTE_PREFIX = "com.acme.bw.srpackstest.";

    /**
     * The full 8-fragment sweep (8 wizard flows, 8 editors) can exceed the
     * 5-minute default watchdog; run.sh still caps the whole run at 10 minutes.
     */
    @Override
    protected void setUp() {
        System.setProperty("uitest.watchdog.seconds", "570");
        super.setUp();
    }

    public void testAllSrPackFragmentsRenderInStudio() {
        SWTWorkbenchBot bot = bot();

        // Each verify* creates the shared resource through the New wizard and
        // checks the editor against the fragment YAML. The six unique SR types
        // run first; HTTP and OAuth2 come last because FileSplit (multifile-
        // descriptor) also registers those resource types in this Studio.
        verifyBasicAuth(bot);
        verifyJdbcConnection(bot);
        verifyJmsConnection(bot);
        verifyKafkaConnection(bot);
        verifySmtpConnection(bot);
        verifySslTruststore(bot);
        verifyOAuth2Client(bot);
        verifyHttpConnection(bot);

        System.out.println("[ui-test] verified all 8 sr-packs fragments: "
                + "BasicAuthConnection, HTTPConnection, JDBCConnection, "
                + "JMSConnection, KafkaConnection, OAuth2Client, SMTPConnection, "
                + "SSLTruststore");
    }

    // --- one verifier per fragment ---------------------------------------

    private void verifyBasicAuth(SWTWorkbenchBot bot) {
        Widget root = createAndOpen(bot, "Basic Auth Connection", "BasicAuthConnection");
        waitForLabel(root, "Endpoint", 60000);
        System.out.println("[ui-test] BasicAuthConnection labels: " + labelTexts(root));

        Text endpoint = findAfterLabel(root, Text.class, "Endpoint");
        assertNotNull("BasicAuthConnection Endpoint text missing", endpoint);
        assertEquals("BasicAuthConnection Endpoint default",
                "https://api.example.com", textInUi(endpoint));
        assertNotNull("BasicAuthConnection Username text missing",
                findAfterLabel(root, Text.class, "Username"));
        assertNotNull("BasicAuthConnection Password text missing",
                findAfterLabel(root, Text.class, "Password"));
        Spinner timeout = findAfterLabel(root, Spinner.class, "Timeout (ms)");
        assertNotNull("BasicAuthConnection Timeout (ms) spinner missing", timeout);
        assertEquals("BasicAuthConnection Timeout (ms) default", 30000,
                spinnerValueOf(timeout));
    }

    private void verifyHttpConnection(SWTWorkbenchBot bot) {
        Widget root = createAndOpen(bot, "HTTP Connection", "HTTPConnection");
        waitForLabel(root, "Host", 60000);
        System.out.println("[ui-test] HTTPConnection labels: " + labelTexts(root));

        Text host = findAfterLabel(root, Text.class, "Host");
        assertNotNull("HTTPConnection Host text missing", host);
        assertEquals("HTTPConnection Host default", "localhost", textInUi(host));
        Spinner port = findAfterLabel(root, Spinner.class, "Port");
        assertNotNull("HTTPConnection Port spinner missing", port);
        assertEquals("HTTPConnection Port default (sr-packs fragment)", 443,
                spinnerValueOf(port));
        Text basePath = findAfterLabel(root, Text.class, "Base Path");
        assertNotNull("HTTPConnection Base Path text missing", basePath);
        assertEquals("HTTPConnection Base Path default", "/", textInUi(basePath));
        Button useTls = findAfterLabel(root, Button.class, "Use TLS");
        assertNotNull("HTTPConnection Use TLS checkbox missing", useTls);
        assertTrue("HTTPConnection Use TLS default (sr-packs fragment)", selectionOf(useTls));
        Spinner timeout = findAfterLabel(root, Spinner.class, "Timeout (ms)");
        assertNotNull("HTTPConnection Timeout (ms) spinner missing", timeout);
        assertEquals("HTTPConnection Timeout (ms) default", 30000,
                spinnerValueOf(timeout));
    }

    private void verifyJdbcConnection(SWTWorkbenchBot bot) {
        Widget root = createAndOpen(bot, "JDBC Connection", "JDBCConnection");
        waitForLabel(root, "JDBC URL", 60000);
        System.out.println("[ui-test] JDBCConnection labels: " + labelTexts(root));

        Text url = findAfterLabel(root, Text.class, "JDBC URL");
        assertNotNull("JDBCConnection JDBC URL text missing", url);
        assertEquals("JDBCConnection JDBC URL default",
                "jdbc:postgresql://localhost:5432/db", textInUi(url));
        assertNotNull("JDBCConnection Username text missing",
                findAfterLabel(root, Text.class, "Username"));
        assertNotNull("JDBCConnection Password text missing",
                findAfterLabel(root, Text.class, "Password"));
        Text driver = findAfterLabel(root, Text.class, "Driver Class");
        assertNotNull("JDBCConnection Driver Class text missing", driver);
        assertEquals("JDBCConnection Driver Class default",
                "org.postgresql.Driver", textInUi(driver));
        Spinner pool = findAfterLabel(root, Spinner.class, "Max Pool Size");
        assertNotNull("JDBCConnection Max Pool Size spinner missing", pool);
        assertEquals("JDBCConnection Max Pool Size default", 10, spinnerValueOf(pool));
        Spinner login = findAfterLabel(root, Spinner.class, "Login Timeout (sec)");
        assertNotNull("JDBCConnection Login Timeout (sec) spinner missing", login);
        assertEquals("JDBCConnection Login Timeout (sec) default", 30,
                spinnerValueOf(login));
    }

    private void verifyJmsConnection(SWTWorkbenchBot bot) {
        Widget root = createAndOpen(bot, "JMS Connection", "JMSConnection");
        waitForLabel(root, "Provider URL", 60000);
        System.out.println("[ui-test] JMSConnection labels: " + labelTexts(root));

        assertNotNull("JMSConnection Provider URL text missing",
                findAfterLabel(root, Text.class, "Provider URL"));
        assertNotNull("JMSConnection Connection Factory text missing",
                findAfterLabel(root, Text.class, "Connection Factory"));
        assertNotNull("JMSConnection Username text missing",
                findAfterLabel(root, Text.class, "Username"));
        assertNotNull("JMSConnection Password text missing",
                findAfterLabel(root, Text.class, "Password"));
        Button useSsl = findAfterLabel(root, Button.class, "Use SSL");
        assertNotNull("JMSConnection Use SSL checkbox missing", useSsl);
        assertFalse("JMSConnection Use SSL default", selectionOf(useSsl));
        Button reconnect = findAfterLabel(root, Button.class, "Reconnect Enabled");
        assertNotNull("JMSConnection Reconnect Enabled checkbox missing", reconnect);
        assertTrue("JMSConnection Reconnect Enabled default", selectionOf(reconnect));
    }

    private void verifyKafkaConnection(SWTWorkbenchBot bot) {
        Widget root = createAndOpen(bot, "Kafka Connection", "KafkaConnection");
        waitForLabel(root, "Bootstrap Servers", 60000);
        System.out.println("[ui-test] KafkaConnection labels: " + labelTexts(root));

        Text bootstrap = findAfterLabel(root, Text.class, "Bootstrap Servers");
        assertNotNull("KafkaConnection Bootstrap Servers text missing", bootstrap);
        assertEquals("KafkaConnection Bootstrap Servers default", "localhost:9092",
                textInUi(bootstrap));
        assertNotNull("KafkaConnection Client ID text missing",
                findAfterLabel(root, Text.class, "Client ID"));
        CCombo protocol = findAfterLabel(root, CCombo.class, "Security Protocol");
        assertNotNull("KafkaConnection Security Protocol combo missing", protocol);
        assertEquals("KafkaConnection Security Protocol items",
                "[PLAINTEXT, SSL, SASL_PLAINTEXT, SASL_SSL]", itemsOf(protocol));
        assertEquals("KafkaConnection Security Protocol default", "PLAINTEXT",
                selectionOf(protocol));
        assertNotNull("KafkaConnection SASL Mechanism text missing",
                findAfterLabel(root, Text.class, "SASL Mechanism"));
        assertNotNull("KafkaConnection Username text missing",
                findAfterLabel(root, Text.class, "Username"));
        assertNotNull("KafkaConnection Password text missing",
                findAfterLabel(root, Text.class, "Password"));
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root, "sr-packs-kafka-editor.png");
        }
    }

    private void verifyOAuth2Client(SWTWorkbenchBot bot) {
        Widget root = createAndOpen(bot, "OAuth2 Client", "OAuth2Client");
        waitForLabel(root, "Token URL", 60000);
        System.out.println("[ui-test] OAuth2Client labels: " + labelTexts(root));

        assertNotNull("OAuth2Client Token URL text missing",
                findAfterLabel(root, Text.class, "Token URL"));
        assertNotNull("OAuth2Client Client ID text missing",
                findAfterLabel(root, Text.class, "Client ID"));
        assertNotNull("OAuth2Client Client Secret text missing",
                findAfterLabel(root, Text.class, "Client Secret"));
        assertNotNull("OAuth2Client Scope text missing",
                findAfterLabel(root, Text.class, "Scope"));
        CCombo grantType = findAfterLabel(root, CCombo.class, "Grant Type");
        assertNotNull("OAuth2Client Grant Type combo missing", grantType);
        assertEquals("OAuth2Client Grant Type items",
                "[client_credentials, password, refresh_token]", itemsOf(grantType));
        assertEquals("OAuth2Client Grant Type default", "client_credentials",
                selectionOf(grantType));
    }

    private void verifySmtpConnection(SWTWorkbenchBot bot) {
        Widget root = createAndOpen(bot, "SMTP Connection", "SMTPConnection");
        waitForLabel(root, "Host", 60000);
        System.out.println("[ui-test] SMTPConnection labels: " + labelTexts(root));

        Text host = findAfterLabel(root, Text.class, "Host");
        assertNotNull("SMTPConnection Host text missing", host);
        assertEquals("SMTPConnection Host default", "localhost", textInUi(host));
        Spinner port = findAfterLabel(root, Spinner.class, "Port");
        assertNotNull("SMTPConnection Port spinner missing", port);
        assertEquals("SMTPConnection Port default", 587, spinnerValueOf(port));
        assertNotNull("SMTPConnection Username text missing",
                findAfterLabel(root, Text.class, "Username"));
        assertNotNull("SMTPConnection Password text missing",
                findAfterLabel(root, Text.class, "Password"));
        Button startTls = findAfterLabel(root, Button.class, "STARTTLS");
        assertNotNull("SMTPConnection STARTTLS checkbox missing", startTls);
        assertTrue("SMTPConnection STARTTLS default", selectionOf(startTls));
    }

    private void verifySslTruststore(SWTWorkbenchBot bot) {
        Widget root = createAndOpen(bot, "SSL Truststore", "SSLTruststore");
        waitForLabel(root, "Truststore Path", 60000);
        System.out.println("[ui-test] SSLTruststore labels: " + labelTexts(root));

        assertNotNull("SSLTruststore Truststore Path text missing",
                findAfterLabel(root, Text.class, "Truststore Path"));
        assertNotNull("SSLTruststore Truststore Password text missing",
                findAfterLabel(root, Text.class, "Truststore Password"));
        CCombo type = findAfterLabel(root, CCombo.class, "Truststore Type");
        assertNotNull("SSLTruststore Truststore Type combo missing", type);
        assertEquals("SSLTruststore Truststore Type items", "[JKS, PKCS12]",
                itemsOf(type));
        assertEquals("SSLTruststore Truststore Type default", "JKS",
                selectionOf(type));
        Button verify = findAfterLabel(root, Button.class, "Verify Hostname");
        assertNotNull("SSLTruststore Verify Hostname checkbox missing", verify);
        assertTrue("SSLTruststore Verify Hostname default", selectionOf(verify));
    }

    // --- navigation -------------------------------------------------------

    /** Creates the SR through the wizard and returns its editor root widget. */
    private Widget createAndOpen(SWTWorkbenchBot bot, String wizardName,
            String editorTitlePart) {
        createSharedResource(bot, wizardName);
        return editorRoot(bot, editorTitlePart);
    }

    /**
     * Creates a shared resource of {@code wizardName} in the demo project.
     *
     * <p>Several installed palettes can contribute a wizard with the same
     * label (for example two "HTTP Connection" entries), so the wizard whose
     * extension id belongs to the SrPacksAll fixture is selected explicitly
     * when the tree item exposes a wizard id.</p>
     */
    private void createSharedResource(SWTWorkbenchBot bot, String wizardName) {
        selectProjectFolder(bot, PROJECT, "Resources");

        SWTBotShell mainShell = workbenchShell(bot);
        bot.menu(mainShell).menu("File").menu("New").menu("Other...").click();
        SWTBotShell wizard = dialogShellWithTree(bot);
        SWTBotTree tree = wizard.bot().tree(0);
        SWTBotTreeItem item = selectWizardItem(tree, wizardName);
        item.select();
        wizard.bot().button("Next >").click();
        assertTrue(wizardName + " wizard Finish must be enabled",
                wizard.bot().button("&Finish").isEnabled());
        wizard.bot().button("&Finish").click();
        sleep(6000);
    }

    /**
     * Finds the wizard tree item labelled {@code wizardName} that is
     * contributed by the SrPacksAll fixture, falling back to the first
     * matching label when the tree items carry no wizard id.
     */
    private SWTBotTreeItem selectWizardItem(SWTBotTree tree, String wizardName) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            List<SWTBotTreeItem> matches = new ArrayList<SWTBotTreeItem>();
            try {
                SWTBotTreeItem category = tree.expandNode("TIBCO Resource");
                for (SWTBotTreeItem child : category.getItems()) {
                    if (wizardName.equals(stripMnemonic(child.getText()))) {
                        matches.add(child);
                    }
                }
            } catch (RuntimeException e) {
                // Tree still loading; retry.
            }
            for (SWTBotTreeItem match : matches) {
                String id = wizardIdOf(match);
                System.out.println("[ui-test] wizard candidate: " + wizardName
                        + " id=" + id);
                if (id != null && id.startsWith(PALETTE_PREFIX)) {
                    return match;
                }
            }
            if (!matches.isEmpty()) {
                System.out.println("[ui-test] WARNING: no " + PALETTE_PREFIX
                        + " wizard id found for " + wizardName
                        + "; using the first matching item");
                return matches.get(0);
            }
            sleep(1000);
        }
        throw new AssertionError("Wizard not found: " + wizardName);
    }

    /** The extension id of a wizard tree item, or its data class name. */
    private String wizardIdOf(final SWTBotTreeItem item) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                Object data = item.widget.getData();
                if (data == null) {
                    return null;
                }
                try {
                    Method getId = data.getClass().getMethod("getId");
                    Object id = getId.invoke(data);
                    if (id != null) {
                        return id.toString();
                    }
                } catch (Exception ignored) {
                    // Not an IWizardDescriptor; try the configuration element.
                }
                try {
                    Method getConfig = data.getClass()
                            .getMethod("getConfigurationElement");
                    Object config = getConfig.invoke(data);
                    Method getAttribute = config.getClass()
                            .getMethod("getAttribute", String.class);
                    Object id = getAttribute.invoke(config, "id");
                    if (id != null) {
                        return id.toString();
                    }
                } catch (Exception ignored) {
                    // Fall through to the class name.
                }
                return data.getClass().getName();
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

    // --- widget helpers ---------------------------------------------------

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
