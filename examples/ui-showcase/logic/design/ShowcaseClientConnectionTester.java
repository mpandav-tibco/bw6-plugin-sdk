package com.acme.bw.uishowcase.sharedresource.showcaseclient.design.sections;

import com.acme.bw.uishowcase.sharedresource.showcaseclient.showcaseclient.ShowcaseClient;

/**
 * Design-time connection tester for the ShowcaseClient shared resource.
 *
 * <p>This file is yours: PaletteKit created it once under
 * {@code logic/design/} and never overwrites it. The generated
 * test-connection section creates a new instance on every click and runs
 * {@link #test} on a background thread with the typed ShowcaseClient model
 * object, then shows the returned result. This trivial tester validates the
 * configured endpoint and port; it makes no network call.</p>
 *
 * <p>It lives in the design bundle only and must not depend on the runtime
 * bundle.</p>
 */
public class ShowcaseClientConnectionTester {

    public TestResult test(ShowcaseClient config) throws Exception {
        if (config == null) {
            return new TestResult(false, "No ShowcaseClient configuration is available.");
        }
        String endpoint = config.getEndpoint();
        if (endpoint == null || endpoint.trim().isEmpty()) {
            return new TestResult(false, "Endpoint is empty.");
        }
        java.net.URI uri;
        try {
            uri = new java.net.URI(endpoint.trim());
        } catch (java.net.URISyntaxException e) {
            return new TestResult(false, "Endpoint is not a valid URI: " + endpoint);
        }
        if (uri.getHost() == null) {
            return new TestResult(false, "Endpoint has no host: " + endpoint);
        }
        int port = config.getPort();
        if (port <= 0 || port > 65535) {
            return new TestResult(false, "Port is out of range (1-65535): " + port);
        }
        return new TestResult(true, "Endpoint configuration is valid: "
                + uri.getHost() + ":" + port + " (no network call was made).");
    }
}
