package com.acme.bw.sharedresource.apiconnection.runtime;

import java.util.Dictionary;
import java.util.Hashtable;
import java.util.Map;

import org.osgi.framework.BundleContext;
import org.osgi.framework.FrameworkUtil;
import org.osgi.framework.ServiceRegistration;

import com.tibco.bw.sharedresource.runtime.ResourceDependencyHandler;
import com.tibco.bw.sharedresource.runtime.ResourceReferenceDescriptor;
import com.tibco.bw.sharedresource.runtime.builder.ResourceReferenceDescriptorBuilder;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceLifeCycleFault;
import com.tibco.bw.sharedresource.runtime.exception.ResourceException;

public class ApiConnectionResourceFactory implements SharedResourceFactory {

    static final String RESOURCE_TYPE = "{http://ns.acme.com/bw/sharedresource/apiconnection}ApiConnection";

    private ServiceRegistration<?> registration;
    private ResourceDependencyHandler handler;

    @Override
    public String getName() {
        return "ApiConnection";
    }

    @Override
    public ResourceDependencyHandler create(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        ApiConnectionResource resource = new ApiConnectionResourceImpl(context);
        BundleContext bundleContext = FrameworkUtil.getBundle(ApiConnectionResourceFactory.class).getBundleContext();
        Dictionary<String, Object> properties = new Hashtable<String, Object>();
        properties.put("resource.type", RESOURCE_TYPE);
        properties.put("resource.name", context.getSharedResourceName());
        registration = bundleContext.registerService(ApiConnectionResource.class.getName(), resource, properties);
        handler = buildHandler(context, resource);
        return handler;
    }

    // Build the handler here: the runtime hands one to the context only after create() returns,
    // and BW 6.13 removed SharedResourceContext.getDependencyHandler() altogether.
    private ResourceDependencyHandler buildHandler(SharedResourceContext context, Object resource) {
        try {
            ResourceReferenceDescriptor descriptor = ResourceReferenceDescriptorBuilder.builder()
                    .withName(context.getSharedResourceName())
                    .withType(RESOURCE_TYPE)
                    .withResource(resource)
                    .withConfiguration((Map<String, Object>) context.getSharedResourceConfiguration())
                    .withBusinessInterface(ApiConnectionResource.class.getName())
                    .build();
            return new ResourceDependencyHandler(descriptor);
        } catch (ResourceException e) {
            throw new IllegalStateException(e);
        }
    }

    @Override
    public void start(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        // connection is lazy, nothing to start
    }

    @Override
    public void stop(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        // nothing to stop
    }

    @Override
    public ResourceDependencyHandler update(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        if (handler == null) {
            final Object instance = context.getSharedResourceInstance();
            if (instance != null) {
                handler = buildHandler(context, instance);
            }
        }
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
