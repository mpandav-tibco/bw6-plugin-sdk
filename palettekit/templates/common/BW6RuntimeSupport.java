package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime;

import org.osgi.framework.BundleContext;

/**
 * BW6-native runtime helpers for PaletteKit-generated connectors.
 *
 * Patterns:
 * - Resolve BW shared resources from OSGi by name/service.pid/resource.name.
 * - Resolve BW Trinity SSL Client SR and reuse IdentityTrust SSLContext (native BW6 SSL path).
 *
 * Notes:
 * - Uses reflection for Trinity SSL classes to avoid hard manifest imports in generated bundles.
 * - HostnameVerifier from IdentityTrust is not directly pluggable into java.net.http.HttpClient;
 *   endpoint identification is configured via SSLParameters.
 */
public final class BW6RuntimeSupport {

    private BW6RuntimeSupport() {}

    public static Object resolveServiceByName(BundleContext ctx, String className, String name) {
        if (ctx == null || className == null || name == null || name.trim().isEmpty()) return null;
        String n = name.trim();
        try {
            org.osgi.framework.ServiceReference<?>[] refs = ctx.getServiceReferences(className, "(name=" + n + ")");
            if (refs == null || refs.length == 0) refs = ctx.getServiceReferences(className, "(service.pid=" + n + ")");
            if (refs == null || refs.length == 0) refs = ctx.getServiceReferences(className, "(resource.name=" + n + ")");
            if (refs == null || refs.length == 0) refs = ctx.getServiceReferences(className, null);
            if (refs == null) return null;
            for (org.osgi.framework.ServiceReference<?> ref : refs) {
                Object svc = ctx.getService(ref);
                if (svc == null) continue;
                try {
                    java.lang.reflect.Method getName = svc.getClass().getMethod("getName");
                    Object sn = getName.invoke(svc);
                    if (n.equals(String.valueOf(sn)) || refs.length == 1) return svc;
                } catch (Throwable ignore) {
                    if (refs.length == 1) return svc;
                }
            }
        } catch (Throwable ignore) {
        }
        return null;
    }

    public static void applySslClientByName(Object cfg, BundleContext ctx, String sslClientName) {
        // Expected cfg methods/fields are connector-specific; connectors expose their own accessors.
        // This helper exists as SDK reference; connector templates may call applyBwSslClient on support class.
    }
}
