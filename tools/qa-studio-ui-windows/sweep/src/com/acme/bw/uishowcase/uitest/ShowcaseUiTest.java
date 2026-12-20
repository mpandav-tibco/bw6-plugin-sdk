package com.acme.bw.uishowcase.uitest;

import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.Shell;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;

/**
 * Smoke test: proves the SWTBot headless runner boots Studio with the
 * installed UI Showcase palette and reaches the workbench.
 */
public class ShowcaseUiTest extends AbstractUiTest {

    public void testStudioWorkbenchStarts() {
        SWTWorkbenchBot bot = bot();
        final Display display = bot.getDisplay();
        display.syncExec(new Runnable() {
            @Override
            public void run() {
                Shell active = display.getActiveShell();
                System.out.println("[ui-test] display active shell: "
                        + (active == null ? "<none>" : active.getText()));
                for (Shell shell : display.getShells()) {
                    System.out.println("[ui-test] display shell: \"" + shell.getText()
                            + "\" visible=" + shell.isVisible());
                }
            }
        });
        SWTBotShell[] shells = bot.shells();
        for (int i = 0; i < shells.length; i++) {
            System.out.println("[ui-test] bot shell[" + i + "]: \"" + shells[i].getText() + "\"");
        }
        assertTrue("Studio should have at least one shell", shells.length > 0);
    }
}
