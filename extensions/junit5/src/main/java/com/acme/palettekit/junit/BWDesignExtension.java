package com.acme.palettekit.junit;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Comparator;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.extension.AfterAllCallback;
import org.junit.jupiter.api.extension.BeforeAllCallback;
import org.junit.jupiter.api.extension.ExtensionConfigurationException;
import org.junit.jupiter.api.extension.ExtensionContext;

/**
 * JUnit 5 extension backing {@link BWDesignTest}.
 *
 * It shells out to BW's headless design console (bwdesign) - the same tool used
 * by palettekit - imports the projects and validates them.
 */
public class BWDesignExtension implements BeforeAllCallback, AfterAllCallback {

    private Path workspace;

    @Override
    public void beforeAll(ExtensionContext context) throws Exception {
        final BWDesignTest config = findConfig(context);
        final String bwHome = config.bwHome().isEmpty() ? System.getenv("BW_HOME") : config.bwHome();
        if (bwHome == null || bwHome.isEmpty()) {
            throw new ExtensionConfigurationException("BW_HOME is not set and bwHome was not provided");
        }

        final Path bin = Paths.get(bwHome, "bw", "6.12", "bin");
        Path executable = bin.resolve("bwdesign");
        if (!Files.isExecutable(executable)) {
            executable = bin.resolve("bwdesign.exe");
        }
        if (!Files.isExecutable(executable)) {
            throw new ExtensionConfigurationException("bwdesign not found under " + bin);
        }

        workspace = Files.createTempDirectory("palettekit-junit-");
        final String modules = config.modules().isEmpty() ? "" : " " + config.modules();
        final String commands = "system:import " + Paths.get(config.projects()).toAbsolutePath()
                + "\nsystem:validate" + modules + "\nexit\n";

        final ProcessBuilder builder = new ProcessBuilder(
                executable.toString(), "-data", workspace.toString(), "-silent");
        builder.directory(bin.toFile());
        builder.redirectErrorStream(true);
        final Process process = builder.start();
        try (OutputStream stdin = process.getOutputStream()) {
            stdin.write(commands.getBytes(StandardCharsets.UTF_8));
        }
        final String output = read(process.getInputStream());
        if (!process.waitFor(15, TimeUnit.MINUTES)) {
            process.destroyForcibly();
            throw new AssertionError("bwdesign timed out after 15 minutes");
        }
        if (process.exitValue() != 0 || output.contains("[ERROR]") || output.contains("task(s) failed")) {
            throw new AssertionError("BW design validation failed:\n" + output);
        }
    }

    @Override
    public void afterAll(ExtensionContext context) throws Exception {
        if (workspace == null) {
            return;
        }
        try (var paths = Files.walk(workspace)) {
            paths.sorted(Comparator.reverseOrder()).forEach(p -> {
                try {
                    Files.deleteIfExists(p);
                } catch (Exception ignored) {
                    // best effort
                }
            });
        }
    }

    private BWDesignTest findConfig(ExtensionContext context) {
        BWDesignTest config = context.getRequiredTestClass().getAnnotation(BWDesignTest.class);
        if (config == null && context.getTestMethod().isPresent()) {
            config = context.getRequiredTestMethod().getAnnotation(BWDesignTest.class);
        }
        if (config == null) {
            throw new ExtensionConfigurationException("@BWDesignTest is required");
        }
        return config;
    }

    private String read(InputStream in) throws Exception {
        final ByteArrayOutputStream out = new ByteArrayOutputStream();
        final byte[] buffer = new byte[8192];
        int n;
        while ((n = in.read(buffer)) != -1) {
            out.write(buffer, 0, n);
        }
        return out.toString("UTF-8");
    }
}
