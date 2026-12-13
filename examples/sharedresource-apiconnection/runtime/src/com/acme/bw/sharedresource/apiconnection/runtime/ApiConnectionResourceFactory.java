package com.acme.bw.sharedresource.apiconnection.runtime;

import java.util.Dictionary;
import java.util.Hashtable;

import org.osgi.framework.BundleContext;
import org.osgi.framework.FrameworkUtil;
import org.osgi.framework.ServiceRegistration;

import com.tibco.bw.sharedresource.runtime.ResourceDependencyHandler;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceLifeCycleFault;

public class ApiConnectionResourceFactory implements SharedResourceFactory {

    static final String RESOURCE_TYPE = "{http://ns.acme.com/bw/sharedresource/apiconnection}ApiConnection";

    private ServiceRegistration<?> registration;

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
        return context.getDependencyHandler();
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
        return context.getDependencyHandler();
    }

    @Override
    public void delete(SharedResourceContext context) throws SharedResourceLifeCycleFault {
        if (registration != null) {
            registration.unregister();
            registration = null;
        }
    }
}
