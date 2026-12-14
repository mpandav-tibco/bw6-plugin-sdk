package com.tibco.bw.palette.graphql.palette.graphql.design.graphqlasyncrequest;

import javax.xml.namespace.QName;

import org.eclipse.swt.custom.CCombo;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Text;

import com.tibco.bw.design.field.BWFieldFactory;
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
    protected static final QName FAILONGRAPHQLERRORS_QNAME = PropertyTypeQnameConstants.BOOLEAN_PRIMITIVE;
    protected static final QName LOGPAYLOAD_QNAME = PropertyTypeQnameConstants.BOOLEAN_PRIMITIVE;

    private PropertyField failOnGraphQLErrors;
    private PropertyField logPayload;

    @Override
    protected Class<?> getModelClass() {
        return GraphQLAsyncRequest.class;
    }

    @Override
    protected void initBindings() {
        getBindingManager().bind(failOnGraphQLErrors, GraphQLPackage.eINSTANCE.getGraphQLAsyncRequest_FailOnGraphQLErrors(), getInput(), BWFieldFactory.getInstance().getPropertyTargetToModelUpdateValueStrategy(), null);
        getBindingManager().bind(logPayload, GraphQLPackage.eINSTANCE.getGraphQLAsyncRequest_LogPayload(), getInput(), BWFieldFactory.getInstance().getPropertyTargetToModelUpdateValueStrategy(), null);
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);
        BWFieldFactory.getInstance().createLabel(parent, "Fail On GraphQL Errors", true);
        failOnGraphQLErrors = BWFieldFactory.getInstance().createPropertyField(parent, BWDesignConstants.PROPERTY, FAILONGRAPHQLERRORS_QNAME);
        failOnGraphQLErrors.setDefaultPropertyPrefix("FailOnGraphQLErrors");
        failOnGraphQLErrors.getViewer().getControl().setToolTipText("Throw activity fault when GraphQL response contains errors.");
        BWFieldFactory.getInstance().createLabel(parent, "Log Payload", true);
        logPayload = BWFieldFactory.getInstance().createPropertyField(parent, BWDesignConstants.PROPERTY, LOGPAYLOAD_QNAME);
        logPayload.setDefaultPropertyPrefix("LogPayload");
        logPayload.getViewer().getControl().setToolTipText("Log request/response payloads.");
        return parent;
    }
}
