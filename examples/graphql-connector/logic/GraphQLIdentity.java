package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime.GraphQLClientResource;
import com.tibco.bw.sharedresource.runtime.ResourceReference;
import java.lang.reflect.Method;

/** Basic-auth user name and password taken from a BW "Identity Provider" shared resource. */
final class GraphQLIdentity {
    private GraphQLIdentity() {
    }

    /**
     * Copies the identity's credentials into the settings when one is selected; the plain user name
     * and password fields stay the fallback.
     *
     * <p>BW's Identity resource offers {@code getUserName()} and {@code getUserPassword()} (the
     * latter decrypts the stored password). They are called through reflection so this bundle needs
     * no import of BW's trinity packages.
     */
    static void apply(final GraphQLClientResource r, final GraphQLConfig c) throws GraphQLException {
        final ResourceReference reference = r.getIdentityReference();
        if (reference == null) {
            if (!GraphQLConfig.blank(r.getIdentity())) {
                throw new GraphQLException(GraphQLException.NOT_CONFIGURED, "The Identity shared resource '"
                        + r.getIdentity() + "' selected in the GraphQL Client is not available");
            }
            return;
        }
        try {
            final Object identity = reference.getResource();
            if (identity == null) {
                throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                        "The Identity shared resource '" + reference.getName() + "' is not available");
            }
            final Object user = call(identity, "getUserName");
            final Object password = call(identity, "getUserPassword");
            if (user != null) {
                c.username = String.valueOf(user);
            }
            if (password != null) {
                c.password = String.valueOf(password);
            }
        } catch (GraphQLException e) {
            throw e;
        } catch (Exception e) {
            throw new GraphQLException(GraphQLException.NOT_CONFIGURED,
                    "Cannot read the Identity shared resource '" + reference.getName() + "': " + e, null, e);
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
