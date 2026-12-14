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
 * Advanced tab properties for the InvokeAsync activity.
 */
public class InvokeAsyncAdvancedSection extends AbstractBWTransactionalSection {


    // no properties


    @Override
    protected Class<?> getModelClass() {
        return InvokeAsync.class;
    }

    @Override
    protected void initBindings() {
        // no properties
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);
        // no properties
        return parent;
    }
}
