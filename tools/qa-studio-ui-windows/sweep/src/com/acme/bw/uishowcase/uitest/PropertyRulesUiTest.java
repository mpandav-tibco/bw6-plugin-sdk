package com.acme.bw.uishowcase.uitest;

import org.eclipse.swt.custom.CCombo;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Combo;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotCCombo;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotCheckBox;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotCombo;

/**
 * Verifies the property-rules example in Studio: visibleWhen/requiredWhen on
 * the auth fields and enabledWhen on the proxy host, driven from the General
 * tab of the FetchData activity.
 */
public class PropertyRulesUiTest extends ActivityEditorUiTest {

    public void testConditionalRulesOnActivityProperties() {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        selectInOutline(bot, "FetchData");
        sleep(3000);

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        properties.show();
        Widget root = activityPropertiesRoot(properties.getWidget(), "FetchData");
        waitForLabel(root, "Auth Type", 60000);
        System.out.println("[ui-test] labels: " + labelTexts(root));

        // Default NONE: credentials hidden, proxy host disabled.
        assertNull("Username hidden by default",
                findVisibleLabelStartingWith(root, "Username"));
        assertNull("Password hidden by default",
                findVisibleLabelStartingWith(root, "Password"));
        Button useProxy = findAfterLabel(root, Button.class, "Use Proxy");
        assertNotNull("Use Proxy checkbox missing", useProxy);
        assertFalse("Use Proxy default", selectionOf(useProxy));
        // Proxy Host is a text control.
        org.eclipse.swt.widgets.Text proxyText = findAfterLabel(
                root, org.eclipse.swt.widgets.Text.class, "Proxy Host");
        assertNotNull("Proxy Host missing", proxyText);
        assertFalse("Proxy Host disabled without proxy", enabledOf(proxyText));

        setCombo(root, "Auth Type", "BASIC");
        assertNotNull("Username shown for BASIC",
                findVisibleLabelStartingWith(root, "Username"));
        assertNotNull("Username required marker",
                findVisibleLabelStartingWith(root, "Username *"));
        assertNotNull("Password shown for BASIC",
                findVisibleLabelStartingWith(root, "Password"));
        assertNotNull("Password required marker",
                findVisibleLabelStartingWith(root, "Password *"));

        setCombo(root, "Auth Type", "NONE");
        assertNull("Username hidden again",
                findVisibleLabelStartingWith(root, "Username"));
        assertNull("Password hidden again",
                findVisibleLabelStartingWith(root, "Password"));

        new SWTBotCheckBox(useProxy).click();
        sleep(500);
        assertTrue("Proxy Host enabled with proxy", enabledOf(proxyText));
        if (captureEnabled()) {
            saveScreenshot((org.eclipse.swt.widgets.Control) root, "property-rules.png");
        }
    }

    /** Sets a combo found after a label, whatever combo flavour it is. */
    private void setCombo(Widget root, String label, String value) {
        CCombo ccombo = findAfterLabel(root, CCombo.class, label);
        if (ccombo != null) {
            new SWTBotCCombo(ccombo).setSelection(value);
            return;
        }
        Combo combo = findAfterLabel(root, Combo.class, label);
        if (combo != null) {
            new SWTBotCombo(combo).setSelection(value);
            return;
        }
        throw new AssertionError("No combo after label: " + label);
    }

    private boolean enabledOf(final org.eclipse.swt.widgets.Control control) {
        return inUi(new UiCall<Boolean>() {
            @Override
            public Boolean call() {
                return control.getEnabled();
            }
        });
    }
}
