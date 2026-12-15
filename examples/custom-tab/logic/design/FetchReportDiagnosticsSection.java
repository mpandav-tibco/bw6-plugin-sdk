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
 * The hand-written Diagnostics tab of the FetchReport activity: a Debug Level
 * and a Trace File text control bound to the two model-only properties
 * declared with {@code tab: Diagnostics} in palette.yaml.
 *
 * <p>PaletteKit creates this file once under {@code logic/design/} and
 * never overwrites it; edit it freely. Properties declared with
 * {@code tab: Diagnostics} exist in the activity model only, so create
 * their controls in {@code doCreateControl} and bind them in
 * {@code initBindings()}.</p>
 */
public class FetchReportDiagnosticsSection extends AbstractBWTransactionalSection {

    private Text debugLevel;
    private AttributeBindingField debugLevelField;
    private Text traceFile;
    private AttributeBindingField traceFileField;

    @Override
    protected Class<?> getModelClass() {
        return FetchReport.class;
    }

    @Override
    protected void initBindings() {
        getBindingManager().bind(debugLevelField, getInput(),
                TabToolsPackage.eINSTANCE.getFetchReport_DebugLevel());
        getBindingManager().bind(traceFileField, getInput(),
                TabToolsPackage.eINSTANCE.getFetchReport_TraceFile());
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);

        BWFieldFactory.getInstance().createLabel(parent, "Debug Level", true);
        debugLevel = BWFieldFactory.getInstance().createTextBox(parent);
        debugLevelField = BWFieldFactory.getInstance().createAttributeBindingField(
                parent, AttributeBindingField.getAllModes(), debugLevel,
                PropertyTypeQnameConstants.STRING_PRIMITIVE, false);
        debugLevelField.setDefaultPropertyPrefix("DebugLevel");

        BWFieldFactory.getInstance().createLabel(parent, "Trace File", true);
        traceFile = BWFieldFactory.getInstance().createTextBox(parent);
        traceFileField = BWFieldFactory.getInstance().createAttributeBindingField(
                parent, AttributeBindingField.getAllModes(), traceFile,
                PropertyTypeQnameConstants.STRING_PRIMITIVE, false);
        traceFileField.setDefaultPropertyPrefix("TraceFile");

        return parent;
    }
}
