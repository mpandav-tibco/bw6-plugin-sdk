package com.example.bw.mytools.palette.mytools.design.hello;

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

import com.example.bw.mytools.palette.mytools.model.mytools.Hello;
import com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage;

/**
 * Advanced tab properties for the Hello activity.
 */
public class HelloAdvancedSection extends AbstractBWTransactionalSection {


    // no properties

    @Override
    protected Class<?> getModelClass() {
        return Hello.class;
    }

    @Override
    protected void initBindings() {
        // no properties
    }

    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);
        // no properties
        return parent;
    }
}
