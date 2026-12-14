package com.acme.palettekit.junit;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.extension.AfterAllCallback;
import org.junit.jupiter.api.extension.BeforeAllCallback;
import org.junit.jupiter.api.extension.ExtensionConfigurationException;
import org.junit.jupiter.api.extension.ExtensionContext;

/**
 * JUnit 5 extension backing {@link BWEngineTest}.
 *
 * <p>{@code @BeforeAll} starts {@code palettekit engine ... --keep} as a
 * background process and waits for the application-ready marker in
 * {@code engine.log}. {@code @AfterAll} sends SIGINT (so the CLI runs its own
 * shutdown path and stops the BW JVM) and force-kills the process if needed.
 *
 * <p>Tests run a suite with {@link #runSuite(Path, Path)}.
 */
public class BWEngineExtension implements BeforeAllCallback, AfterAllCallback {

    private static final ExtensionContext.Namespace NAMESPACE =
            ExtensionContext.Namespace.create(BWEngineExtension.class);
    private static final String HANDLE = "engine";

    private static final String READY_TOKEN = "TIBCO-THOR-FRWK-300006";
    private static final String READY_TEXT = "Started BW Application";

    /** Running engine process + its generated configuration directory. */
    static final class EngineHandle {
        final Process process;
        final Path configDir;
        final int port;

        EngineHandle(Process process, Path configDir, int port) {
            this.process = process;
            this.configDir = configDir;
            this.port = port;
        }

        void stop() {
            if (!process.isAlive()) {
                return;
            }
            try {
                if (System.getProperty("os.name", "").toLowerCase().contains("win")) {
                    process.destroy();
                } else {
                    // SIGINT makes the CLI terminate the BW JVM itself.
                    new ProcessBuilder("kill", "-INT", String.valueOf(process.pid()))
                            .start().waitFor();
                }
                if (!process.waitFor(15, java.util.concurrent.TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                }
            } catch (Exception e) {
                process.destroyForcibly();
            }
            try {
                Files.deleteIfExists(configDir.resolve("console.log"));
            } catch (IOException ignored) {
                // best effort
            }
        }
    }

    @Override
    public void beforeAll(ExtensionContext context) throws Exception {
        final BWEngineTest config = findConfig(context);
        final Path configDir = Files.createTempDirectory("palettekit-junit-");

        final List<String> command = new ArrayList<>();
        command.add(palettekit(config));
        command.add("engine");
        final String bwHome = resolve(config.bwHome(), "bw.home");
        if (!bwHome.isEmpty()) {
            command.add("--bw-home");
            command.add(bwHome);
        }
        final String workspace = resolve(config.workspace(), "bw.workspace");
        if (!workspace.isEmpty()) {
            command.add("--workspace");
            command.add(workspace);
            command.add("--studio-launch");
        }
        for (String app : apps(config)) {
            command.add("--app");
            command.add(app);
        }
        command.add("--port");
        command.add(String.valueOf(config.port()));
        command.add("--timeout");
        command.add(String.valueOf(config.timeout()));
        command.add("--config-dir");
        command.add(configDir.toString());
        command.add("--keep");

        final Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .redirectOutput(configDir.resolve("console.log").toFile())
                .start();
        final EngineHandle handle = new EngineHandle(process, configDir, config.port());
        context.getStore(NAMESPACE).put(HANDLE, handle);

        try {
            waitForReady(process, configDir.resolve("engine.log"), config.timeout());
        } catch (Exception e) {
            handle.stop();
            context.getStore(NAMESPACE).remove(HANDLE);
            throw e;
        }
    }

    @Override
    public void afterAll(ExtensionContext context) {
        final EngineHandle handle = context.getStore(NAMESPACE).remove(HANDLE, EngineHandle.class);
        if (handle != null) {
            handle.stop();
        }
    }

    /** POST a BW test-suite XML to the running engine and write the report. */
    public static String runSuite(Path suite, Path reportOut) throws Exception {
        final int port = Integer.getInteger("bw.port", 8090);
        final HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(30)).build();
        final URI base = URI.create("http://localhost:" + port + "/bwut");
        client.send(HttpRequest.newBuilder(base.resolve("/bwut/tests/enabledebug")).GET().build(),
                HttpResponse.BodyHandlers.ofString());
        final HttpRequest request = HttpRequest.newBuilder(base.resolve("/bwut/tests/runtest"))
                .header("Content-Type", "application/xml")
                .timeout(Duration.ofMinutes(5))
                .POST(HttpRequest.BodyPublishers.ofFile(suite))
                .build();
        final HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());
        final String body = response.body() == null ? "" : response.body();
        if (reportOut != null) {
            if (reportOut.getParent() != null) {
                Files.createDirectories(reportOut.getParent());
            }
            Files.writeString(reportOut, body, StandardCharsets.UTF_8);
        }
        if (response.statusCode() != 200) {
            throw new AssertionError("BW test endpoint returned HTTP " + response.statusCode()
                    + ": " + body);
        }
        return body;
    }

    private static void waitForReady(Process process, Path engineLog, int timeoutSeconds)
            throws Exception {
        final long deadline = System.currentTimeMillis() + timeoutSeconds * 1000L;
        while (System.currentTimeMillis() < deadline) {
            if (!process.isAlive()) {
                throw new AssertionError("palettekit engine exited before the application was ready"
                        + " (see " + engineLog + ")");
            }
            if (Files.isRegularFile(engineLog)) {
                for (String line : Files.readAllLines(engineLog)) {
                    if (line.contains(READY_TOKEN) && line.contains(READY_TEXT)) {
                        return;
                    }
                }
            }
            Thread.sleep(250);
        }
        throw new AssertionError("application was not ready within " + timeoutSeconds
                + "s (see " + engineLog + ")");
    }

    private static BWEngineTest findConfig(ExtensionContext context) {
        BWEngineTest config = context.getRequiredTestClass().getAnnotation(BWEngineTest.class);
        if (config == null && context.getTestMethod().isPresent()) {
            config = context.getRequiredTestMethod().getAnnotation(BWEngineTest.class);
        }
        if (config == null) {
            throw new ExtensionConfigurationException("@BWEngineTest is required");
        }
        return config;
    }

    private static String palettekit(BWEngineTest config) {
        final String value = resolve(config.palettekit(), "palettekit.bin");
        return value.isEmpty() ? "palettekit" : value;
    }

    private static String[] apps(BWEngineTest config) {
        if (config.apps().length > 0) {
            return config.apps();
        }
        final String value = System.getProperty("bw.apps", "");
        return value.isEmpty() ? new String[0] : value.split(",");
    }

    private static String resolve(String annotationValue, String systemProperty) {
        if (annotationValue != null && !annotationValue.isEmpty()) {
            return annotationValue;
        }
        return System.getProperty(systemProperty, "");
    }
}
