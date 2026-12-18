package com.acme.bw.uishowcase.uitest;

import junit.framework.TestCase;

import org.eclipse.swt.widgets.Display;
import org.eclipse.swtbot.eclipse.finder.SWTWorkbenchBot;
import org.eclipse.swtbot.eclipse.finder.widgets.SWTBotView;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotShell;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTree;
import org.eclipse.swtbot.swt.finder.widgets.SWTBotTreeItem;
import org.eclipse.ui.PlatformUI;

/**
 * Shared plumbing for the Studio UI tests.
 *
 * <p>Tests use the JUnit 3 style ({@link TestCase}) because the SWTBot JUnit4
 * headless runner validates annotation-style classes with a JUnit loaded from
 * a different bundle classloader, which makes {@code @Test} methods invisible
 * at runtime. JUnit 3 style methods run through the JUnit 3 adapter instead.</p>
 *
 * <p>The SWTBot bot must be created on the UI thread: the headless runner
 * executes tests on a worker thread, and creating a {@code Display} there
 * violates Cocoa's main-thread restriction. Constructing the bot on the UI
 * thread caches the real Display in SWTBot, so later calls from the test
 * thread are safe.</p>
 */
public abstract class AbstractUiTest extends TestCase {

    private static boolean watchdogStarted;
    private static boolean fullScreenApplied;

    /**
     * Studio keeps non-daemon threads (MCP server, Git decorators) after the
     * workbench closes, so the test JVM would never exit on its own. Halt once
     * the UI is gone - the JUnit report is written before the workbench is
     * disposed - or after a hard deadline when a test hangs.
     */
    @Override
    protected void setUp() {
        if (!fullScreenApplied) {
            fullScreenApplied = true;
            maximizeWorkbench();
        }
        synchronized (AbstractUiTest.class) {
            if (watchdogStarted) {
                return;
            }
            watchdogStarted = true;
        }
        final Display display = PlatformUI.getWorkbench().getDisplay();
        final long timeoutMillis = Long.getLong("uitest.watchdog.seconds", 300L) * 1000L;
        Thread watchdog = new Thread("ui-test-watchdog") {
            @Override
            public void run() {
                long deadline = System.currentTimeMillis() + timeoutMillis;
                while (System.currentTimeMillis() < deadline && !display.isDisposed()) {
                    try {
                        Thread.sleep(500);
                    } catch (InterruptedException e) {
                        return;
                    }
                }
                Runtime.getRuntime().halt(0);
            }
        };
        watchdog.setDaemon(true);
        watchdog.start();
    }

    /**
     * Expand the Studio workbench window to the whole primary screen before
     * any assertion runs, so no view, section or option is clipped or scrolled
     * off-screen during discovery and assertions.
     */
    protected void maximizeWorkbench() {
        Display display = PlatformUI.getWorkbench().getDisplay();
        display.syncExec(new Runnable() {
            @Override
            public void run() {
                org.eclipse.swt.graphics.Rectangle area =
                        PlatformUI.getWorkbench().getDisplay().getPrimaryMonitor().getClientArea();
                for (org.eclipse.ui.IWorkbenchWindow window
                        : PlatformUI.getWorkbench().getWorkbenchWindows()) {
                    org.eclipse.swt.widgets.Shell shell = window.getShell();
                    shell.setBounds(area);
                    shell.layout(true, true);
                }
                System.out.println("[ui-test] workbench window expanded to " + area);
            }
        });
    }

    /**
     * The main Studio workbench shell. The headless workbench has no active
     * shell, so tests activate this one explicitly before using menus.
     */
    protected SWTBotShell workbenchShell(SWTWorkbenchBot bot) {
        for (SWTBotShell shell : bot.shells()) {
            if (shell.isVisible() && shell.getText().contains("TIBCO Business Studio")) {
                return shell;
            }
        }
        throw new AssertionError("Studio workbench shell not found");
    }

    /** A workbench bot whose Display was resolved on the UI thread. */
    protected SWTWorkbenchBot bot() {
        final Display display = PlatformUI.getWorkbench().getDisplay();
        final SWTWorkbenchBot[] botRef = new SWTWorkbenchBot[1];
        final Throwable[] error = new Throwable[1];
        display.syncExec(new Runnable() {
            @Override
            public void run() {
                try {
                    botRef[0] = new SWTWorkbenchBot();
                } catch (Throwable t) {
                    error[0] = t;
                }
            }
        });
        if (error[0] != null) {
            throw new AssertionError(error[0]);
        }
        return botRef[0];
    }

    /**
     * Selects a folder in Project Explorer. Item texts carry decorations
     * (for example "UIShowcaseDemo  [BW6 AppSpace]"), so match by prefix and
     * wait for the project to finish loading.
     */
    protected void selectProjectFolder(SWTWorkbenchBot bot, String projectPrefix,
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
            }
            try {
                Thread.sleep(500);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                break;
            }
        }
        throw new AssertionError("Project folder not found: " + projectPrefix + "/" + folderPrefix);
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
}
