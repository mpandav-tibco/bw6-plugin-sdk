package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design.@@ACTIVITY_LOWER@@;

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

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package;

/**
 * Advanced tab properties for the @@ACTIVITY_NAME@@ activity.
 */
public class @@ACTIVITY_NAME@@AdvancedSection extends AbstractBWTransactionalSection {
@@ADVANCED_QNAME_DECLS@@

@@ADVANCED_FIELD_DECL@@
@@ADVANCED_HELPERS@@

    @Override
    protected Class<?> getModelClass() {
        return @@ACTIVITY_NAME@@.class;
    }

    @Override
    protected void initBindings() {
@@ADVANCED_FIELD_BIND@@
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);
@@ADVANCED_FIELD_CREATE@@
        return parent;
    }
}
