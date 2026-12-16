package com.acme.bw.filesplit.palette.filesplit.runtime;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.nio.charset.StandardCharsets;

import com.acme.bw.filesplit.palette.filesplit.model.filesplit.CallApi;
import com.acme.bw.filesplit.sharedresource.httpconnection.runtime.HTTPConnectionResource;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the CallApi activity - YOURS to edit.
 *
 * Calls an HTTP endpoint: the host/port/TLS settings come from the bound
 * HTTPConnection shared resource (the {@code httpConnection} field below),
 * the path and method come from this activity's properties, and the response
 * status/body are returned as output. A non-2xx status is returned as output
 * (the process decides what it means); only a call that cannot be made at all
 * (connection refused, timeout, ...) raises a typed fault.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (CallApiInput, CallApiOutput) and all BW plumbing live in
 * the generated CallApiActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getHttpConnection()  - HTTP Connection
 *   activityConfig.getPath()  - Path
 *   activityConfig.getMethod()  - Method
 */
public class CallApiSynchronousActivity<N> extends CallApiActivityBase<N> {

    @Property
    public CallApi activityConfig;

    /** The shared resource picked in this activity's resource property; injected by BW. */
    @Property(name = "HttpConnection")
    public HTTPConnectionResource httpConnection;

    @Override
    protected CallApiOutput execute(final CallApiInput input) throws Exception {
        if (httpConnection == null) {
            throw new IllegalStateException(
                    "No HTTP Connection shared resource is bound to this activity; "
                    + "create one in the BW project and pick it in the General tab");
        }
        final String method = activityConfig == null || activityConfig.getMethod() == null
                ? "GET" : activityConfig.getMethod();
        final String path = activityConfig == null || activityConfig.getPath() == null
                ? "/orders" : activityConfig.getPath();
        final String scheme = httpConnection.getUseTls() ? "https" : "http";
        final String basePath = httpConnection.getBasePath() == null ? "/" : httpConnection.getBasePath();
        final String url = scheme + "://" + httpConnection.getHost() + ":" + httpConnection.getPort()
                + joinPath(basePath, path);

        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) URI.create(url).toURL().openConnection();
            connection.setRequestMethod(method);
            connection.setConnectTimeout(httpConnection.getTimeoutMs());
            connection.setReadTimeout(httpConnection.getTimeoutMs());
            if (input.getRequestBody() != null
                    && ("POST".equalsIgnoreCase(method) || "PUT".equalsIgnoreCase(method))) {
                connection.setDoOutput(true);
                connection.getOutputStream().write(input.getRequestBody().getBytes(StandardCharsets.UTF_8));
            }
            final int status = connection.getResponseCode();
            final InputStream stream = status >= 400 ? connection.getErrorStream() : connection.getInputStream();
            final CallApiOutput output = new CallApiOutput();
            output.setStatusCode(status);
            output.setResponseBody(stream == null ? "" : readAll(stream));
            return output;
        } catch (final java.io.IOException e) {
            final CallApiFault fault = new CallApiFault();
            fault.setErrorCode("HTTP_ERROR");
            fault.setErrorMessage("Call to " + url + " failed: " + e.getMessage());
            throw new CallApiFaultException(fault.getErrorCode(), fault.getErrorMessage(), fault, e);
        } finally {
            if (connection != null) {
                connection.disconnect();
            }
        }
    }

    private static String joinPath(final String basePath, final String path) {
        final String base = basePath.endsWith("/") ? basePath.substring(0, basePath.length() - 1) : basePath;
        return base + (path.startsWith("/") ? path : "/" + path);
    }

    private static String readAll(final InputStream stream) throws java.io.IOException {
        final ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        final byte[] chunk = new byte[8192];
        int read;
        while ((read = stream.read(chunk)) != -1) {
            buffer.write(chunk, 0, read);
        }
        return new String(buffer.toByteArray(), StandardCharsets.UTF_8);
    }
}
