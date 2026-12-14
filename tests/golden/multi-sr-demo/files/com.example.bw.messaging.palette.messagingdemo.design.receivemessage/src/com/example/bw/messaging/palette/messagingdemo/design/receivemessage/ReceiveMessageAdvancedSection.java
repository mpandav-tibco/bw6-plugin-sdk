package com.example.bw.messaging.palette.messagingdemo.design.receivemessage;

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

import com.example.bw.messaging.palette.messagingdemo.model.receivemessage.messagingdemo.ReceiveMessage;
import com.example.bw.messaging.palette.messagingdemo.model.receivemessage.messagingdemo.MessagingDemoPackage;

/**
 * Advanced tab properties for the ReceiveMessage activity.
 */
public class ReceiveMessageAdvancedSection extends AbstractBWTransactionalSection {


    // no properties


    @Override
    protected Class<?> getModelClass() {
        return ReceiveMessage.class;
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
