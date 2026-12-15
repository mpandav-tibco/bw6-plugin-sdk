package com.acme.bw.uishowcase.sharedresource.showcaseclient.design.sections;

import org.eclipse.swt.SWT;
import org.eclipse.swt.layout.GridData;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.ui.forms.widgets.FormToolkit;

import com.tibco.bw.design.field.BWFieldFactory;
import com.tibco.bw.design.field.SRAttributeBindingField;
import com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection;
import com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory;

import com.acme.bw.uishowcase.sharedresource.showcaseclient.showcaseclient.ShowcaseclientPackage;

/**
 * The hand-written Diagnostics section of the ShowcaseClient shared
 * resource: a Debug Level and a Trace File text control bound to the two
 * model-only fields declared with {@code section: Diagnostics} in
 * palette.yaml.
 *
 * <p>PaletteKit creates this file once under {@code logic/design/} and
 * never overwrites it; edit it freely. Fields declared with
 * {@code section: Diagnostics} exist in the resource model only, so
 * their controls are created in {@code createChildControl} and bound in
 * {@code initBindings()}.</p>
 */
public class ShowcaseClientDiagnosticsSection extends AbstractBWSharedResourceSection {

    private SRAttributeBindingField debugLevelBindingField;
    private Composite debugLevelRow;
    private SRAttributeBindingField traceFileBindingField;
    private Composite traceFileRow;

    @Override
    public String getSectionHeaderLabel() {
        return "Diagnostics";
    }

    @Override
    protected void createChildControl(FormToolkit toolkit, Composite parent) {
        debugLevelRow = BWFieldFactory.getInstance().createComposite(parent, 2);
        debugLevelRow.setLayoutData(new GridData(SWT.FILL, SWT.CENTER, true, false, 2, 1));
        debugLevelBindingField = BWSRFieldFactory.createAttributeBindingText(
                debugLevelRow, "Debug Level", "");

        traceFileRow = BWFieldFactory.getInstance().createComposite(parent, 2);
        traceFileRow.setLayoutData(new GridData(SWT.FILL, SWT.CENTER, true, false, 2, 1));
        traceFileBindingField = BWSRFieldFactory.createAttributeBindingText(
                traceFileRow, "Trace File", "");
    }

    @Override
    protected void initBindings() {
        getBindingManager().bind(debugLevelBindingField, getInput(),
                ShowcaseclientPackage.eINSTANCE.getShowcaseClient_DebugLevel());
        getBindingManager().bind(traceFileBindingField, getInput(),
                ShowcaseclientPackage.eINSTANCE.getShowcaseClient_TraceFile());
    }
}
