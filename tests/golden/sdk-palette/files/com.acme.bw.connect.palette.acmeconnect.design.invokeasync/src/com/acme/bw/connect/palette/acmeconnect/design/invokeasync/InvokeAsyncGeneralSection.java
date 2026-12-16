package com.acme.bw.connect.palette.acmeconnect.design.invokeasync;

import javax.xml.namespace.QName;

import org.eclipse.swt.custom.CCombo;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Spinner;
import org.eclipse.swt.widgets.Text;

import com.tibco.bw.design.field.AttributeBindingField;
import com.tibco.bw.design.field.BWFieldFactory;
import com.tibco.bw.design.field.PasswordField;
import com.tibco.bw.design.field.PropertyField;
import com.tibco.bw.design.propertysection.AbstractBWTransactionalSection;
import com.tibco.bw.design.util.BWDesignConstants;
import com.tibco.bw.design.util.PropertyTypeQnameConstants;

import com.acme.bw.connect.palette.acmeconnect.model.invokeasync.acmeconnect.InvokeAsync;
import com.acme.bw.connect.palette.acmeconnect.model.invokeasync.acmeconnect.AcmeConnectPackage;

/**
 * General tab properties for the InvokeAsync activity.
 */
public class InvokeAsyncGeneralSection extends AbstractBWTransactionalSection {
    protected static final QName APICONNECTION_QNAME = new QName("http://ns.acme.com/bw/palette/connect/sharedresource/apiconnection", "ApiConnection", "apiconnection");

    private PropertyField apiConnection;


    @Override
    protected Class<?> getModelClass() {
        return InvokeAsync.class;
    }

    @Override
    protected void initBindings() {
        getBindingManager().bind(apiConnection, AcmeConnectPackage.eINSTANCE.getInvokeAsync_ApiConnection(), getInput(), BWFieldFactory.getInstance().getPropertyTargetToModelUpdateValueStrategy(), null);
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);
        BWFieldFactory.getInstance().createLabel(parent, "API Connection", true);
        apiConnection = BWFieldFactory.getInstance().createPropertyField(parent, BWDesignConstants.PROPERTY, APICONNECTION_QNAME);
        apiConnection.setDefaultPropertyPrefix("ApiConnection");
        return parent;
    }
}
