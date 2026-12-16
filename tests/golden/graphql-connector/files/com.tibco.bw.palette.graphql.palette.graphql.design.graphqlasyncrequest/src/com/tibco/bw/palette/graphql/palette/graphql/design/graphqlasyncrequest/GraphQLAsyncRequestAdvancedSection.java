package com.tibco.bw.palette.graphql.palette.graphql.design.graphqlasyncrequest;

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

import com.tibco.bw.palette.graphql.palette.graphql.model.graphqlasyncrequest.graphql.GraphQLAsyncRequest;
import com.tibco.bw.palette.graphql.palette.graphql.model.graphqlasyncrequest.graphql.GraphQLPackage;

/**
 * Advanced tab properties for the GraphQLAsyncRequest activity.
 */
public class GraphQLAsyncRequestAdvancedSection extends AbstractBWTransactionalSection {


    private Button failOnGraphQLErrors;
    private AttributeBindingField failOnGraphQLErrorsField;
    private Button logPayload;
    private AttributeBindingField logPayloadField;


    @Override
    protected Class<?> getModelClass() {
        return GraphQLAsyncRequest.class;
    }

    @Override
    protected void initBindings() {
        getBindingManager().bind(failOnGraphQLErrorsField, GraphQLPackage.eINSTANCE.getGraphQLAsyncRequest_FailOnGraphQLErrors(), getInput(), ControlConverters.checkBoxTargetToModel(), ControlConverters.checkBoxModelToTarget());
        getBindingManager().bind(logPayloadField, GraphQLPackage.eINSTANCE.getGraphQLAsyncRequest_LogPayload(), getInput(), ControlConverters.checkBoxTargetToModel(), ControlConverters.checkBoxModelToTarget());
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);
        BWFieldFactory.getInstance().createLabel(parent, "Fail On GraphQL Errors", true);
        failOnGraphQLErrors = BWFieldFactory.getInstance().createCheckBox(parent);
        failOnGraphQLErrors.setToolTipText("Throw activity fault when GraphQL response contains errors.");
        failOnGraphQLErrorsField = BWFieldFactory.getInstance().createAttributeBindingField(parent, AttributeBindingField.getAllModes(), failOnGraphQLErrors, PropertyTypeQnameConstants.BOOLEAN_PRIMITIVE, false);
        failOnGraphQLErrorsField.setDefaultPropertyPrefix("FailOnGraphQLErrors");
        BWFieldFactory.getInstance().createLabel(parent, "Log Payload", true);
        logPayload = BWFieldFactory.getInstance().createCheckBox(parent);
        logPayload.setToolTipText("Log request/response payloads.");
        logPayloadField = BWFieldFactory.getInstance().createAttributeBindingField(parent, AttributeBindingField.getAllModes(), logPayload, PropertyTypeQnameConstants.BOOLEAN_PRIMITIVE, false);
        logPayloadField.setDefaultPropertyPrefix("LogPayload");
        return parent;
    }
}
