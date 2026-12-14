package com.example.bw.messaging.sharedresource.clientconnection.runtime;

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

public class ClientConnectionResourceFactory implements SharedResourceFactory {
    static final String RESOURCE_TYPE = "{http://ns.example.com/bw/messaging/sharedresource/clientconnection}ClientConnection";
    private ServiceRegistration<?> registration;
    private ResourceDependencyHandler handler;

    @Override
    public String getName() {
        return "ClientConnection";
    }

    @Override
    public ResourceDependencyHandler create(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        ClientConnectionResource resource = new ClientConnectionResourceImpl(context);
        BundleContext bundleContext = FrameworkUtil.getBundle(ClientConnectionResourceFactory.class).getBundleContext();
        Dictionary<String, Object> properties = new Hashtable<String, Object>();
        properties.put("resource.type", RESOURCE_TYPE);
        properties.put("resource.name", context.getSharedResourceName());
        registration = bundleContext.registerService(ClientConnectionResource.class.getName(), resource, properties);
        handler = this.buildHandler(context, resource);
        return handler;
    }

    private ResourceDependencyHandler buildHandler(SharedResourceContext context, Object resource) {
        try {
            Map<String, Object> config = (Map<String, Object>) context.getSharedResourceConfiguration();
            ResourceReferenceDescriptorBuilder builder = ResourceReferenceDescriptorBuilder.builder().withName(context.getSharedResourceName()).withType(RESOURCE_TYPE).withResource(resource).withConfiguration(config).withBusinessInterface(ClientConnectionResource.class.getName());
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
