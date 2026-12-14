package com.example.bw.messaging.sharedresource.clientconnection.design.editor;

import com.example.bw.messaging.sharedresource.clientconnection.design.sections.ClientConnectionPage;
import com.tibco.bw.sharedresource.common.design.forms.AbstractSREditor;
import org.eclipse.ui.PartInitException;

public class ClientConnectionEditor extends AbstractSREditor {
    @Override
    protected void addPages() {
        try {
            addPage(new ClientConnectionPage(this));
        } catch (PartInitException e) {
            throw new RuntimeException(e);
        }
    }
}
