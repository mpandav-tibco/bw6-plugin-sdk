package com.acme.palettekit.junit;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.extension.BeforeAllCallback;
import org.junit.jupiter.api.extension.ExtensionConfigurationException;
import org.junit.jupiter.api.extension.ExtensionContext;

/**
 * JUnit 5 extension backing {@link BWEngineTest}.
 *
 * It shells out to {@code palettekit engine}; the engine itself owns BW runtime
 * assembly, start-up, test execution and teardown.
 */
public class BWEngineExtension implements BeforeAllCallback {

    @Override
    public void beforeAll(ExtensionContext context) throws Exception {
        final BWEngineTest config = findConfig(context);
        final List<String> command = new ArrayList<>();
        command.add(config.palettekit());
        command.add("engine");
        if (!config.bwHome().isEmpty()) {
            command.add("--bw-home");
            command.add(config.bwHome());
        }
        if (!config.workspace().isEmpty()) {
            command.add("--workspace");
            command.add(config.workspace());
            command.add("--studio-launch");
        }
        for (String app : config.apps()) {
            command.add("--app");
            command.add(app);
        }
        if (!config.suite().isEmpty()) {
            command.add("--suite-xml");
            command.add(config.suite());
        }
        if (!config.reportOut().isEmpty()) {
            command.add("--report-out");
            command.add(config.reportOut());
        }
        command.add("--port");
        command.add(String.valueOf(config.port()));
        command.add("--timeout");
        command.add(String.valueOf(config.timeout()));

        final Process process = new ProcessBuilder(command).inheritIO().start();
        final int exit = process.waitFor();
        if (exit != 0) {
            throw new AssertionError("palettekit engine failed with exit code " + exit
                    + ": " + String.join(" ", command));
        }
    }

    private BWEngineTest findConfig(ExtensionContext context) {
        BWEngineTest config = context.getRequiredTestClass().getAnnotation(BWEngineTest.class);
        if (config == null && context.getTestMethod().isPresent()) {
            config = context.getRequiredTestMethod().getAnnotation(BWEngineTest.class);
        }
        if (config == null) {
            throw new ExtensionConfigurationException("@BWEngineTest is required");
        }
        return config;
    }
}
