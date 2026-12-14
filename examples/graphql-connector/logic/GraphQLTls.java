package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime.GraphQLClientResource;
import com.tibco.bw.sharedresource.runtime.ResourceReference;
import java.lang.reflect.Method;
import javax.net.ssl.SSLContext;

/** TLS settings taken from a BW "SSL Client" shared resource selected in the GraphQL Client. */
final class GraphQLTls {
    private GraphQLTls() {
    }

    /**
     * The SSL context of the selected SSL Client resource, or null when none is selected.
     *
     * <p>BW's SSL Client object offers {@code getIdentityTrust().getSSLContext()}. It is called through
     * reflection so this bundle needs no import of BW's trinity packages.
     */
    static SSLContext contextOf(final GraphQLClientResource r) throws GraphQLException {
        final ResourceReference reference = r.getSslClientReference();
        if (reference == null) {
            if (!GraphQLConfig.blank(r.getSslClient())) {
                throw new GraphQLException(GraphQLException.NOT_CONFIGURED, "The SSL Client shared resource '"
                        + r.getSslClient() + "' selected in the GraphQL Client is not available");
            }
            return null;
        }
        try {
            final Object sslClient = reference.getResource();
            final Object trust = call(sslClient, "getIdentityTrust");
            final Object context = trust == null ? null : call(trust, "getSSLContext");
            if (!(context instanceof SSLContext)) {
                throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                        "The SSL Client shared resource '" + reference.getName() + "' has no SSL context");
            }
            return (SSLContext) context;
        } catch (GraphQLException e) {
            throw e;
        } catch (Exception e) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                    "Cannot read the SSL Client shared resource '" + reference.getName() + "': " + e, null, e);
        }
    }

    /** Calls a public no-argument method declared on a public type of the object (a class, else an interface). */
    private static Object call(final Object target, final String name) throws Exception {
        for (Class<?> type = target.getClass(); type != null; type = type.getSuperclass()) {
            if (java.lang.reflect.Modifier.isPublic(type.getModifiers())) {
                try {
                    return type.getMethod(name).invoke(target);
                } catch (NoSuchMethodException e) {
                    // look further up
                }
            }
        }
        for (Class<?> type : target.getClass().getInterfaces()) {
            final Method method = type.getMethod(name);
            return method.invoke(target);
        }
        throw new NoSuchMethodException(name);
    }
}
