package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime;

import java.io.Serializable;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import org.genxdm.Model;
import org.genxdm.ProcessingContext;
import org.genxdm.io.FragmentBuilder;
import org.osgi.framework.BundleContext;
import org.osgi.framework.FrameworkUtil;
import org.osgi.framework.ServiceReference;

import com.tibco.bw.runtime.ActivityFault;
import com.tibco.bw.runtime.ActivityLifecycleFault;
import com.tibco.bw.runtime.ActivityRetryableFault;
import com.tibco.bw.runtime.AsyncActivity;
import com.tibco.bw.runtime.AsyncActivityController;
import com.tibco.bw.runtime.ProcessContext;
import com.tibco.bw.runtime.annotation.Property;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;
@@RESOURCE_IMPORT@@

/**
 * Asynchronous GraphQL request using a shared GraphQL Client resource.
 */
public class @@ACTIVITY_NAME@@AsynchronousActivity<N> extends AsyncActivity<N> implements @@PALETTE_UPPER@@Constants {

    private static final Map<String, GraphQLSupport.GraphQLResponse> RESULTS = new ConcurrentHashMap<String, GraphQLSupport.GraphQLResponse>();

    @Property
    public @@ACTIVITY_NAME@@ activityConfig;

    @Override
    public void init() throws ActivityLifecycleFault { super.init(); }

    @Override
    public void destroy() { super.destroy(); }

    @Override
    public void execute(final N input, final ProcessContext<N> processContext,
                        final AsyncActivityController controller)
            throws ActivityFault, ActivityRetryableFault {
        try {
            final ProcessingContext<N> pc = processContext.getXMLProcessingContext();
            final Model<N> model = pc.getModel();

            @@RESOURCE_CLASS@@ conn = resolveConnection();
            GraphQLSupport.Config cfg = toConfig(conn);
            GraphQLSupport.applyBwSslClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
            GraphQLSupport.applyHttpClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
            GraphQLSupport support = new GraphQLSupport(cfg);

            String query = childText(model, input, "query");
            String variablesJson = childText(model, input, "variablesJson");
            String op = childText(model, input, "operationName");
            if (op == null || op.trim().isEmpty()) op = activityConfig == null ? "" : safe(activityConfig.getOperationName());
            String headersJson = childText(model, input, "headersJson");
            int timeoutOverride = 0;
            try { timeoutOverride = activityConfig == null ? 0 : parseInt(activityConfig.getTimeoutMs()); } catch (Exception ignore) {}

            GraphQLSupport.GraphQLResponse response = support.execute(query, variablesJson, op, headersJson, timeoutOverride);
            if (isTrue(activityConfig == null ? "true" : activityConfig.getFailOnGraphQLErrors()) && response.hasErrors) {
                throw new ActivityFault(activityContext, "GRAPHQL_ERRORS", "GraphQL response contains errors", (Throwable) null);
            }

            final String id = UUID.randomUUID().toString();
            RESULTS.put(id, response);
            controller.setDone(id);
        } catch (ActivityFault af) {
            throw af;
        } catch (Exception e) {
            throw new ActivityFault(activityContext, "GRAPHQL_REQUEST_FAILED",
                    e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
        }
    }

    @Override
    public N postExecute(final Serializable jobId, final ProcessContext<N> processContext)
            throws ActivityFault {
        final GraphQLSupport.GraphQLResponse result = RESULTS.remove(String.valueOf(jobId));
        if (result == null) return null;
        return buildOutput(processContext.getXMLProcessingContext(), result);
    }

    @Override
    public void cancel(final ProcessContext<N> processContext) { }

    private GraphQLSupport.Config toConfig(@@RESOURCE_CLASS@@ conn) {
        GraphQLSupport.Config cfg = new GraphQLSupport.Config();
        if (conn == null) return cfg;
        cfg.scheme = safe(conn.getScheme());
        cfg.host = safe(conn.getHost());
        cfg.port = conn.getPort() > 0 ? conn.getPort() : 443;
        cfg.basePath = safe(conn.getBasePath());
        cfg.endpointPath = safe(conn.getEndpointPath());
        cfg.useWebSocket = conn.getUseWebSocket();
        cfg.wsPath = safe(conn.getWsPath());
        cfg.connectionTimeoutMs = conn.getConnectionTimeoutMs() > 0 ? conn.getConnectionTimeoutMs() : 10000;
        cfg.requestTimeoutMs = conn.getRequestTimeoutMs() > 0 ? conn.getRequestTimeoutMs() : 30000;
        cfg.enableSsl = conn.getEnableSsl();
        cfg.validateServerCertificate = conn.getValidateServerCertificate();
        cfg.sslClient = safe(conn.getSslClient());
        cfg.authType = safe(conn.getAuthType());
        cfg.username = safe(conn.getUsername());
        cfg.password = safe(conn.getPassword());
        cfg.bearerToken = safe(conn.getBearerToken());
        cfg.apiKeyHeaderName = safe(conn.getApiKeyHeaderName());
        cfg.apiKeyValue = safe(conn.getApiKeyValue());
        cfg.oauthTokenUrl = safe(conn.getOauthTokenUrl());
        cfg.oauthClientId = safe(conn.getOauthClientId());
        cfg.oauthClientSecret = safe(conn.getOauthClientSecret());
        cfg.oauthScope = safe(conn.getOauthScope());
        cfg.defaultHeadersJson = safe(conn.getDefaultHeadersJson());
        cfg.followRedirects = conn.getFollowRedirects();
        cfg.maxRetries = Math.max(0, conn.getMaxRetries());
        cfg.retryBackoffMs = Math.max(0, conn.getRetryBackoffMs());
        cfg.proxyHost = safe(conn.getProxyHost());
        cfg.proxyPort = conn.getProxyPort();
        cfg.enableRequestLogging = conn.getEnableRequestLogging();
        cfg.httpClientResourceName = safe(conn.getHttpClient());
        return cfg;
    }

    private @@RESOURCE_CLASS@@ resolveConnection() {
        String name = activityConfig == null ? null : activityConfig.@@RESOURCE_PROPERTY_GETTER@@();
        if (name == null || name.trim().isEmpty()) return null;
        try {
            BundleContext ctx = FrameworkUtil.getBundle(getClass()).getBundleContext();
            if (ctx == null) return null;
            ServiceReference<?>[] refs = ctx.getServiceReferences(@@RESOURCE_CLASS@@.class.getName(), "(resource.name=" + name.trim() + ")");
            if (refs == null || refs.length == 0) return null;
            Object svc = ctx.getService(refs[0]);
            return (svc instanceof @@RESOURCE_CLASS@@) ? (@@RESOURCE_CLASS@@) svc : null;
        } catch (Exception e) {
            return null;
        }
    }

    private N buildOutput(final ProcessingContext<N> pc, final GraphQLSupport.GraphQLResponse response) {
        final Model<N> model = pc.getModel();
        final FragmentBuilder<N> b = pc.newFragmentBuilder();
        final String ns = activityContext.getActivityOutputType().getTargetNamespace();
        b.startDocument(null, "xml");
        b.startElement(ns, "@@ACTIVITY_NAME@@Output", "ns0");
        element(b, "statusCode", String.valueOf(response.statusCode));
        element(b, "dataJson", response.dataJson == null ? "null" : response.dataJson);
        element(b, "errorsJson", response.errorsJson == null ? "" : response.errorsJson);
        element(b, "extensionsJson", response.extensionsJson == null ? "" : response.extensionsJson);
        element(b, "responseJson", response.body == null ? "" : response.body);
        b.endElement();
        b.endDocument();
        return model.getFirstChildElement(b.getNode());
    }

    private void element(final FragmentBuilder<N> b, final String name, final String value) {
        b.startElement("", name, "");
        b.text(value == null ? "" : value);
        b.endElement();
    }

    private String childText(final Model<N> model, final N parent, final String name) {
        if (parent == null) return "";
        final N child = model.getFirstChildElementByName(parent, null, name);
        return child == null ? "" : model.getStringValue(child);
    }

    private static boolean isTrue(String v) { return v != null && ("true".equalsIgnoreCase(v.trim()) || "1".equals(v.trim()) || "yes".equalsIgnoreCase(v.trim())); }
    private static int parseInt(String v) { try { return Integer.parseInt(v == null ? "0" : v.trim()); } catch (Exception e) { return 0; } }
    private static String safe(String v) { return v == null ? "" : v; }
}
