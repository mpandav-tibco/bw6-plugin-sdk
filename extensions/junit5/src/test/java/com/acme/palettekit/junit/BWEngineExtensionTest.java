package com.acme.palettekit.junit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Path;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

/** Unit tests of the extension itself; no BW installation needed. */
class BWEngineExtensionTest {

    @BWEngineTest
    static class Defaults { }

    @BWEngineTest(port = 18090)
    static class Explicit { }

    @Test
    void windowsRunsAScriptThroughPython() {
        assertEquals(List.of("python", "C:/repo/bin/palettekit"),
                BWEngineExtension.launcherCommand("C:/repo/bin/palettekit", true, ""));
        assertEquals(List.of("py", "C:/repo/bin/palettekit"),
                BWEngineExtension.launcherCommand("C:/repo/bin/palettekit", true, "py"));
    }

    @Test
    void windowsRunsExecutablesAndBatchFilesDirectly() {
        for (String launcher : new String[] { "C:/repo/bin/palettekit.cmd", "C:/x/pk.BAT", "C:/x/pk.exe" }) {
            assertEquals(List.of(launcher), BWEngineExtension.launcherCommand(launcher, true, "python"));
        }
    }

    @Test
    void otherPlatformsRunTheLauncherAsIs() {
        assertEquals(List.of("/repo/bin/palettekit"),
                BWEngineExtension.launcherCommand("/repo/bin/palettekit", false, "python"));
    }

    @Test
    void engineArgumentsAreSplitOnWhitespace() {
        assertEquals(List.of("--test-mode", "--custom-args-file", "a.txt"),
                BWEngineExtension.splitArgs("  --test-mode   --custom-args-file\ta.txt "));
        assertEquals(List.of(), BWEngineExtension.splitArgs(""));
        assertEquals(List.of(), BWEngineExtension.splitArgs(null));
    }

    @Test
    void portComesFromTheAnnotationThenThePropertyThenTheDefault() {
        final String previous = System.getProperty("bw.port");
        try {
            System.clearProperty("bw.port");
            assertEquals(18090, BWEngineExtension.port(Explicit.class.getAnnotation(BWEngineTest.class)));
            assertEquals(8090, BWEngineExtension.port(Defaults.class.getAnnotation(BWEngineTest.class)));
            System.setProperty("bw.port", "18123");
            assertEquals(18123, BWEngineExtension.port(Defaults.class.getAnnotation(BWEngineTest.class)));
            assertEquals(18090, BWEngineExtension.port(Explicit.class.getAnnotation(BWEngineTest.class)));
        } finally {
            if (previous == null) {
                System.clearProperty("bw.port");
            } else {
                System.setProperty("bw.port", previous);
            }
        }
    }

    /** Parent that starts a long-lived child and waits, like palettekit does with the BW JVM. */
    public static final class Parent {
        public static void main(String[] args) throws Exception {
            new ProcessBuilder(args[0], "-cp", args[1], Sleeper.class.getName()).inheritIO().start();
            Thread.sleep(600_000);
        }
    }

    public static final class Sleeper {
        public static void main(String[] args) throws Exception {
            Thread.sleep(600_000);
        }
    }

    @Test
    void terminateTreeEndsTheChildProcessToo() throws Exception {
        final String java = Path.of(System.getProperty("java.home"), "bin", "java").toString();
        final String classpath = System.getProperty("java.class.path");
        final Process parent = new ProcessBuilder(java, "-cp", classpath, Parent.class.getName(), java, classpath)
                .redirectErrorStream(true).start();
        Optional<ProcessHandle> child = Optional.empty();
        for (int i = 0; i < 100 && child.isEmpty(); i++) {
            child = parent.children().findFirst();
            Thread.sleep(100);
        }
        assertTrue(child.isPresent(), "the parent never started its child");
        final ProcessHandle handle = child.get();
        BWEngineExtension.terminateTree(parent, 5);
        for (int i = 0; i < 50 && handle.isAlive(); i++) {
            Thread.sleep(100);
        }
        assertFalse(parent.isAlive(), "launcher still running");
        assertFalse(handle.isAlive(), "child process was left running");
    }
}
