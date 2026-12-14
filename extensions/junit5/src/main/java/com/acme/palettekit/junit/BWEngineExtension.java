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
import java.util.Locale;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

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
 * <p>Tests run a suite with {@link #runSuite(Path, Path)}; that needs the
 * engine in BW test mode ({@code @BWEngineTest(testMode = true)}). A test that
 * checks what a process did (for example what it logged) can read the engine
 * log through {@link #engineLog()}.
 *
 * <p>On Windows the {@code palettekit} script is started through
 * {@code python} (or {@code -Dpalettekit.python}), and shutdown ends the whole
 * process tree, because ending only the launcher would leave the BW JVM
 * running and holding its port.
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
            terminateTree(process, 15);
            try {
                Files.deleteIfExists(configDir.resolve("console.log"));
            } catch (IOException ignored) {
                // best effort
            }
        }
    }

    /** The engine started by the running test class, for reading its log. */
    private static volatile EngineHandle current;

    /** {@code engine.log} of the engine the current test class started. */
    public static Path engineLog() {
        final EngineHandle handle = current;
        if (handle == null) {
            throw new IllegalStateException("no engine is running; annotate the class with @BWEngineTest");
        }
        return handle.configDir.resolve("engine.log");
    }

    /**
     * Ends {@code process} and everything it started. The launcher script runs the BW JVM as a
     * child, so on Windows (no SIGINT) ending only the launcher would orphan that JVM.
     */
    static void terminateTree(Process process, long graceSeconds) {
        final List<ProcessHandle> tree = process.descendants().collect(Collectors.toList());
        try {
            if (process.isAlive()) {
                if (isWindows()) {
                    tree.forEach(ProcessHandle::destroy);
                    process.destroy();
                } else {
                    // SIGINT makes the CLI terminate the BW JVM itself.
                    new ProcessBuilder("kill", "-INT", String.valueOf(process.pid()))
                            .start().waitFor();
                }
                if (!process.waitFor(graceSeconds, TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                }
            }
        } catch (Exception e) {
            process.destroyForcibly();
        }
        for (ProcessHandle child : tree) {
            if (child.isAlive()) {
                child.destroyForcibly();
            }
        }
    }

    static boolean isWindows() {
        return System.getProperty("os.name", "").toLowerCase(Locale.ROOT).contains("win");
    }

    /**
     * The command that runs the palettekit launcher. A bare script cannot be started by
     * ProcessBuilder on Windows, so it is run through {@code python} unless it is already a
     * {@code .exe}, {@code .cmd} or {@code .bat}.
     */
    static List<String> launcherCommand(String launcher, boolean windows, String python) {
        final List<String> command = new ArrayList<>();
        final String lower = launcher.toLowerCase(Locale.ROOT);
        if (windows && !(lower.endsWith(".exe") || lower.endsWith(".cmd") || lower.endsWith(".bat"))) {
            command.add(python == null || python.isEmpty() ? "python" : python);
        }
        command.add(launcher);
        return command;
    }

    /** Splits a whitespace separated argument string (as in {@code -Dbw.engine.args}). */
    static List<String> splitArgs(String value) {
        final List<String> out = new ArrayList<>();
        if (value != null) {
            for (String part : value.trim().split("\\s+")) {
                if (!part.isEmpty()) {
                    out.add(part);
                }
            }
        }
        return out;
    }

    /** The port from the annotation, else {@code -Dbw.port}, else 8090. */
    static int port(BWEngineTest config) {
        if (config.port() > 0) {
            return config.port();
        }
        return Integer.getInteger("bw.port", 8090);
    }

    @Override
    public void beforeAll(ExtensionContext context) throws Exception {
        final BWEngineTest config = findConfig(context);
        final Path configDir = Files.createTempDirectory("palettekit-junit-");

        final int port = port(config);
        System.setProperty("bw.port", String.valueOf(port));    // runSuite reads it
        final List<String> command = new ArrayList<>(launcherCommand(
                palettekit(config), isWindows(), System.getProperty("palettekit.python", "")));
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
        command.add(String.valueOf(port));
        command.add("--timeout");
        command.add(String.valueOf(config.timeout()));
        command.add("--config-dir");
        command.add(configDir.toString());
        command.add("--keep");
        if (config.testMode()) {
            command.add("--test-mode");
        }
        command.addAll(java.util.Arrays.asList(config.engineArgs()));
        command.addAll(splitArgs(System.getProperty("bw.engine.args", "")));

        final Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .redirectOutput(configDir.resolve("console.log").toFile())
                .start();
        final EngineHandle handle = new EngineHandle(process, configDir, port);
        context.getStore(NAMESPACE).put(HANDLE, handle);
        current = handle;

        try {
            waitForReady(process, configDir.resolve("engine.log"), config.timeout());
        } catch (Exception e) {
            handle.stop();
            context.getStore(NAMESPACE).remove(HANDLE);
            current = null;
            throw e;
        }
    }

    @Override
    public void afterAll(ExtensionContext context) {
        final EngineHandle handle = context.getStore(NAMESPACE).remove(HANDLE, EngineHandle.class);
        if (handle != null) {
            handle.stop();
            if (current == handle) {
                current = null;
            }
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
