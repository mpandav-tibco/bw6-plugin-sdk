package com.acme.bw.sharedresource.apiconnection.design.wizard;

import javax.xml.namespace.QName;

import org.eclipse.emf.ecore.EObject;

import com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection;
import com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionFactory;
import com.tibco.bw.sharedresource.common.design.wizard.SharedResourceWizard;

/**
 * Wizard that creates an API Connection shared resource file.
 */
public class ApiConnectionWizard extends SharedResourceWizard {

    public static final String TYPE_NAMESPACE = "http://ns.acme.com/bw/sharedresource/apiconnection";
    public static final String FILE_EXTENSION = "apiconnectionResource";

    @Override
    protected String getDefaultFilename() {
        return "ApiConnection";
    }

    @Override
    protected String getFileExtension() {
        return FILE_EXTENSION;
    }

    @Override
    protected EObject createConfigurationModelInstance() {
        ApiConnection connection = ApiconnectionFactory.eINSTANCE.createApiConnection();
        connection.setBaseUrl("http://localhost:8080");
        connection.setTimeout(30000);
        return connection;
    }

    @Override
    protected String getFirstPageTitle() {
        return "API Connection";
    }

    @Override
    protected String getFirstPageDescription() {
        return "Configure the API endpoint used by the palette activities.";
    }

    @Override
    protected String getImagePath() {
        return "icons/obj16/apiconnection.png";
    }

    @Override
    protected String getHostPluginID() {
        return "com.acme.bw.sharedresource.apiconnection.design";
    }

    @Override
    protected QName getType() {
        return new QName(TYPE_NAMESPACE, "ApiConnection");
    }

    @Override
    protected String getSRWizardTitle() {
        return "Create API Connection";
    }
}
