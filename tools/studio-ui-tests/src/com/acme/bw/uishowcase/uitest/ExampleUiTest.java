package com.acme.bw.uishowcase.uitest;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;

import org.eclipse.core.resources.ResourcesPlugin;
import org.eclipse.swt.widgets.Widget;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;

/**
 * Generic activity-editor check driven by the workspace's
 * {@code .ui-test/activities.txt}: one line per activity,
 * {@code Activity<TAB>Label<TAB>Label...}. For each activity it selects the
 * activity in the outline and asserts every declared General-tab property
 * label exists in the property page.
 */
public class ExampleUiTest extends ActivityEditorUiTest {

    public void testDeclaredActivityPropertyLabelsExist() throws Exception {
        SWTWorkbenchBot bot = bot();
        openProcessEditor(bot);
        List<String[]> rows = readActivities();
        assertFalse("activities.txt has no activity rows", rows.isEmpty());

        SWTBotView properties = bot.viewById("org.eclipse.ui.views.PropertySheet");
        for (String[] row : rows) {
            String activity = row[0];
            selectInOutline(bot, activity);
            sleep(1500);
            properties.show();
            Widget root = activityPropertiesRoot(properties.getWidget(), activity);
            for (int i = 1; i < row.length; i++) {
                String label = row[i];
                waitForLabel(root, label, 30000);
                assertNotNull("Label not rendered for activity " + activity + ": " + label
                                + "; labels: " + labelTexts(root),
                        findLabelStartingWith(root, label));
            }
            if (captureEnabled()) {
                saveScreenshot((org.eclipse.swt.widgets.Control) root,
                        activity + "-general.png");
            }
        }
    }

    /**
     * Reads {@code .ui-test/activities.txt} from the running workspace. Blank
     * lines and lines starting with {@code #} are ignored.
     */
    private List<String[]> readActivities() throws Exception {
        File workspace = ResourcesPlugin.getWorkspace().getRoot().getLocation().toFile();
        File config = new File(workspace, ".ui-test/activities.txt");
        assertTrue("Activity config missing: " + config, config.isFile());
        List<String[]> rows = new ArrayList<String[]>();
        for (String line : Files.readAllLines(config.toPath(), StandardCharsets.UTF_8)) {
            line = line.trim();
            if (line.isEmpty() || line.startsWith("#")) {
                continue;
            }
            rows.add(line.split("\t"));
        }
        return rows;
    }
}
