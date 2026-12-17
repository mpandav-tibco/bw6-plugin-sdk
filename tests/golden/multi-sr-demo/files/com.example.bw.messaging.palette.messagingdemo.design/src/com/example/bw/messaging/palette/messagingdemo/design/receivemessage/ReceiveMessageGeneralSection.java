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
 * General tab properties for the ReceiveMessage activity.
 */
public class ReceiveMessageGeneralSection extends AbstractBWTransactionalSection {
    protected static final QName LISTENERCONNECTION_QNAME = new QName("http://ns.example.com/bw/messaging/sharedresource/listenerconnection", "ListenerConnection", "listenerconnection");

    private PropertyField listenerConnection;
    private Text destination;
    private AttributeBindingField destinationField;


    @Override
    protected Class<?> getModelClass() {
        return ReceiveMessage.class;
    }

    @Override
    protected void initBindings() {
        getBindingManager().bind(listenerConnection, MessagingDemoPackage.eINSTANCE.getReceiveMessage_ListenerConnection(), getInput(), BWFieldFactory.getInstance().getPropertyTargetToModelUpdateValueStrategy(), null);
        getBindingManager().bind(destinationField, getInput(), MessagingDemoPackage.eINSTANCE.getReceiveMessage_Destination());
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);
        BWFieldFactory.getInstance().createLabel(parent, "Listener Connection", true);
        listenerConnection = BWFieldFactory.getInstance().createPropertyField(parent, BWDesignConstants.PROPERTY, LISTENERCONNECTION_QNAME);
        listenerConnection.setDefaultPropertyPrefix("ListenerConnection");
        BWFieldFactory.getInstance().createLabel(parent, "Destination", true);
        destination = BWFieldFactory.getInstance().createTextBox(parent);
        destinationField = BWFieldFactory.getInstance().createAttributeBindingField(parent, AttributeBindingField.getAllModes(), destination, PropertyTypeQnameConstants.STRING_PRIMITIVE, false);
        destinationField.setDefaultPropertyPrefix("Destination");
        return parent;
    }
}
