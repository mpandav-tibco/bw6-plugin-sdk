package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import javax.xml.namespace.QName;

import org.eclipse.swt.SWT;
import org.eclipse.swt.custom.CCombo;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Combo;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.Event;
import org.eclipse.swt.widgets.Label;
import org.eclipse.swt.widgets.Shell;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Table;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swt.widgets.ToolBar;
import org.eclipse.swt.widgets.ToolItem;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotEditor;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;

/**
 * Verifies the GraphQL connector example in Studio: the GraphQL Client shared
 * resource editor (four sections, visibleWhen conditionals, enum-driven
 * authentication rows, key/value headers, tooltips) and the property pages of
 * the four activities (resource picker, valuesFrom combo, module-property
 * wrappers, spinner bounds, generated Advanced tabs).
 *
 * <p>The connector is the real-world example, so this is the broadest UI
 * exercise of the generated palette. Everything is asserted through widgets,
 * with retry loops because the first render of a property page is lazy.</p>
 */
public class GraphQLConnectorUiTest extends ActivityEditorUiTest {

    static {
        // The connector exercise opens a shared-resource editor and four
        // activity pages; it can exceed the default five-minute watchdog.
        // run.sh still caps the whole Studio run at ten minutes.
        if (System.getProperty("uitest.watchdog.seconds") == null) {
            System.setProperty("uitest.watchdog.seconds", "540");
        }
    }

    private static final String PROJECT = "GraphQLDemo";
    private static final String RESOURCE_FOLDER = "Resources";
    private static final String OPERATIONS = "opAlpha, opBeta";

    public void testGraphQLConnectorSharedResourceAndActivities() {
        SWTWorkbenchBot bot = bot();

        // The shared resource must exist before the process editor is opened:
        // BW's design-time resource set is built when the module is loaded and
        // is not refreshed for resources created later in the session.
        createGraphQLClientResource(bot);
        Widget sr = findGraphQLClientEditor(bot);
        checkConnectionSection(sr);
        checkSslSection(sr);
        checkAuthenticationSection(sr);
        checkAdvancedSection(sr);
        if (captureEnabled()) {
            saveScreenshot(fullEditorContent(bot), "studio-sr-editor.png");
        }
        saveActiveEditor(bot);

        openProcessEditor(bot);
        if (captureEnabled()) {
            saveScreen("studio-ui-test-harness.png");
            saveScreenshot((org.eclipse.swt.widgets.Control) bot.activeEditor().getWidget(),
                    "studio-process.png");
        }
        checkQueryActivity(bot);
        checkAsyncRequestActivity(bot);
        checkSubscriptionActivity(bot);
        checkValuesFromRefresh(bot);
        if (captureEnabled()) {
            capturePalette();
        }
    }

    /**
     * The scrolled content of the active editor, so a widget capture includes
     * sections that are below the visible viewport.
     */
    private org.eclipse.swt.widgets.Control fullEditorContent(SWTWorkbenchBot bot) {
        final org.eclipse.swt.widgets.Control editor =
                (org.eclipse.swt.widgets.Control) bot.activeEditor().getWidget();
        return inUi(new UiCall<org.eclipse.swt.widgets.Control>() {
            @Override
            public org.eclipse.swt.widgets.Control call() {
                org.eclipse.swt.custom.ScrolledComposite scrolled =
                        findDescendant(editor, org.eclipse.swt.custom.ScrolledComposite.class);
                if (scrolled != null
                        && scrolled.getContent() instanceof org.eclipse.swt.widgets.Control) {
                    return (org.eclipse.swt.widgets.Control) scrolled.getContent();
                }
                return editor;
            }
        });
    }

    /**
     * Resets the perspective to its default layout and captures the window, so
     * the docs palette image comes from the product's default view sizes.
     */
    private void capturePalette() {
        inUi(new UiCall<Object>() {
            @Override
            public Object call() {
                org.eclipse.ui.IWorkbenchPage page = org.eclipse.ui.PlatformUI.getWorkbench()
                        .getWorkbenchWindows()[0].getActivePage();
                page.resetPerspective();
                return null;
            }
        });
        sleep(4000);
        saveScreen("palette-library.png");
    }

    // --- activities -------------------------------------------------------

    private void checkQueryActivity(SWTWorkbenchBot bot) {
        System.out.println("[ui-test] === GraphQLQuery ===");
        Widget root = openActivityPage(bot, "GraphQLQuery");
        waitForLabel(root, "GraphQL Client", 60000);
        System.out.println("[ui-test] General labels: " + labelTexts(root));

        assertNotNull("GraphQL Client label missing; labels: " + labelTexts(root),
                findVisibleLabelStartingWith(root, "GraphQL Client"));
        Control client = findAfterLabel(root, Control.class, "GraphQL Client");
        assertNotNull("GraphQL Client picker missing; widgets: " + describeWidgets(root), client);
        Control clientCombo = inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                for (Control control : collectControls(client)) {
                    if (control.getClass().getSimpleName().equals("CustomComboField")) {
                        return control;
                    }
                }
                return client;
            }
        });
        assertTrue("GraphQL Client picker tooltip: " + tooltipOf(clientCombo),
                tooltipOf(clientCombo).contains("Shared GraphQL Client resource"));

        CCombo operation = findAfterLabel(root, CCombo.class, "Operation Name");
        assertNotNull("Operation Name combo missing; widgets: " + describeWidgets(root),
                operation);
        assertNotNull("Operation Name tooltip missing", tooltipOf(operation));

        Spinner timeout = findAfterLabel(root, Spinner.class, "Timeout Override (ms)");
        assertNotNull("Timeout Override spinner missing; widgets: " + describeWidgets(root),
                timeout);
        assertEquals("Timeout minimum", 0, minOf(timeout));
        assertEquals("Timeout maximum", 600000, maxOf(timeout));
        assertEquals("Timeout default", 0, selectionOf(timeout));
        assertTrue("Timeout tooltip: " + tooltipOf(timeout),
                tooltipOf(timeout).contains("Override request timeout"));

        assertModulePropertyMarkers(root, 2);
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root, "studio-activity-general.png");
        }

        selectTab(root, "Advanced");
        root = propertiesRoot(bot, "GraphQLQuery");
        waitForLabel(root, "Fail On GraphQL Errors", 60000);
        System.out.println("[ui-test] Advanced labels: " + labelTexts(root));
        Button failOnErrors = findAfterLabel(root, Button.class, "Fail On GraphQL Errors");
        assertNotNull("Fail On GraphQL Errors checkbox missing; labels: " + labelTexts(root),
                failOnErrors);
        assertTrue("Fail On GraphQL Errors default", selectionOf(failOnErrors));
        Button logPayload = findAfterLabel(root, Button.class, "Log Payload");
        assertNotNull("Log Payload checkbox missing", logPayload);
        assertFalse("Log Payload default", selectionOf(logPayload));
        assertModulePropertyMarkers(root, 2);

        selectTab(root, "Input");
        root = propertiesRoot(bot, "GraphQLQuery");
        sleep(3000);
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root, "studio-activity-input.png");
        }
        selectTab(root, "General");
    }

    private void checkAsyncRequestActivity(SWTWorkbenchBot bot) {
        System.out.println("[ui-test] === GraphQLAsyncRequest ===");
        Widget root = openActivityPage(bot, "GraphQLAsyncRequest");
        waitForLabel(root, "GraphQL Client", 60000);
        System.out.println("[ui-test] General labels: " + labelTexts(root));
        assertNotNull("GraphQL Client label missing",
                findVisibleLabelStartingWith(root, "GraphQL Client"));
        assertNotNull("GraphQL Client picker missing",
                findAfterLabel(root, Control.class, "GraphQL Client"));
        assertNotNull("Operation Name combo missing",
                findAfterLabel(root, CCombo.class, "Operation Name"));
        Spinner timeout = findAfterLabel(root, Spinner.class, "Timeout Override (ms)");
        assertNotNull("Timeout Override spinner missing", timeout);
        assertEquals("Timeout maximum", 600000, maxOf(timeout));
    }

    private void checkSubscriptionActivity(SWTWorkbenchBot bot) {
        System.out.println("[ui-test] === GraphQLSubscription ===");
        Widget root = openActivityPage(bot, "GraphQLSubscription");
        waitForLabel(root, "Subscription Query", 60000);
        System.out.println("[ui-test] General labels: " + labelTexts(root));
        assertNotNull("GraphQL Client label missing",
                findVisibleLabelStartingWith(root, "GraphQL Client"));
        assertNotNull("Subscription Query text missing",
                findAfterLabel(root, Text.class, "Subscription Query"));
        assertNotNull("Variables JSON text missing",
                findAfterLabel(root, Text.class, "Variables JSON"));
        assertNotNull("Operation Name combo missing",
                findAfterLabel(root, CCombo.class, "Operation Name"));

        selectTab(root, "Advanced");
        root = propertiesRoot(bot, "GraphQLSubscription");
        waitForLabel(root, "Polling Interval (ms)", 60000);
        System.out.println("[ui-test] Advanced labels: " + labelTexts(root));
        assertNotNull("Polling Interval missing",
                findAfterLabel(root, Control.class, "Polling Interval (ms)"));
        Button emitOnlyChanges = findAfterLabel(root, Button.class, "Emit Only Changes");
        assertNotNull("Emit Only Changes checkbox missing", emitOnlyChanges);
        assertTrue("Emit Only Changes default", selectionOf(emitOnlyChanges));
        assertNotNull("Reconnect Delay missing",
                findAfterLabel(root, Control.class, "Reconnect Delay (ms)"));
        assertNotNull("Log Payload checkbox missing",
                findAfterLabel(root, Button.class, "Log Payload"));
    }

    // --- shared resource --------------------------------------------------

    private void createGraphQLClientResource(SWTWorkbenchBot bot) {
        System.out.println("[ui-test] === creating GraphQL Client shared resource ===");
        selectProjectFolderOrProject(bot, PROJECT, RESOURCE_FOLDER);
        SWTBotShell mainShell = workbenchShell(bot);
        bot.menu(mainShell).menu("File").menu("New").menu("Other...").click();
        SWTBotShell wizard = dialogShellWithTree(bot);
        SWTBotTree tree = wizard.bot().tree(0);
        SWTBotTreeItem item = null;
        long deadline = System.currentTimeMillis() + 60000;
        while (item == null && System.currentTimeMillis() < deadline) {
            try {
                item = tree.expandNode("TIBCO Resource", "GraphQL Client");
            } catch (RuntimeException e) {
                sleep(1000);
            }
        }
        assertNotNull("GraphQL Client wizard not found", item);
        item.select();
        wizard.bot().button("Next >").click();
        assertTrue("Resource wizard Finish must be enabled",
                wizard.bot().button("&Finish").isEnabled());
        wizard.bot().button("&Finish").click();
        sleep(6000);
    }

    private Widget findGraphQLClientEditor(SWTWorkbenchBot bot) {
        try {
            bot.viewById("org.eclipse.ui.internal.introview").close();
        } catch (RuntimeException e) {
            // No welcome view in this workspace.
        }
        Widget root = findShellWithLabel(bot, "GraphQL Path", 60000);
        String shellTitle = titleOf((Shell) root);
        System.out.println("[ui-test] shared-resource editor shell: " + shellTitle);
        // The demo workspace already ships a GraphQLClient resource, so the
        // wizard creates GraphQLClient1. Read the name from the editor title
        // instead of assuming one.
        java.util.regex.Matcher matcher = java.util.regex.Pattern
                .compile("Resources/graphqldemo/([^/\\\\\\s]+)\\.graphqlclientResource")
                .matcher(shellTitle);
        assertTrue("Could not read the created GraphQL Client resource from: " + shellTitle,
                matcher.find());
        createdClientResource = "graphqldemo." + matcher.group(1);
        System.out.println("[ui-test] created GraphQL Client resource: " + createdClientResource);
        return root;
    }

    private void checkConnectionSection(final Widget root) {
        System.out.println("[ui-test] === SR Connection ===");
        ensureSection(root, "Connection");
        assertNotNull("Host field missing", findAfterLabel(root, Text.class, "Host"));
        Spinner port = findAfterLabel(root, Spinner.class, "Port");
        assertNotNull("Port spinner missing; widgets: " + describeWidgets(root), port);
        assertEquals("Port default", 443, selectionOf(port));
        assertNotNull("Base Path missing", findAfterLabel(root, Text.class, "Base Path"));
        Text path = findAfterLabel(root, Text.class, "GraphQL Path");
        assertNotNull("GraphQL Path missing", path);
        assertEquals("GraphQL Path default", "/graphql", textInUi(path));
        Spinner connectTimeout = findAfterLabel(root, Spinner.class, "Connection Timeout (ms)");
        assertNotNull("Connection Timeout missing", connectTimeout);
        assertEquals("Connection Timeout default", 10000, selectionOf(connectTimeout));
        Spinner requestTimeout = findAfterLabel(root, Spinner.class, "Request Timeout (ms)");
        assertNotNull("Request Timeout missing", requestTimeout);
        assertEquals("Request Timeout default", 30000, selectionOf(requestTimeout));
        Button followRedirects = findAfterLabel(root, Button.class, "Follow Redirects");
        assertNotNull("Follow Redirects checkbox missing", followRedirects);
        assertTrue("Follow Redirects default", selectionOf(followRedirects));
        Button webSocket = findAfterLabel(root, Button.class, "Use WebSocket For Subscriptions");
        assertNotNull("Use WebSocket checkbox missing", webSocket);
        assertFalse("Use WebSocket default", selectionOf(webSocket));

        // visibleWhen useWebSocket == true
        assertRowVisible(root, "WebSocket Path", false);
        toggle(webSocket);
        assertRowVisible(root, "WebSocket Path", true);
        toggle(webSocket);
        assertRowVisible(root, "WebSocket Path", false);

        // Tooltip declared on the Host field.
        Text host = findAfterLabel(root, Text.class, "Host");
        assertNotNull("Host tooltip missing", tooltipOf(host));
        assertTrue("Host tooltip: " + tooltipOf(host),
                tooltipOf(host).contains("GraphQL server host"));
    }

    private void checkSslSection(final Widget root) {
        System.out.println("[ui-test] === SR SSL/TLS ===");
        ensureSection(root, "SSL/TLS");
        Button useTls = findAfterLabel(root, Button.class, "Enable SSL/TLS");
        assertNotNull("Enable SSL/TLS checkbox missing", useTls);
        assertTrue("Enable SSL/TLS default", selectionOf(useTls));
        assertRowVisible(root, "SSL Client", true);
        assertRowVisible(root, "Validate Server Certificate", true);
        assertRowVisible(root, "Trust Store", true);
        assertRowVisible(root, "Trust Store Password", true);
        assertRowVisible(root, "Key Store", true);
        assertRowVisible(root, "Key Store Password", true);

        toggle(useTls);
        assertRowVisible(root, "SSL Client", false);
        assertRowVisible(root, "Validate Server Certificate", false);
        assertRowVisible(root, "Trust Store", false);
        assertRowVisible(root, "Trust Store Password", false);
        assertRowVisible(root, "Key Store", false);
        assertRowVisible(root, "Key Store Password", false);
        toggle(useTls);
        assertRowVisible(root, "SSL Client", true);
    }

    private void checkAuthenticationSection(final Widget root) {
        System.out.println("[ui-test] === SR Authentication ===");
        ensureSection(root, "Authentication");
        CCombo authType = waitForCombo(root, "Authentication Type", "NONE", 30000);
        assertEquals("Authentication Type items",
                Arrays.asList("NONE", "BASIC", "BEARER_TOKEN", "API_KEY",
                        "OAUTH2_CLIENT_CREDENTIALS"),
                itemsOf(authType));

        // NONE: no authentication rows are visible.
        assertRowVisible(root, "Username", false);
        assertRowVisible(root, "Password", false);
        assertRowVisible(root, "Identity Provider", false);
        assertRowVisible(root, "Bearer Token", false);
        assertRowVisible(root, "API Key Header Name", false);
        assertRowVisible(root, "API Key Value", false);
        assertRowVisible(root, "OAuth Token URL", false);
        assertRowVisible(root, "OAuth Client ID", false);
        assertRowVisible(root, "OAuth Client Secret", false);
        assertRowVisible(root, "OAuth Scope", false);

        setCombo(authType, "BASIC");
        assertRowVisible(root, "Username", true);
        assertRowVisible(root, "Password", true);
        assertRowVisible(root, "Identity Provider", true);
        assertRowVisible(root, "Bearer Token", false);
        assertRowVisible(root, "API Key Header Name", false);
        assertRowVisible(root, "OAuth Token URL", false);

        setCombo(authType, "BEARER_TOKEN");
        assertRowVisible(root, "Username", false);
        assertRowVisible(root, "Password", false);
        assertRowVisible(root, "Identity Provider", false);
        assertRowVisible(root, "Bearer Token", true);
        assertRowVisible(root, "API Key Header Name", false);
        assertRowVisible(root, "OAuth Token URL", false);

        setCombo(authType, "API_KEY");
        assertRowVisible(root, "Bearer Token", false);
        assertRowVisible(root, "API Key Header Name", true);
        assertRowVisible(root, "API Key Value", true);
        assertRowVisible(root, "OAuth Token URL", false);

        setCombo(authType, "OAUTH2_CLIENT_CREDENTIALS");
        assertRowVisible(root, "API Key Header Name", false);
        assertRowVisible(root, "API Key Value", false);
        assertRowVisible(root, "OAuth Token URL", true);
        assertRowVisible(root, "OAuth Client ID", true);
        assertRowVisible(root, "OAuth Client Secret", true);
        assertRowVisible(root, "OAuth Scope", true);
        assertRowVisible(root, "Username", false);

        setCombo(authType, "NONE");
        assertRowVisible(root, "Username", false);
        assertRowVisible(root, "Bearer Token", false);
        assertRowVisible(root, "OAuth Token URL", false);
    }

    private void checkAdvancedSection(final Widget root) {
        System.out.println("[ui-test] === SR Advanced ===");
        ensureSection(root, "Advanced");
        Text operations = findAfterLabel(root, Text.class, "Operations");
        assertNotNull("Operations field missing; widgets: " + describeWidgets(root), operations);
        Spinner maxRetries = findAfterLabel(root, Spinner.class, "Max Retries");
        assertNotNull("Max Retries spinner missing", maxRetries);
        assertNotNull("Retry Backoff spinner missing",
                findAfterLabel(root, Spinner.class, "Retry Backoff (ms)"));
        assertNotNull("Proxy Host missing", findAfterLabel(root, Text.class, "Proxy Host"));
        assertNotNull("Proxy Port spinner missing",
                findAfterLabel(root, Spinner.class, "Proxy Port"));

        // Key/value control for Default Headers.
        Table headers = findAfterLabel(root, Table.class, "Default Headers");
        assertNotNull("Default Headers table missing; widgets: " + describeWidgets(root),
                headers);
        int rows = rowCountOf(headers);
        Button add = findButton(root, "+");
        assertNotNull("Default Headers add button missing", add);
        click(add);
        sleep(500);
        assertEquals("Default Headers add appends a row", rows + 1, rowCountOf(headers));

        // Seed the Operations field for the valuesFrom check of the activity.
        setTextWithModify(operations, OPERATIONS);
        sleep(500);
        assertEquals("Operations value", OPERATIONS, textInUi(operations));
    }

    private void saveActiveEditor(SWTWorkbenchBot bot) {
        try {
            bot.activeEditor().save();
            sleep(1500);
            System.out.println("[ui-test] saved shared-resource editor");
        } catch (RuntimeException e) {
            System.out.println("[ui-test] save failed: " + e);
        }
    }

    // --- valuesFrom -------------------------------------------------------

    /**
     * The Operation Name combo of an activity is filled from the selected
     * GraphQL Client's Operations field by generated refresh code. The
     * GraphQL Client PropertyField stores the <em>process-property</em> name
     * (a BPEL variable such as {@code GraphqlClientProperty}) in the activity
     * model, so this creates the same property through BW's own ModelHelper
     * (inside an editing-domain command) and checks that the combo repopulates
     * from its Operations field.
     */
    private void checkValuesFromRefresh(SWTWorkbenchBot bot) {
        System.out.println("[ui-test] === valuesFrom ===");
        Widget root = openActivityPage(bot, "GraphQLQuery");
        waitForLabel(root, "GraphQL Client", 60000);
        Control client = findAfterLabel(root, Control.class, "GraphQL Client");
        assertNotNull("GraphQL Client picker missing", client);
        CCombo operation = findAfterLabel(root, CCombo.class, "Operation Name");
        assertNotNull("Operation Name combo missing", operation);
        System.out.println("[ui-test] Operation Name before client selection: "
                + itemsOf(operation));

        selectGraphQLClientProperty(client);

        long deadline = System.currentTimeMillis() + 60000;
        List<String> items = itemsOf(operation);
        while (!Arrays.asList("opAlpha", "opBeta").equals(items)
                && System.currentTimeMillis() < deadline) {
            sleep(500);
            items = itemsOf(operation);
        }
        assertEquals("Operation Name items after selecting the GraphQL Client",
                Arrays.asList("opAlpha", "opBeta"), items);
        assertEquals("Operation Name selection", "opAlpha", selectionOf(operation));
        System.out.println("[ui-test] Operation Name after client selection: "
                + items + " selected=" + selectionOf(operation));
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root, "graphql-valuesfrom.png");
        }
    }

    // --- process property setup (BW design API via reflection) -----------

    private static final String GRAPHQLCLIENT_NS =
            "http://ns.tibco.com/bw/palette/graphql/sharedresource/graphqlclient";
    /** Fully qualified name of the GraphQL Client resource the wizard created. */
    private String createdClientResource;

    /**
     * Creates the process property the GraphQL Client picker would create
     * ({@code GraphqlClientProperty}, pointing at the shared resource) and
     * assigns it to the activity, then selects {@code opAlpha} as the
     * operation. Both model writes run in a transactional command so the
     * generated valuesFrom adapter receives real EMF notifications.
     */
    private void selectGraphQLClientProperty(final Control propertyField) {
        try {
            final Object activity = propertyField.getClass().getMethod("getInput")
                    .invoke(propertyField);
            assertNotNull("GraphQL Client field has no activity input", activity);
            assertNotNull("GraphQL Client resource was not created", createdClientResource);
            runInEditingDomain(activity, new Runnable() {
                @Override
                public void run() {
                    try {
                        Object modelHelper = Class
                                .forName("com.tibco.bw.design.util.ModelHelper")
                                .getField("INSTANCE").get(null);
                        Object property = modelHelper.getClass()
                                .getMethod("createProperty", Object.class, String.class,
                                        QName.class, String.class)
                                .invoke(modelHelper, activity, "GraphqlClientProperty",
                                        new QName(GRAPHQLCLIENT_NS, "GraphQLClient"),
                                        createdClientResource);
                        String propertyName = (String) property.getClass()
                                .getMethod("getName").invoke(property);
                        System.out.println("[ui-test] created process property: "
                                + propertyName + " -> " + createdClientResource);
                        setFeature(activity, "OperationName", "opAlpha");
                        setFeature(activity, "GraphqlClient", propertyName);
                    } catch (Exception e) {
                        throw new RuntimeException(e);
                    }
                }
            });
        } catch (RuntimeException e) {
            throw e;
        } catch (Exception e) {
            throw new AssertionError(e);
        }
    }

    private void setFeature(final Object eObject, final String featureName,
            final String value) throws Exception {
        Class<?> eObjectClass = Class.forName("org.eclipse.emf.ecore.EObject");
        Object eClass = eObjectClass.getMethod("eClass").invoke(eObject);
        Object feature = Class.forName("org.eclipse.emf.ecore.EClass")
                .getMethod("getEStructuralFeature", String.class)
                .invoke(eClass, featureName);
        assertNotNull("EMF feature not found: " + featureName, feature);
        eObjectClass.getMethod("eSet",
                        Class.forName("org.eclipse.emf.ecore.EStructuralFeature"), Object.class)
                .invoke(eObject, feature, value);
    }

    /**
     * Runs *body* inside a write command of the object's transactional editing
     * domain. The command is a dynamic proxy so this test bundle needs no BW or
     * EMF compile-time dependency.
     */
    private void runInEditingDomain(final Object eObject, final Runnable body)
            throws Exception {
        Class<?> eObjectClass = Class.forName("org.eclipse.emf.ecore.EObject");
        Object domain = Class.forName("com.tibco.xpd.resources.util.WorkingCopyUtil")
                .getMethod("getEditingDomain", eObjectClass).invoke(null, eObject);
        assertNotNull("No editing domain for activity", domain);
        Object stack = Class.forName("org.eclipse.emf.transaction.TransactionalEditingDomain")
                .getMethod("getCommandStack").invoke(domain);
        Class<?> commandClass = Class.forName("org.eclipse.emf.common.command.Command");
        Object command = Proxy.newProxyInstance(commandClass.getClassLoader(),
                new Class<?>[] {commandClass}, new InvocationHandler() {
                    @Override
                    public Object invoke(Object proxy, Method method, Object[] args)
                            throws Throwable {
                        String name = method.getName();
                        if ("execute".equals(name)) {
                            body.run();
                            return null;
                        }
                        if ("canExecute".equals(name)) {
                            return Boolean.TRUE;
                        }
                        if ("getResult".equals(name) || "getAffectedObjects".equals(name)) {
                            return Collections.emptyList();
                        }
                        if ("getLabel".equals(name)) {
                            return "Studio UI test setup";
                        }
                        if ("getDescription".equals(name) || "getToolTipText".equals(name)) {
                            return "";
                        }
                        if ("chain".equals(name)) {
                            return args == null || args.length == 0 ? null : args[0];
                        }
                        if ("equals".equals(name)) {
                            return proxy == args[0];
                        }
                        if ("hashCode".equals(name)) {
                            return System.identityHashCode(proxy);
                        }
                        if ("toString".equals(name)) {
                            return "StudioUiTestCommand";
                        }
                        return null;
                    }
                });
        Class.forName("org.eclipse.emf.common.command.CommandStack")
                .getMethod("execute", commandClass).invoke(stack, command);
    }

    // --- activity page handling ------------------------------------------

    /**
     * Selects *activity* in the outline and returns its property page with the
     * General tab active. The page remembers the last active tab across
     * activities, and the Properties view occasionally stays attached to a
     * previous part, so the whole selection is retried.
     */
    private Widget openActivityPage(SWTWorkbenchBot bot, String activity) {
        AssertionError last = null;
        long deadline = System.currentTimeMillis() + 180000;
        while (System.currentTimeMillis() < deadline) {
            activateProcessEditor(bot);
            selectInOutline(bot, activity);
            sleep(1500);
            SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
            properties.show();
            try {
                Widget root = activityPropertiesRoot(properties.getWidget(), activity);
                selectTab(root, "General");
                return activityPropertiesRoot(properties.getWidget(), activity);
            } catch (AssertionError e) {
                last = e;
                System.out.println("[ui-test] property page retry for " + activity + ": "
                        + e.getMessage());
                sleep(2000);
            }
        }
        throw last;
    }

    /** Brings the demo process editor to the front. */
    private void activateProcessEditor(SWTWorkbenchBot bot) {
        for (SWTBotEditor editor : bot.editors()) {
            if (editor.getTitle().startsWith("MainProcess")) {
                editor.show();
                return;
            }
        }
    }

    /** The property-page root of *activity*, re-resolved after a tab switch. */
    private Widget propertiesRoot(SWTWorkbenchBot bot, String activity) {
        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        return activityPropertiesRoot(properties.getWidget(), activity);
    }

    // --- tab handling -----------------------------------------------------

    /**
     * Selects a property-page tab by (mnemonic-stripped) label prefix. The
     * property page tabs are custom-drawn TabbedPropertyList elements, not an
     * SWT tab folder (see CustomTabUiTest).
     */
    private void selectTab(final Widget root, final String label) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            Boolean selected = inUi(new UiCall<Boolean>() {
                @Override
                public Boolean call() {
                    for (Control control : collectControls(root)) {
                        if (!control.getClass().getSimpleName().equals("TabbedPropertyList")) {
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
                                Object tabItem = item.getClass().getMethod("getTabItem")
                                        .invoke(item);
                                Object text = tabItem.getClass().getMethod("getText")
                                        .invoke(tabItem);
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
        fail("Property tab not found: " + label + "; widgets: " + describeWidgets(root));
    }

    // --- shared-resource wizard / editor discovery ------------------------

    private void selectProjectFolderOrProject(SWTWorkbenchBot bot, String projectPrefix,
            String folderPrefix) {
        SWTBotView view = bot.viewById("org.eclipse.ui.navigator.ProjectExplorer");
        view.show();
        SWTBotTree tree = view.bot().tree();
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            SWTBotTreeItem project = findItem(tree, projectPrefix);
            if (project != null) {
                project.expand();
                SWTBotTreeItem folder = findItem(project, folderPrefix);
                if (folder != null) {
                    folder.select();
                    return;
                }
                project.select();
                return;
            }
            sleep(500);
        }
        fail("Project not found in Project Explorer: " + projectPrefix);
    }

    private SWTBotTreeItem findItem(SWTBotTree tree, String prefix) {
        for (SWTBotTreeItem item : tree.getAllItems()) {
            if (item.getText().startsWith(prefix)) {
                return item;
            }
        }
        return null;
    }

    private SWTBotTreeItem findItem(SWTBotTreeItem parent, String prefix) {
        for (SWTBotTreeItem item : parent.getItems()) {
            if (item.getText().startsWith(prefix)) {
                return item;
            }
        }
        return null;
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
        StringBuilder report = new StringBuilder();
        for (Shell shell : shellsOf(display)) {
            report.append("\nSHELL \"").append(titleOf(shell)).append("\" ")
                    .append(collectControls(shell).size()).append(" controls\n");
            int shown = 0;
            for (Control control : collectControls(shell)) {
                String text = textOf(control).replace('\n', ' ').replace('\r', ' ');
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

    // --- sections ---------------------------------------------------------

    private void ensureSection(final Widget root, final String title) {
        long deadline = System.currentTimeMillis() + 30000;
        Control section = null;
        while (section == null && System.currentTimeMillis() < deadline) {
            section = findSection(root, title);
            if (section == null) {
                sleep(500);
            }
        }
        assertNotNull("Section missing: " + title + "; widgets: " + describeWidgets(root),
                section);
        if (!isExpanded(section)) {
            setExpanded(section, true);
            sleep(500);
        }
    }

    private Control findSection(final Widget root, final String title) {
        return inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                for (Control control : collectControls(root)) {
                    if (control.getClass().getName()
                            .equals("org.eclipse.ui.forms.widgets.Section")
                            && title.equals(textOf(control))
                            && effectivelyVisible(control)) {
                        return control;
                    }
                }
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

    // --- row visibility ---------------------------------------------------

    /**
     * Asserts the row of a field is visible or hidden. visibleWhen hides the
     * row composite (or the label), so the check walks the parent chain of the
     * label/hyperlink found for the field.
     */
    private void assertRowVisible(Widget root, String labelPrefix, final boolean expected) {
        Control marker = findLabelLike(root, labelPrefix);
        assertNotNull("No label or link rendered for: " + labelPrefix
                + "; widgets: " + describeWidgets(root), marker);
        boolean visible = inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return effectivelyVisible(marker);
            }
        });
        assertEquals("Visibility of " + labelPrefix + " (parent chain: "
                        + parentChain(marker) + ")",
                expected, visible);
    }

    /** First Label/CLabel/hyperlink whose text starts with the prefix (any visibility). */
    private Control findLabelLike(Widget root, final String prefix) {
        return inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                for (Control control : collectControls(root)) {
                    String text = stripMnemonic(textOf(control));
                    boolean labelLike = control instanceof Label
                            || control.getClass().getSimpleName().endsWith("Hyperlink")
                            || control.getClass().getSimpleName().equals("CLabel");
                    if (labelLike && text.startsWith(prefix)) {
                        return control;
                    }
                }
                return null;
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

    // --- module property markers -----------------------------------------

    /**
     * Asserts every module-property-capable activity field is wrapped in an
     * AttributeBindingField and that its mode marker (a ToolBar item created by
     * BW's AttributeBindingFieldImpl) is present.
     */
    private void assertModulePropertyMarkers(Widget root, int minimum) {
        List<String> markers = inUi(new UiCall<List<String>>() {
            @Override
            public List<String> call() {
                List<String> found = new ArrayList<String>();
                for (Control control : collectControls(root)) {
                    if (!control.getClass().getName().contains("AttributeBindingField")
                            || control instanceof Label) {
                        continue;
                    }
                    List<String> tools = new ArrayList<String>();
                    for (Control child : collectControls(control)) {
                        if (!(child instanceof ToolBar)) {
                            continue;
                        }
                        for (ToolItem item : ((ToolBar) child).getItems()) {
                            String text = item.getText();
                            String tip = item.getToolTipText();
                            tools.add("ToolItem(text=\"" + text + "\", tooltip=\""
                                    + (tip == null ? "" : tip) + "\")");
                        }
                    }
                    found.add(control.getClass().getSimpleName() + tools);
                }
                return found;
            }
        });
        System.out.println("[ui-test] module property markers: " + markers);
        assertTrue("Expected at least " + minimum + " module-property fields; found "
                + markers + "; widgets: " + describeWidgets(root), markers.size() >= minimum);
        for (String marker : markers) {
            assertTrue("AttributeBindingField has no mode ToolItem: " + marker,
                    marker.contains("ToolItem("));
        }
    }

    // --- generic widget helpers ------------------------------------------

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
                    if (text.isEmpty() && tip.isEmpty()
                            && !(control instanceof Spinner)
                            && !(control instanceof Table)
                            && !(control instanceof CCombo)) {
                        continue;
                    }
                    if (text.length() > 60) {
                        text = text.substring(0, 60) + "...";
                    }
                    if (tip.length() > 60) {
                        tip = tip.substring(0, 60) + "...";
                    }
                    out.append(control.getClass().getSimpleName())
                            .append("(visible=").append(effectivelyVisible(control))
                            .append(", text=\"").append(text).append('"');
                    if (!tip.isEmpty()) {
                        out.append(", tooltip=\"").append(tip).append('"');
                    }
                    out.append(") ");
                    if (++shown >= 200) {
                        out.append("...");
                        break;
                    }
                }
                return out.toString();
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

    private String textInUi(final Control control) {
        return inUi(new UiCall<String>() {
            @Override
            public String call() {
                return textOf(control);
            }
        });
    }

    private void setTextWithModify(final Text text, final String value) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                text.setText(value);
                text.notifyListeners(SWT.Modify, new Event());
                return null;
            }
        });
    }

    private List<String> itemsOf(final CCombo combo) {
        return inUi(new UiCall<List<String>>() {
            @Override
            public List<String> call() {
                return Arrays.asList(combo.getItems());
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

    private CCombo waitForCombo(final Widget root, final String label, final String expected,
            long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        CCombo candidate = null;
        while (System.currentTimeMillis() < deadline) {
            candidate = findAfterLabel(root, CCombo.class, label);
            if (candidate != null && expected.equals(selectionOf(candidate))) {
                return candidate;
            }
            sleep(250);
        }
        throw new AssertionError("Combo after label \"" + label + "\" not selected as "
                + expected + " (was " + (candidate == null ? "<no widget>"
                        : selectionOf(candidate)) + ")");
    }

    private void setCombo(final CCombo combo, final String value) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                int index = combo.indexOf(value);
                if (index < 0) {
                    throw new AssertionError("Value not in combo: " + value
                            + "; items: " + Arrays.asList(combo.getItems()));
                }
                combo.select(index);
                combo.notifyListeners(SWT.Selection, new Event());
                combo.notifyListeners(SWT.Modify, new Event());
                return null;
            }
        });
        sleep(500);
    }

    private void setCombo(final Combo combo, final String value) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                int index = combo.indexOf(value);
                if (index < 0) {
                    throw new AssertionError("Value not in combo: " + value
                            + "; items: " + Arrays.asList(combo.getItems()));
                }
                combo.select(index);
                combo.notifyListeners(SWT.Selection, new Event());
                combo.notifyListeners(SWT.Modify, new Event());
                return null;
            }
        });
        sleep(500);
    }

    private void toggle(final Button button) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                button.setSelection(!button.getSelection());
                button.notifyListeners(SWT.Selection, new Event());
                return null;
            }
        });
        sleep(700);
    }

    private void click(final Button button) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                button.notifyListeners(SWT.Selection, new Event());
                return null;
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

    private int selectionOf(final Spinner spinner) {
        return inUi(new UiCall<Integer>() {
            @Override
            public Integer call() {
                return spinner.getSelection();
            }
        });
    }
}
