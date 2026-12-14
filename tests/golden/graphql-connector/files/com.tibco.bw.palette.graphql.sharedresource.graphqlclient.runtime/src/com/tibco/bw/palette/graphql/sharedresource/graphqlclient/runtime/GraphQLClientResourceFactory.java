package com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime;

import com.tibco.bw.sharedresource.runtime.ResourceDependencyDescriptor;
import com.tibco.bw.sharedresource.runtime.ResourceDependencyHandler;
import com.tibco.bw.sharedresource.runtime.ResourceReference;
import com.tibco.bw.sharedresource.runtime.ResourceReferenceDescriptor;
import com.tibco.bw.sharedresource.runtime.builder.ResourceDependencyBuilder;
import com.tibco.bw.sharedresource.runtime.builder.ResourceReferenceDescriptorBuilder;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceLifeCycleFault;
import com.tibco.bw.sharedresource.runtime.exception.ResourceException;
import java.util.Dictionary;
import java.util.Hashtable;
import java.util.Map;
import org.osgi.framework.BundleContext;
import org.osgi.framework.FrameworkUtil;
import org.osgi.framework.ServiceRegistration;

public class GraphQLClientResourceFactory implements SharedResourceFactory {
    static final String RESOURCE_TYPE = "{http://ns.tibco.com/bw/palette/graphql/sharedresource/graphqlclient}GraphQLClient";
    private ServiceRegistration<?> registration;
    private ResourceDependencyHandler handler;

    @Override
    public String getName() {
        return "GraphQLClient";
    }

    @Override
    public ResourceDependencyHandler create(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        GraphQLClientResource resource = new GraphQLClientResourceImpl(context);
        BundleContext bundleContext = FrameworkUtil.getBundle(GraphQLClientResourceFactory.class).getBundleContext();
        Dictionary<String, Object> properties = new Hashtable<String, Object>();
        properties.put("resource.type", RESOURCE_TYPE);
        properties.put("resource.name", context.getSharedResourceName());
        registration = bundleContext.registerService(GraphQLClientResource.class.getName(), resource, properties);
        handler = this.buildHandler(context, resource);
        return handler;
    }

    private ResourceDependencyHandler buildHandler(SharedResourceContext context, Object resource) {
        try {
            Map<String, Object> config = (Map<String, Object>) context.getSharedResourceConfiguration();
            ResourceReferenceDescriptorBuilder builder = ResourceReferenceDescriptorBuilder.builder().withName(context.getSharedResourceName()).withType(RESOURCE_TYPE).withResource(resource).withConfiguration(config).withBusinessInterface(GraphQLClientResource.class.getName());
            final String sslClientName = GraphQLClientResourceImpl.referenceName(config, "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration", "sslClient");
            if (!sslClientName.isEmpty()) {
                builder.withReference(ResourceDependencyBuilder.builder()
                        .withName("sslClient")
                        .withInterface(ResourceReference.class)
                        .withTargetFilter("(.name=" + sslClientName + ")")
                        .withBindMethod("bindSslClientReference")
                        .withUnbindMethod("unbindSslClientReference")
                        .withCardinality(ResourceDependencyDescriptor.Cardinality.OPTIONAL_SINGULAR)
                        .withUpdatePolicy(ResourceDependencyDescriptor.UpdatePolicy.DYNAMIC)
                        .build());
            }
            final String identityName = GraphQLClientResourceImpl.referenceName(config, "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/identity/subject}SubjectConfiguration", "identity");
            if (!identityName.isEmpty()) {
                builder.withReference(ResourceDependencyBuilder.builder()
                        .withName("identity")
                        .withInterface(ResourceReference.class)
                        .withTargetFilter("(.name=" + identityName + ")")
                        .withBindMethod("bindIdentityReference")
                        .withUnbindMethod("unbindIdentityReference")
                        .withCardinality(ResourceDependencyDescriptor.Cardinality.OPTIONAL_SINGULAR)
                        .withUpdatePolicy(ResourceDependencyDescriptor.UpdatePolicy.DYNAMIC)
                        .build());
            }
            ResourceReferenceDescriptor descriptor = builder.build();
            return new ResourceDependencyHandler(descriptor);
        } catch (ResourceException e) {
            throw new IllegalStateException(e);
        }
    }

    @Override
    public void start(SharedResourceContext context) throws SharedResourceLifeCycleFault {
    }

    @Override
    public void stop(SharedResourceContext context) throws SharedResourceLifeCycleFault {
    }

    @Override
    public ResourceDependencyHandler update(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        if (handler != null) {
            return handler;
        }
        Object instance = context.getSharedResourceInstance();
        if (instance == null) {
            return null;
        }
        handler = this.buildHandler(context, instance);
        return handler;
    }

    @Override
    public void delete(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        if (registration != null) {
            registration.unregister();
            registration = null;
        }
    }
}
