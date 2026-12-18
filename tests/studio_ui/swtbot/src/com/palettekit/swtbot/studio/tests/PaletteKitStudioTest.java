package com.palettekit.swtbot.studio.tests;

import java.util.Arrays;
import java.util.List;

import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Control;
import org.eclipse.swt.widgets.Label;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Table;
import org.eclipse.swt.widgets.Text;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotButton;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotCheckBox;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotSpinner;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotText;
import org.eclipse.ui.IEditorPart;
import org.junit.AfterClass;
import org.junit.BeforeClass;
import org.junit.Rule;
import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

/**
 * Studio UI tests for the generated PaletteKit sections, driven through
 * SWTBot against a cached copy of the Business Studio installation.
 *
 * <p>Kit 01 (ui-showcase) checks the RunShowcase activity Properties view and
 * the ShowcaseClient shared resource editor, including the generated
 * Test Connection sections, value editing, save/reopen persistence.
 * Kit 04 (inheritance) checks the merged FetchOrder/SubmitOrder properties,
 * the Advanced tab contents and the module-property picker.</p>
 */
public class PaletteKitStudioTest {

    private static final String UI_SHOWCASE_MAIN =
            "UIShowcaseDemo/Processes/uishowcasedemo/MainProcess.bwp";
    private static final String UI_SHOWCASE_CLIENT =
            "UIShowcaseDemo/Resources/uishowcasedemo/ShowcaseClient.showcaseclientResource";
    private static final String INHERIT_TOOLS_MAIN =
            "InheritToolsDemo/Processes/inherittoolsdemo/MainProcess.bwp";

    @Rule
    public Screenshots screenshots = new Screenshots();

    private static SWTWorkbenchBot bot;

    @BeforeClass
    public static void openStudio() throws Exception {
        bot = new SWTWorkbenchBot();
        SWTBotShell main = StudioUi.findMainShell(bot, 180000);
        assertNotNull("Main Studio shell not found", main);
        StudioUi.closeIntro();
        bot.sleep(3000);
        StudioUi.importProjects("UIShowcaseDemo", "UIShowcaseDemo.application",
                "InheritToolsDemo", "InheritToolsDemo.application");
        bot.sleep(3000);
    }

    @AfterClass
    public static void closeStudio() throws Exception {
        if (bot == null) {
            return;
        }
        try {
            SWTBotShell main = StudioUi.findMainShell(bot, 5000);
            if (main != null) {
                main.close();
                long deadline = System.currentTimeMillis() + 60000;
                while (StudioUi.findMainShell(bot, 1000) != null
                        && System.currentTimeMillis() < deadline) {
                    bot.sleep(250);
                }
            }
        } catch (Exception e) {
            System.out.println("[studio-ui] teardown warning: " + e);
        }
    }

    @Test
    public void uiShowcaseActivityProperties() throws Exception {
        IEditorPart editor = StudioUi.openEditor(UI_SHOWCASE_MAIN);
        bot.sleep(2000);
        assertNotNull("RunShowcase activity not found in the process diagram",
                StudioUi.selectActivity(editor, "RunShowcase"));
        bot.sleep(3000);

        Control properties = StudioUi.propertiesControl();
        assertNotNull("Properties view is not showing a tabbed property page", properties);

        for (String label : new String[] {"Showcase Client:", "Config File:", "Working Directory:",
                "Run At:", "Headers:", "Target Activity:"}) {
            assertNotNull("Missing property label " + label + " (labels: "
                    + StudioUi.visibleLabelTexts(properties) + ")",
                    StudioUi.findLabel(properties, label));
        }

        Text configFile = StudioUi.textFieldAfterLabel(properties, "Config File:");
        assertNotNull("Config File text field", configFile);
        assertEquals("config.json", StudioUi.textOf(configFile));

        Text workingDirectory = StudioUi.textFieldAfterLabel(properties, "Working Directory:");
        assertNotNull("Working Directory text field", workingDirectory);
        assertEquals("output", StudioUi.textOf(workingDirectory));

        Table headers = StudioUi.descendants(properties, Table.class).get(0);
        assertEquals(Arrays.asList("Name", "Value", "Retries", "Enabled"),
                StudioUi.tableColumns(headers));

        Button testConnection = StudioUi.findButton(properties, "Test Connection");
        assertNotNull("RunShowcase Test Connection button", testConnection);
        Thread clicker = new Thread(() -> new SWTBotButton(testConnection).click());
        clicker.start();
        SWTBotShell dialog = StudioUi.waitForShell(bot, "Button clicked", 30000);
        assertNotNull("Test Connection information dialog", dialog);
        assertEquals("The Test Connection button was clicked.",
                dialog.bot().label("The Test Connection button was clicked.").getText());
        dialog.bot().button("OK").click();
        clicker.join(30000);
        assertFalse("Test Connection button click did not return", clicker.isAlive());
    }

    @Test
    public void uiShowcaseClientEditor() throws Exception {
        IEditorPart editor = StudioUi.openEditor(UI_SHOWCASE_CLIENT);
        bot.sleep(3000);
        Control form = StudioUi.editorControl(editor);
        assertNotNull("ShowcaseClient editor control", form);

        for (String header : new String[] {"Connection", "TLS", "Advanced", "Tags",
                "Diagnostics", "Test Connection"}) {
            assertNotNull("Missing section " + header + " (labels: "
                    + StudioUi.visibleLabelTexts(form) + ")",
                    StudioUi.findLabel(form, header));
        }

        Text endpoint = StudioUi.textFieldAfterLabel(form, "Endpoint:");
        assertNotNull("Endpoint field", endpoint);
        assertEquals("https://api.example.com", StudioUi.textOf(endpoint));

        Spinner port = StudioUi.spinnerAfterLabel(form, "Port:");
        assertNotNull("Port spinner", port);
        assertEquals(443, StudioUi.selectionOf(port));

        Spinner retries = StudioUi.spinnerAfterLabel(form, "Retries:");
        assertNotNull("Retries spinner", retries);
        assertEquals(3, StudioUi.selectionOf(retries));

        Button useTls = StudioUi.buttonAfterLabel(form, "Use TLS:");
        assertNotNull("Use TLS checkbox", useTls);
        assertTrue("Use TLS should start checked", StudioUi.selectionOf(useTls));

        Button testConnection = StudioUi.findButton(form, "Test Connection");
        assertNotNull("ShowcaseClient Test Connection button", testConnection);
        Label result = StudioUi.resultLabel(testConnection);
        assertNotNull("Test Connection result label", result);
        assertEquals("", StudioUi.textOf(result));

        // Empty endpoint: the generated section reports the tester failure.
        new SWTBotText(endpoint).setText("");
        new SWTBotButton(testConnection).click();
        StudioUi.waitUntil(bot, "empty endpoint result", 30000,
                () -> StudioUi.textOf(result).startsWith("Failed: Endpoint is empty."));

        // Valid localhost:8443: the tester makes no network call.
        new SWTBotText(endpoint).setText("http://localhost");
        new SWTBotSpinner(port).setSelection(8443);
        new SWTBotSpinner(retries).setSelection(5);
        new SWTBotCheckBox(useTls).click();
        assertFalse("Use TLS should be unchecked", StudioUi.selectionOf(useTls));
        new SWTBotButton(testConnection).click();
        StudioUi.waitUntil(bot, "valid endpoint result", 30000,
                () -> StudioUi.textOf(result).equals("OK: Endpoint configuration is valid: "
                        + "localhost:8443 (no network call was made)."));

        // Save, close and reopen: edited values must persist.
        StudioUi.runOnUiThread(() -> editor.doSave(new org.eclipse.core.runtime.NullProgressMonitor()));
        bot.sleep(2000);
        StudioUi.runOnUiThread(() -> editor.getSite().getPage().closeEditor(editor, false));
        bot.sleep(2000);

        IEditorPart reopened = StudioUi.openEditor(UI_SHOWCASE_CLIENT);
        bot.sleep(3000);
        Control formAgain = StudioUi.editorControl(reopened);
        assertNotNull("Reopened ShowcaseClient editor control", formAgain);
        Text endpointAgain = StudioUi.textFieldAfterLabel(formAgain, "Endpoint:");
        assertEquals("http://localhost", StudioUi.textOf(endpointAgain));
        Spinner portAgain = StudioUi.spinnerAfterLabel(formAgain, "Port:");
        assertEquals(8443, StudioUi.selectionOf(portAgain));
        Spinner retriesAgain = StudioUi.spinnerAfterLabel(formAgain, "Retries:");
        assertEquals(5, StudioUi.selectionOf(retriesAgain));
        Button useTlsAgain = StudioUi.buttonAfterLabel(formAgain, "Use TLS:");
        assertFalse("Use TLS should persist unchecked", StudioUi.selectionOf(useTlsAgain));
    }

    @Test
    public void inheritToolsActivityProperties() throws Exception {
        IEditorPart editor = StudioUi.openEditor(INHERIT_TOOLS_MAIN);
        bot.sleep(2000);

        assertNotNull("FetchOrder activity not found in the process diagram",
                StudioUi.selectActivity(editor, "FetchOrder"));
        bot.sleep(3000);
        StudioUi.selectTab("General");
        bot.sleep(1000);

        Control properties = StudioUi.propertiesControl();
        assertNotNull("Properties view is not showing a tabbed property page", properties);
        assertNotNull("Missing API Connection label",
                StudioUi.findLabel(properties, "API Connection:"));
        assertNotNull("Missing Endpoint label", StudioUi.findLabel(properties, "Endpoint:"));
        assertNotNull("Missing Retries label", StudioUi.findLabel(properties, "Retries:"));
        assertEquals("https://example.com",
                StudioUi.textOf(StudioUi.textFieldAfterLabel(properties, "Endpoint:")));
        assertEquals(3,
                StudioUi.selectionOf(StudioUi.spinnerAfterLabel(properties, "Retries:")));

        List<String> pickerItems = StudioUi.comboItems(
                StudioUi.fieldAfterLabel(properties, "API Connection:"));
        assertTrue("API Connection picker items " + pickerItems,
                pickerItems.contains("ApiConnectionProperty"));
        assertTrue("API Connection picker items " + pickerItems,
                pickerItems.contains("ApiConnectionProperty1"));
        assertEquals("ApiConnectionProperty", StudioUi.comboText(
                StudioUi.fieldAfterLabel(properties, "API Connection:")));

        StudioUi.selectTab("Advanced");
        bot.sleep(1000);
        properties = StudioUi.propertiesControl();
        assertNotNull("Missing Timeout label",
                StudioUi.findLabel(properties, "Timeout (seconds):"));
        assertEquals(Arrays.asList(60), StudioUi.visibleSpinnerValues(properties));
        assertNull("Advanced tab must not show Endpoint",
                StudioUi.findLabel(properties, "Endpoint:"));
        assertNull("Advanced tab must not show Retries",
                StudioUi.findLabel(properties, "Retries:"));

        // SubmitOrder inherits the same sections with its own defaults.
        assertNotNull("SubmitOrder activity not found in the process diagram",
                StudioUi.selectActivity(editor, "SubmitOrder"));
        bot.sleep(3000);
        StudioUi.selectTab("General");
        bot.sleep(1000);
        properties = StudioUi.propertiesControl();
        assertEquals("https://example.com",
                StudioUi.textOf(StudioUi.textFieldAfterLabel(properties, "Endpoint:")));
        assertEquals(5,
                StudioUi.selectionOf(StudioUi.spinnerAfterLabel(properties, "Retries:")));
        List<String> submitPickerItems = StudioUi.comboItems(
                StudioUi.fieldAfterLabel(properties, "API Connection:"));
        assertTrue("API Connection picker items " + submitPickerItems,
                submitPickerItems.contains("ApiConnectionProperty"));
        assertTrue("API Connection picker items " + submitPickerItems,
                submitPickerItems.contains("ApiConnectionProperty1"));
        assertEquals("ApiConnectionProperty1", StudioUi.comboText(
                StudioUi.fieldAfterLabel(properties, "API Connection:")));

        StudioUi.selectTab("Advanced");
        bot.sleep(1000);
        properties = StudioUi.propertiesControl();
        assertNotNull("Missing Timeout label",
                StudioUi.findLabel(properties, "Timeout (seconds):"));
        assertEquals(Arrays.asList(30), StudioUi.visibleSpinnerValues(properties));
        assertNull("Advanced tab must not show Endpoint",
                StudioUi.findLabel(properties, "Endpoint:"));
        assertNull("Advanced tab must not show Retries",
                StudioUi.findLabel(properties, "Retries:"));
    }
}
