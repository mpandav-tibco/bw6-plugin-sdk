package com.acme.bw.connect.sharedresource.apiconnection.design.editor;

import com.acme.bw.connect.sharedresource.apiconnection.design.sections.ApiConnectionPage;
import com.tibco.bw.sharedresource.common.design.forms.AbstractSREditor;
import org.eclipse.ui.PartInitException;

public class ApiConnectionEditor extends AbstractSREditor {
    @Override
    protected void addPages() {
        try {
            addPage(new ApiConnectionPage(this));
        } catch (PartInitException e) {
            throw new RuntimeException(e);
        }
    }
}
