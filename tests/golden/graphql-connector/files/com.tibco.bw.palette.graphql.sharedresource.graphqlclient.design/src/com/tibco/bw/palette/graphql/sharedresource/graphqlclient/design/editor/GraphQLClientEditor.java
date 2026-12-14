package com.tibco.bw.palette.graphql.sharedresource.graphqlclient.design.editor;

import com.tibco.bw.palette.graphql.sharedresource.graphqlclient.design.sections.GraphQLClientPage;
import com.tibco.bw.sharedresource.common.design.forms.AbstractSREditor;
import org.eclipse.ui.PartInitException;

public class GraphQLClientEditor extends AbstractSREditor {
    @Override
    protected void addPages() {
        try {
            addPage(new GraphQLClientPage(this));
        } catch (PartInitException e) {
            throw new RuntimeException(e);
        }
    }
}
