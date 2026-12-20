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

    /**
     * Docs screenshots are captured only when {@code UITEST_CAPTURE=true} is
     * exported for the run; {@code UITEST_SHOTS_DIR} overrides the output
     * directory. Normal assertion runs never pay for image capture.
     */
    protected static boolean captureEnabled() {
        return Boolean.parseBoolean(System.getenv().getOrDefault("UITEST_CAPTURE",
                System.getProperty("uitest.capture", "false")));
    }

    private static java.io.File shotsDir() {
        String dir = System.getenv().getOrDefault("UITEST_SHOTS_DIR",
                System.getProperty("uitest.shots.dir",
                        System.getProperty("java.io.tmpdir") + "/ui-shots"));
        return new java.io.File(dir);
    }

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
    protected void maximizeWorkbench() {        Display display = PlatformUI.getWorkbench().getDisplay();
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
     * Prints *control* (a widget, or a shell with all its children) to a PNG
     * under {@code -Duitest.shots.dir} (default: the JVM temp dir +
     * {@code /ui-shots}). SWT's own print path runs on the UI thread and
     * captures exactly what the widget renders, so it works for docs images
     * without OS-level screen capture.
     */
    protected void saveScreenshot(final org.eclipse.swt.widgets.Control control, final String fileName) {
        final Display display = PlatformUI.getWorkbench().getDisplay();
        display.syncExec(new Runnable() {
            @Override
            public void run() {
                org.eclipse.swt.widgets.Control source = control;
                org.eclipse.swt.widgets.Control target = control;
                if (target instanceof org.eclipse.swt.widgets.Shell) {
                    // A shell that was never shown prints blank; use its most
                    // contentful child (the editor form) instead.
                    org.eclipse.swt.widgets.Control content = bestContentControl(target);
                    if (content != null) {
                        target = content;
                    }
                }
                org.eclipse.swt.graphics.Point size = target.getSize();
                if (size.x <= 0 || size.y <= 0) {
                    org.eclipse.swt.graphics.Rectangle bounds = target.getBounds();
                    size = new org.eclipse.swt.graphics.Point(bounds.width, bounds.height);
                }
                if (size.x <= 0 || size.y <= 0) {
                    // Some editors are represented by a shell that is never laid
                    // out in the headless run; print the most contentful child.
                    org.eclipse.swt.widgets.Control child = bestContentControl(target);
                    if (child != null) {
                        target = child;
                        size = child.getSize();
                    }
                }
                if (size.x <= 0 || size.y <= 0 || area(target) < MIN_PRINT_AREA) {
                    // The headless E4 renderer keeps the editor part at 0x0, so
                    // every widget reports empty bounds; lay the content form out
                    // at a concrete size so print() renders the real form.
                    org.eclipse.swt.widgets.Control forced = layoutForPrint(source);
                    if (forced != null) {
                        target = forced;
                        size = forced.getSize();
                    }
                }
                if (captureEnabled()) {
                    System.out.println("[ui-test] capture target: "
                            + target.getClass().getName() + " size=" + size
                            + " bounds=" + target.getBounds()
                            + " visible=" + target.getVisible());
                    dumpControlTree(target);
                }
                if (size.x <= 0 || size.y <= 0) {
                    System.out.println("[ui-test] screenshot skipped (empty size): " + fileName);
                    return;
                }
                org.eclipse.swt.graphics.Image image = new org.eclipse.swt.graphics.Image(
                        display, size.x, size.y);
                org.eclipse.swt.graphics.GC imageGc = new org.eclipse.swt.graphics.GC(image);
                try {
                    target.print(imageGc);
                } finally {
                    imageGc.dispose();
                }
                try {
                    java.io.File dir = shotsDir();
                    if (!dir.exists() && !dir.mkdirs()) {
                        throw new RuntimeException("Cannot create screenshot dir " + dir);
                    }
                    org.eclipse.swt.graphics.ImageLoader loader =
                            new org.eclipse.swt.graphics.ImageLoader();
                    loader.data = new org.eclipse.swt.graphics.ImageData[] {image.getImageData()};
                    try (java.io.OutputStream out = new java.io.FileOutputStream(
                            new java.io.File(dir, fileName))) {
                        loader.save(out, org.eclipse.swt.SWT.IMAGE_PNG);
                    }
                    System.out.println("[ui-test] screenshot saved: "
                            + new java.io.File(dir, fileName));
                } catch (java.io.IOException e) {
                    throw new RuntimeException("Cannot save screenshot " + fileName, e);
                } finally {
                    image.dispose();
                }
            }
        });
    }

    /**
     * Captures the workbench window from the screen with AWT {@code Robot}
     * (Windows) into the same directory as {@link #saveScreenshot}. Use it for
     * whole-window docs images; widget captures are sharper for single editors.
     */
    protected void saveScreen(final String fileName) {
        final int[][] bounds = new int[1][];
        Display display = PlatformUI.getWorkbench().getDisplay();
        display.syncExec(new Runnable() {
            @Override
            public void run() {
                org.eclipse.swt.graphics.Rectangle r =
                        PlatformUI.getWorkbench().getWorkbenchWindows()[0].getShell().getBounds();
                bounds[0] = new int[] {r.x, r.y, r.width, r.height};
            }
        });
        try {
            java.io.File dir = shotsDir();
            if (!dir.exists() && !dir.mkdirs()) {
                throw new RuntimeException("Cannot create screenshot dir " + dir);
            }
            java.io.File out = new java.io.File(dir, fileName);
            java.awt.Rectangle rect = new java.awt.Rectangle(
                    bounds[0][0], bounds[0][1], bounds[0][2], bounds[0][3]);
            java.awt.image.BufferedImage image =
                    new java.awt.Robot().createScreenCapture(rect);
            javax.imageio.ImageIO.write(image, "png", out);
            System.out.println("[ui-test] screen capture " + fileName
                    + " rect=" + bounds[0][0] + "," + bounds[0][1] + ","
                    + bounds[0][2] + "," + bounds[0][3]);
        } catch (Exception e) {
            System.out.println("[ui-test] screen capture failed: " + e);
        }
    }

    /**
     * The most useful control to print under *root* (a shell that was never
     * shown prints blank): the largest laid-out composite with at least five
     * input widgets, preferring a ScrolledComposite's content when it covers
     * at least half the area of the largest candidate.
     */
    private static org.eclipse.swt.widgets.Control bestContentControl(
            org.eclipse.swt.widgets.Control root) {
        java.util.List<org.eclipse.swt.widgets.Control> candidates =
                new java.util.ArrayList<org.eclipse.swt.widgets.Control>();
        java.util.ArrayDeque<org.eclipse.swt.widgets.Control> queue =
                new java.util.ArrayDeque<org.eclipse.swt.widgets.Control>();
        queue.add(root);
        while (!queue.isEmpty()) {
            org.eclipse.swt.widgets.Control c = queue.poll();
            org.eclipse.swt.graphics.Rectangle b = c.getBounds();
            if (c != root && b.width > 0 && b.height > 0 && inputWidgetCount(c) >= 5) {
                candidates.add(c);
            }
            if (c instanceof org.eclipse.swt.widgets.Composite) {
                for (org.eclipse.swt.widgets.Control child
                        : ((org.eclipse.swt.widgets.Composite) c).getChildren()) {
                    queue.add(child);
                }
            }
        }
        org.eclipse.swt.widgets.Control largest = null;
        for (org.eclipse.swt.widgets.Control c : candidates) {
            if (largest == null || area(c) > area(largest)) {
                largest = c;
            }
        }
        org.eclipse.swt.widgets.Control best = largest;
        if (largest != null) {
            for (org.eclipse.swt.widgets.Control c : candidates) {
                if (c.getParent() instanceof org.eclipse.swt.custom.ScrolledComposite
                        && area(c) * 2 >= area(largest)) {
                    best = c;
                    break;
                }
            }
            System.out.println("[ui-test] candidates: " + candidates.size()
                    + " largest=" + largest.getClass().getSimpleName() + " " + largest.getBounds()
                    + " chosen=" + best.getClass().getSimpleName() + " " + best.getBounds());
        } else {
            System.out.println("[ui-test] content control: none");
        }
        return best;
    }

    private static int area(org.eclipse.swt.widgets.Control c) {
        org.eclipse.swt.graphics.Rectangle b = c.getBounds();
        return b.width * b.height;
    }

    /** Captures smaller than this are slivers, not docs images. */
    private static final int MIN_PRINT_AREA = 40000;

    /**
     * The headless E4 renderer never lays out the editor part, so every widget
     * in it reports 0x0 bounds and a widget capture is a blank sliver. Pick
     * the deepest control with the most input widgets (the editor form), give
     * it a concrete size and lay it out, so {@code print()} renders the real
     * form. Returns {@code null} when the subtree holds no form worth printing.
     */
    private static org.eclipse.swt.widgets.Control layoutForPrint(
            org.eclipse.swt.widgets.Control root) {
        org.eclipse.swt.widgets.Control best = null;
        int bestCount = -1;
        int bestDepth = -1;
        org.eclipse.swt.widgets.Control bestForm = null;
        int bestFormCount = -1;
        int bestFormDepth = -1;
        java.util.ArrayDeque<org.eclipse.swt.widgets.Control> queue =
                new java.util.ArrayDeque<org.eclipse.swt.widgets.Control>();
        java.util.ArrayDeque<Integer> depths = new java.util.ArrayDeque<Integer>();
        queue.add(root);
        depths.add(0);
        while (!queue.isEmpty()) {
            org.eclipse.swt.widgets.Control c = queue.poll();
            int depth = depths.poll();
            int count = inputWidgetCount(c);
            if (count > bestCount || (count == bestCount && depth > bestDepth)) {
                bestCount = count;
                bestDepth = depth;
                best = c;
            }
            if (c.getClass().getSimpleName().equals("Form")) {
                if (count > bestFormCount || (count == bestFormCount && depth > bestFormDepth)) {
                    bestFormCount = count;
                    bestFormDepth = depth;
                    bestForm = c;
                }
            }
            if (c instanceof org.eclipse.swt.widgets.Composite) {
                for (org.eclipse.swt.widgets.Control child
                        : ((org.eclipse.swt.widgets.Composite) c).getChildren()) {
                    queue.add(child);
                    depths.add(depth + 1);
                }
            }
        }
        // The editor form beats an all-pane wrapper: the wrapper's widget count
        // includes the form plus every view, and printing it clips the form.
        org.eclipse.swt.widgets.Control chosen = best;
        if (bestForm != null && bestFormCount >= 5) {
            chosen = bestForm;
        }
        if (chosen == null || !(chosen instanceof org.eclipse.swt.widgets.Composite)) {
            System.out.println("[ui-test] layout-for-print: no content form in subtree");
            return null;
        }
        org.eclipse.swt.widgets.Composite form = (org.eclipse.swt.widgets.Composite) chosen;
        if (area(form) >= MIN_PRINT_AREA) {
            return form;
        }
        form.setBounds(0, 0, 1400, 1200);
        form.layout(true);
        int bottom = 0;
        for (org.eclipse.swt.widgets.Control child : form.getChildren()) {
            org.eclipse.swt.graphics.Rectangle b = child.getBounds();
            bottom = Math.max(bottom, b.y + b.height);
        }
        form.setBounds(0, 0, 1400, Math.max(bottom + 24, 240));
        form.layout(true);
        System.out.println("[ui-test] layout-for-print: " + form.getClass().getSimpleName()
                + " widgets=" + inputWidgetCount(form) + " size=" + form.getSize());
        return form;
    }

    /** Number of input widgets in *root*'s subtree (itself included). */
    private static int inputWidgetCount(org.eclipse.swt.widgets.Control root) {
        int count = 0;
        java.util.ArrayDeque<org.eclipse.swt.widgets.Control> queue =
                new java.util.ArrayDeque<org.eclipse.swt.widgets.Control>();
        queue.add(root);
        while (!queue.isEmpty()) {
            org.eclipse.swt.widgets.Control c = queue.poll();
            if (c instanceof org.eclipse.swt.widgets.Text
                    || c instanceof org.eclipse.swt.widgets.Button
                    || c instanceof org.eclipse.swt.widgets.Table
                    || c instanceof org.eclipse.swt.widgets.Tree
                    || c instanceof org.eclipse.swt.widgets.Spinner
                    || c instanceof org.eclipse.swt.widgets.DateTime
                    || c instanceof org.eclipse.swt.custom.CCombo
                    || c instanceof org.eclipse.swt.widgets.Combo) {
                count++;
            }
            if (c instanceof org.eclipse.swt.widgets.Composite) {
                for (org.eclipse.swt.widgets.Control child
                        : ((org.eclipse.swt.widgets.Composite) c).getChildren()) {
                    queue.add(child);
                }
            }
        }
        return count;
    }

    /** Debug aid: prints the laid-out widget tree under *root*, depth-limited. */
    private static void dumpControlTree(org.eclipse.swt.widgets.Control root) {
        final int maxLines = 80;
        int lines = 0;
        java.util.ArrayDeque<org.eclipse.swt.widgets.Control> queue =
                new java.util.ArrayDeque<org.eclipse.swt.widgets.Control>();
        java.util.ArrayDeque<Integer> depths = new java.util.ArrayDeque<Integer>();
        queue.add(root);
        depths.add(0);
        while (!queue.isEmpty() && lines < maxLines) {
            org.eclipse.swt.widgets.Control c = queue.poll();
            int depth = depths.poll();
            StringBuilder indent = new StringBuilder();
            for (int i = 0; i < depth; i++) {
                indent.append("  ");
            }
            System.out.println("[ui-test] tree " + indent
                    + c.getClass().getSimpleName() + " bounds=" + c.getBounds()
                    + " widgets=" + inputWidgetCount(c));
            lines++;
            if (depth < 4 && c instanceof org.eclipse.swt.widgets.Composite) {
                for (org.eclipse.swt.widgets.Control child
                        : ((org.eclipse.swt.widgets.Composite) c).getChildren()) {
                    queue.add(child);
                    depths.add(depth + 1);
                }
            }
        }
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

    /**
     * Normalizes the TIBCO-owned tracing tab name. BW 6.12 labels it
     * "Tags"; newer Studio versions call it "OTel Attributes". It is the
     * same platform tab, so exact tab-list assertions accept either name.
     */
    protected static java.util.List<String> normalizePlatformTabs(
            final java.util.List<String> tabs) {
        final java.util.List<String> normalized = new java.util.ArrayList<String>();
        for (String tab : tabs) {
            normalized.add("Tags".equals(tab) ? "OTel Attributes" : tab);
        }
        return normalized;
    }
}
