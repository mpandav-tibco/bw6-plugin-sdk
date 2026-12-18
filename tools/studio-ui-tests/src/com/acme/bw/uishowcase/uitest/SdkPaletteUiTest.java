package com.acme.bw.uishowcase.uitest;

import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.core.resources.IFile;
import org.eclipse.core.resources.IProject;
import org.eclipse.core.resources.IResource;
import org.eclipse.core.resources.IResourceVisitor;
import org.eclipse.core.resources.ResourcesPlugin;
import org.eclipse.core.runtime.CoreException;
import org.eclipse.jface.wizard.IWizard;
import org.eclipse.jface.wizard.WizardDialog;
import org.eclipse.swt.custom.CCombo;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Spinner;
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
import org.eclipse.ui.IWorkbenchPage;
import org.eclipse.ui.IWorkbenchWizard;
import org.eclipse.ui.PlatformUI;
import org.eclipse.ui.ide.IDE;
import org.eclipse.ui.wizards.IWizardDescriptor;

/**
 * Verifies the sdk-palette example in Studio: the ApiConnection shared-resource
 * editor (baseUrl/apiKey/timeout), the five activity editors with their
 * General-tab properties, the Advanced tab of ReceiveEvent and TransformOrder,
 * property tab switching, and the module-property marker on a property.
 */
public class SdkPaletteUiTest extends ActivityEditorUiTest {

    private static final String PROJECT = "AcmeConnectDemo";
    private static final String SR_WIZARD_ID =
            "com.acme.bw.connect.sharedresource.apiconnection.design.wizard";
    private static final String SR_EDITOR_ID =
            "com.acme.bw.connect.sharedresource.apiconnection.design.editor.ApiConnectionEditor";
    private static final String SR_TYPE_NS =
            "http://ns.acme.com/bw/palette/connect/sharedresource/apiconnection";

    public void testSharedResourceAndActivityEditors() {
        SWTWorkbenchBot bot = bot();

        // --- ApiConnection shared-resource editor -------------------------
        Widget srRoot = createSharedResource(bot);
        waitForLabel(srRoot, "Base Url", 60000);
        System.out.println("[ui-test] ApiConnection labels: " + labelTexts(srRoot));

        assertNotNull("Base Url label missing",
                findLabelStartingWith(srRoot, "Base Url"));
        assertNotNull("Api Key label missing",
                findLabelStartingWith(srRoot, "Api Key"));
        assertNotNull("Timeout label missing",
                findLabelStartingWith(srRoot, "Timeout"));

        Text baseUrl = findAfterLabel(srRoot, Text.class, "Base Url");
        assertNotNull("Base Url control missing", baseUrl);
        assertEquals("Base Url default", "http://localhost:8080", textInUi(baseUrl));
        Text apiKey = findAfterLabel(srRoot, Text.class, "Api Key");
        assertNotNull("Api Key control missing", apiKey);
        assertEquals("Api Key default", "", textInUi(apiKey));
        Spinner timeout = findAfterLabel(srRoot, Spinner.class, "Timeout");
        assertNotNull("Timeout spinner missing", timeout);
        assertEquals("Timeout default", 30000, spinnerValueOf(timeout));

        // The SR fields are module-property capable: each binding field has
        // the module-property toolbar.
        assertModulePropertyMarkers(srRoot, 3);
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) srRoot,
                    "sdk-palette-sr-editor.png");
        }

        // --- activity editors -------------------------------------------
        openProcessEditor(bot);
        expandOutline(bot);
        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");

        // ReceiveEvent: API Connection + Topic, Advanced: Sequence Key +
        // Custom Job Id, and back to General (tab switching).
        Widget root = openActivity(bot, properties, "ReceiveEvent");
        assertApiConnection(root);
        Text topic = findAfterLabel(root, Text.class, "Topic");
        assertNotNull("ReceiveEvent Topic control missing; labels: "
                + labelTexts(root), topic);
        assertEquals("ReceiveEvent Topic default", "demo", textInUi(topic));

        root = selectActivityTab(properties, "ReceiveEvent", "Advanced");
        assertVisibleLabel(root, "Sequence Key");
        assertNotNull("ReceiveEvent Sequence Key control missing",
                findAfterLabel(root, Text.class, "Sequence Key"));
        assertVisibleLabel(root, "Custom Job Id");
        assertNotNull("ReceiveEvent Custom Job Id control missing",
                findAfterLabel(root, Text.class, "Custom Job Id"));

        root = selectActivityTab(properties, "ReceiveEvent", "General");
        assertVisibleLabel(root, "Topic");
        Text topicAgain = findAfterLabel(root, Text.class, "Topic");
        assertNotNull("Topic control missing after tab round trip", topicAgain);
        assertEquals("Topic value after tab round trip", "demo", textInUi(topicAgain));

        // TransformOrder: API Connection + Strict mode (checked), Advanced:
        // Retry Count "3".
        root = openActivity(bot, properties, "TransformOrder");
        assertApiConnection(root);
        Button strictMode = findAfterLabel(root, Button.class, "Strict mode");
        assertNotNull("TransformOrder Strict mode checkbox missing; labels: "
                + labelTexts(root), strictMode);
        assertTrue("Strict mode default must be checked", selectionOf(strictMode));

        root = selectActivityTab(properties, "TransformOrder", "Advanced");
        assertVisibleLabel(root, "Retry Count");
        Text retryCount = findAfterLabel(root, Text.class, "Retry Count");
        assertNotNull("Retry Count control missing", retryCount);
        assertEquals("Retry Count default", "3", textInUi(retryCount));

        // LookupCustomer, SendRequest, InvokeAsync: API Connection.
        for (String activity : new String[] {"LookupCustomer", "SendRequest",
                "InvokeAsync"}) {
            root = openActivity(bot, properties, activity);
            assertApiConnection(root);
        }

        // --- module-property marker on an activity property -------------
        root = openActivity(bot, properties, "ReceiveEvent");
        Text topicControl = findAfterLabel(root, Text.class, "Topic");
        assertNotNull("Topic control missing", topicControl);
        Control wrapper = ancestorWithClass(topicControl, "AttributeBindingField");
        System.out.println("[ui-test] Topic module-property wrapper: "
                + (wrapper == null ? "<none>" : wrapper.getClass().getName()));
        assertNotNull("Topic is not wrapped in an AttributeBindingField", wrapper);
        List<String> topicTools = toolItemsOf(wrapper);
        System.out.println("[ui-test] Topic module-property tools: " + topicTools);
        assertTrue("Topic module-property marker missing; tools: " + topicTools,
                topicTools.toString().contains("Create a Module property"));

        // The resource picker is module-property capable as well.
        Control resourceControl = findAnyAfterLabel(root, "API Connection",
                Text.class, CCombo.class, Button.class);
        assertNotNull("API Connection control missing", resourceControl);
        Control resourceWrapper = ancestorWithClass(resourceControl,
                "AttributeBindingField");
        assertNotNull("API Connection picker is not wrapped in an AttributeBindingField",
                resourceWrapper);
    }

    // --- activity page handling ------------------------------------------

    /** Selects *activity*, ensures General is shown and returns its page. */
    private Widget openActivity(SWTWorkbenchBot bot, SWTBotView properties,
            String activity) {
        AssertionError last = null;
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                selectInOutline(bot, activity);
                sleep(2500);
                properties.show();
                Widget root = activityPropertiesRoot(properties.getWidget(), activity);
                selectTab(root, "General");
                return activityPropertiesRoot(properties.getWidget(), activity);
            } catch (AssertionError e) {
                last = e;
                System.out.println("[ui-test] retrying " + activity + " after: "
                        + e.getMessage());
            }
        }
        throw last;
    }

    /** Switches *activity*'s property page to *tab* and returns the page. */
    private Widget selectActivityTab(SWTBotView properties, String activity,
            String tab) {
        Widget root = activityPropertiesRoot(properties.getWidget(), activity);
        selectTab(root, tab);
        return activityPropertiesRoot(properties.getWidget(), activity);
    }

    private void assertApiConnection(Widget root) {
        assertVisibleLabel(root, "API Connection");
        Control picker = findAnyAfterLabel(root, "API Connection",
                Text.class, CCombo.class, Button.class);
        assertNotNull("API Connection picker control missing; labels: "
                + labelTexts(root), picker);
        assertNotNull("API Connection resource browse button missing",
                findButtonByTooltip(root, "Choose/Create Default Resource"));
    }

    private void assertVisibleLabel(Widget root, String label) {
        long deadline = System.currentTimeMillis() + 30000;
        while (System.currentTimeMillis() < deadline) {
            if (findVisibleLabelStartingWith(root, label) != null) {
                return;
            }
            sleep(500);
        }
        throw new AssertionError("Visible label not rendered: " + label
                + "; labels: " + labelTexts(root));
    }

    // --- shared-resource creation ----------------------------------------

    /**
     * Creates the ApiConnection shared resource with the wizard registered
     * under {@link #SR_WIZARD_ID} and returns this palette's editor.
     *
     * <p>Several installed palettes (inheritance, sdk-palette) register a
     * shared resource with the same "API Connection" display name and the same
     * file extension, so the generic New wizard tree and the default editor
     * association cannot tell them apart; the wizard and the editor are
     * therefore opened by their extension ids.</p>
     */
    private Widget createSharedResource(SWTWorkbenchBot bot) {
        selectProjectFolder(bot, PROJECT, "Resources");
        openWizard(SR_WIZARD_ID);
        SWTBotShell wizard = waitForShellContaining(bot, "API Connection", 60000);
        assertNotNull("API Connection wizard shell did not open", wizard);
        for (int i = 0; i < 10; i++) {
            if (wizard.bot().button("&Finish").isEnabled()) {
                wizard.bot().button("&Finish").click();
                break;
            }
            wizard.bot().button("Next >").click();
            sleep(1000);
        }
        sleep(6000);
        closeErrorShell(bot);

        IFile file = sharedResourceFile();
        assertNotNull("Shared resource file was not created", file);
        String content;
        try {
            content = new String(java.nio.file.Files.readAllBytes(
                    file.getLocation().toFile().toPath()), StandardCharsets.UTF_8);
        } catch (java.io.IOException e) {
            throw new AssertionError(e);
        }
        System.out.println("[ui-test] created " + file.getFullPath());
        assertTrue("Created shared resource has an unexpected type: " + file,
                content.contains(SR_TYPE_NS));

        for (SWTBotEditor editor : bot.editors()) {
            if (editor.getTitle().toLowerCase().contains("apiconnection")) {
                editor.close();
                sleep(1000);
            }
        }
        openEditor(file, SR_EDITOR_ID);
        return editorRoot(bot, "ApiConnection");
    }

    private void openWizard(final String wizardId) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                IWizardDescriptor descriptor = PlatformUI.getWorkbench()
                        .getNewWizardRegistry().findWizard(wizardId);
                if (descriptor == null) {
                    throw new AssertionError("Wizard not registered: " + wizardId);
                }
                try {
                    IWizard wizard = descriptor.createWizard();
                    if (wizard instanceof IWorkbenchWizard) {
                        ((IWorkbenchWizard) wizard).init(PlatformUI.getWorkbench(),
                                (org.eclipse.jface.viewers.IStructuredSelection)
                                        PlatformUI.getWorkbench()
                                                .getActiveWorkbenchWindow()
                                                .getSelectionService().getSelection());
                    }
                    WizardDialog dialog = new WizardDialog(
                            PlatformUI.getWorkbench().getActiveWorkbenchWindow().getShell(),
                            wizard);
                    dialog.setBlockOnOpen(false);
                    dialog.open();
                } catch (CoreException e) {
                    throw new AssertionError(e);
                }
                return null;
            }
        });
    }

    private void openEditor(final IFile file, final String editorId) {
        inUi(new UiCall<Void>() {
            @Override
            public Void call() {
                try {
                    IWorkbenchPage page = PlatformUI.getWorkbench()
                            .getActiveWorkbenchWindow().getActivePage();
                    IDE.openEditor(page, file, editorId, true);
                } catch (org.eclipse.ui.PartInitException e) {
                    throw new AssertionError(e);
                }
                return null;
            }
        });
    }

    private IFile sharedResourceFile() {
        IProject project = ResourcesPlugin.getWorkspace().getRoot().getProject(PROJECT);
        final IFile[] found = new IFile[1];
        try {
            project.getFolder("Resources").accept(new IResourceVisitor() {
                @Override
                public boolean visit(IResource resource) {
                    if (resource instanceof IFile
                            && resource.getName().endsWith(".apiconnectionResource")) {
                        found[0] = (IFile) resource;
                        return false;
                    }
                    return true;
                }
            });
        } catch (CoreException e) {
            throw new AssertionError(e);
        }
        return found[0];
    }

    private SWTBotShell waitForShellContaining(SWTWorkbenchBot bot, String part,
            long timeoutMillis) {
        long deadline = System.currentTimeMillis() + timeoutMillis;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotShell shell : bot.shells()) {
                if (shell.isVisible() && shell.getText().contains(part)) {
                    System.out.println("[ui-test] wizard shell: " + shell.getText());
                    return shell;
                }
            }
            sleep(500);
        }
        return null;
    }

    private void closeErrorShell(SWTWorkbenchBot bot) {
        for (SWTBotShell shell : bot.shells()) {
            if (shell.isVisible() && shell.getText().toLowerCase().contains("error")) {
                System.out.println("[ui-test] closing error shell: " + shell.getText());
                shell.close();
                sleep(500);
            }
        }
    }

    private SWTBotEditor waitForEditor(SWTWorkbenchBot bot, String titlePart) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            for (SWTBotEditor editor : bot.editors()) {
                if (editor.getTitle().toLowerCase()
                        .contains(titlePart.toLowerCase())) {
                    System.out.println("[ui-test] editor: " + editor.getTitle());
                    return editor;
                }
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

    private Widget editorRoot(SWTWorkbenchBot bot, String titlePart) {
        SWTBotEditor editor = waitForEditor(bot, titlePart);
        editor.show();
        sleep(1500);
        return editor.getWidget();
    }

    // --- outline handling -------------------------------------------------

    /** Expands every outline item once so later selections are stable. */
    private void expandOutline(SWTWorkbenchBot bot) {
        SWTBotView outline = bot.viewById("org.eclipse.ui.views.ContentOutline");
        outline.show();
        expand(outline.bot().tree().getAllItems(), 0);
    }

    private void expand(SWTBotTreeItem[] items, int depth) {
        if (depth > 5) {
            return;
        }
        for (SWTBotTreeItem item : items) {
            try {
                item.expand();
                expand(item.getItems(), depth + 1);
            } catch (RuntimeException e) {
                // Leaf.
            }
        }
    }

    // --- module property markers -----------------------------------------

    /**
     * Asserts every module-property-capable field is wrapped in an
     * AttributeBindingField and that its marker toolbar has items.
     */
    private void assertModulePropertyMarkers(Widget root, int minimum) {
        List<String> markers = inUi(new UiCall<List<String>>() {
            @Override
            public List<String> call() {
                List<String> found = new ArrayList<String>();
                for (Control control : collectControls(root)) {
                    if (!control.getClass().getName().contains("AttributeBindingField")
                            || control instanceof org.eclipse.swt.widgets.Label) {
                        continue;
                    }
                    List<String> tools = new ArrayList<String>();
                    for (Control child : collectControls(control)) {
                        if (!(child instanceof ToolBar)) {
                            continue;
                        }
                        for (ToolItem item : ((ToolBar) child).getItems()) {
                            tools.add("ToolItem(text=\"" + item.getText() + "\", tooltip=\""
                                    + (item.getToolTipText() == null ? ""
                                            : item.getToolTipText())
                                    + "\")");
                        }
                    }
                    found.add(control.getClass().getSimpleName() + tools);
                }
                return found;
            }
        });
        System.out.println("[ui-test] module property markers: " + markers);
        assertTrue("Expected at least " + minimum + " module-property fields; found "
                + markers, markers.size() >= minimum);
        for (String marker : markers) {
            assertTrue("AttributeBindingField has no marker ToolItem: " + marker,
                    marker.contains("ToolItem("));
        }
    }

    private List<String> toolItemsOf(final Control control) {
        return inUi(new UiCall<List<String>>() {
            @Override
            public List<String> call() {
                List<String> tools = new ArrayList<String>();
                for (Control child : collectControls(control)) {
                    if (child instanceof ToolBar) {
                        for (ToolItem item : ((ToolBar) child).getItems()) {
                            tools.add(item.getToolTipText() == null ? ""
                                    : item.getToolTipText());
                        }
                    }
                }
                return tools;
            }
        });
    }

    // --- widget helpers ---------------------------------------------------

    private Control ancestorWithClass(final Control control, final String part) {
        return inUi(new UiCall<Control>() {
            @Override
            public Control call() {
                Control current = control.getParent();
                while (current != null) {
                    if (current.getClass().getSimpleName().contains(part)) {
                        return current;
                    }
                    current = current.getParent();
                }
                return null;
            }
        });
    }

    private Control findAnyAfterLabel(Widget root, String labelPrefix,
            Class<? extends Control>... types) {
        for (Class<? extends Control> type : types) {
            Control match = findAfterLabel(root, type, labelPrefix);
            if (match != null) {
                return match;
            }
        }
        return null;
    }

    private Button findButtonByTooltip(final Widget root, final String tooltip) {
        return inUi(new UiCall<Button>() {
            @Override
            public Button call() {
                for (Control control : collectControls(root)) {
                    if (control instanceof Button && tooltip.equals(
                            control.getToolTipText() == null ? ""
                                    : control.getToolTipText().trim())) {
                        return (Button) control;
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

    // --- tab handling -----------------------------------------------------

    /**
     * Selects a property-page tab by (mnemonic-stripped) label prefix; the
     * activity property page uses the custom-drawn TabbedPropertyList.
     */
    private void selectTab(final Widget root, final String label) {
        long deadline = System.currentTimeMillis() + 60000;
        while (System.currentTimeMillis() < deadline) {
            Boolean selected = inUi(new UiCall<Boolean>() {
                @Override
                public Boolean call() {
                    for (Control control : collectControls(root)) {
                        if (control.getClass().getSimpleName().equals("TabbedPropertyList")) {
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
}
