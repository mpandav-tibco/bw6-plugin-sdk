package com.palettekit.swtbot.studio.tests;

import java.awt.Rectangle;
import java.awt.Robot;
import java.awt.Toolkit;
import java.awt.image.BufferedImage;
import java.nio.file.Files;
import java.nio.file.Path;

import javax.imageio.ImageIO;

import org.junit.rules.TestWatcher;
import org.junit.runner.Description;

/** Captures the desktop when a SWTBot test method fails. */
public final class Screenshots extends TestWatcher {

    @Override
    protected void failed(Throwable failure, Description description) {
        String name = description.getMethodName();
        if (name == null || name.isEmpty()) {
            name = "unknown";
        }
        try {
            capture(name);
        } catch (Throwable screenshotError) {
            System.out.println("[studio-ui] could not capture screenshot: " + screenshotError);
        }
    }

    public static void capture(String name) {
        try {
            Path directory = WorkspaceSupport.outputDir().resolve("screenshots");
            Files.createDirectories(directory);
            Rectangle screen = new Rectangle(Toolkit.getDefaultToolkit().getScreenSize());
            BufferedImage image = new Robot().createScreenCapture(screen);
            Path target = directory.resolve(name + ".png");
            ImageIO.write(image, "png", target.toFile());
            System.out.println("[studio-ui] screenshot: " + target);
        } catch (Throwable screenshotError) {
            System.out.println("[studio-ui] could not capture screenshot: " + screenshotError);
        }
    }
}
