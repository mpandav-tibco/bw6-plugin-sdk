package com.acme.bw.tabtools.palette.tabtools.design.fetchreport;

import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Text;

import com.tibco.bw.design.field.AttributeBindingField;
import com.tibco.bw.design.field.BWFieldFactory;
import com.tibco.bw.design.propertysection.AbstractBWTransactionalSection;
import com.tibco.bw.design.util.PropertyTypeQnameConstants;

import com.acme.bw.tabtools.palette.tabtools.model.tabtools.FetchReport;
import com.acme.bw.tabtools.palette.tabtools.model.tabtools.TabToolsPackage;

/**
 * The hand-written Diagnostics tab of the FetchReport activity.
 *
 * <p>PaletteKit creates this file once under {@code logic/design/} and
 * never overwrites it; edit it freely. Properties declared with
 * {@code tab: Diagnostics} exist in the activity model only, so create
 * their controls in {@code doCreateControl} and bind them in
 * {@code initBindings()}.</p>
 */
public class FetchReportDiagnosticsSection extends AbstractBWTransactionalSection {

    @Override
    protected Class<?> getModelClass() {
        return FetchReport.class;
    }

    @Override
    protected void initBindings() {
        // Bind your controls to the model here.
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);
        // Example: a text control bound to the 'debugLevel' model property.
        // Declare these fields in the class:
        //     private Text debugLevel;
        //     private AttributeBindingField debugLevelField;
        // Create the control here:
        //     BWFieldFactory.getInstance().createLabel(parent, "Debug Level", true);
        //     debugLevel = BWFieldFactory.getInstance().createTextBox(parent);
        //     debugLevelField = BWFieldFactory.getInstance().createAttributeBindingField(
        //             parent, AttributeBindingField.getAllModes(), debugLevel,
        //             PropertyTypeQnameConstants.STRING_PRIMITIVE, false);
        //     debugLevelField.setDefaultPropertyPrefix("DebugLevel");
        // Then bind it in initBindings():
        //     getBindingManager().bind(debugLevelField, getInput(),
        //             TabToolsPackage.eINSTANCE.getFetchReport_DebugLevel());
        return parent;
    }
}
