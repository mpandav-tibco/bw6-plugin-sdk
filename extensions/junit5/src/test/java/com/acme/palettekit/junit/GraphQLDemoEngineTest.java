package com.acme.palettekit.junit;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Path;

import org.junit.jupiter.api.Test;

/**
 * Example runtime test: starts the engine for the demo application, runs a
 * {@code .bwt} suite through {@code /bwut/tests/runtest} and checks the report.
 *
 * <p>The engine is configured through system properties so the test stays
 * machine independent:
 *
 * <pre>
 * -Dbw.home=&lt;TIBCO_HOME&gt; -Dbw.workspace=&lt;studio workspace&gt;
 * -Dbw.apps=&lt;module&gt;,&lt;application&gt; -Dbw.suite=&lt;suite XML&gt;
 * -Dpalettekit.bin=&lt;repo&gt;/bin/palettekit
 * </pre>
 */
@BWEngineTest(testMode = true)
class GraphQLDemoEngineTest {

    @Test
    void suiteRuns() throws Exception {
        final String suite = System.getProperty("bw.suite", "");
        assertFalse(suite.isEmpty(), "pass -Dbw.suite=<TestSuite XML>");
        final Path report = Path.of(System.getProperty("bw.report", "build/bw-report.xml"));
        final String xml = BWEngineExtension.runSuite(Path.of(suite), report);
        assertTrue(xml.contains("testSuiteResultDTO"), xml);
        assertFalse(xml.contains("<processFailures>1</processFailures>"), xml);
    }
}
