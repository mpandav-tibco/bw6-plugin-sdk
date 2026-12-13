package com.example.bw.mytools.palette.mytools.design.hello;

import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.EStructuralFeature;
import org.eclipse.swt.widgets.Composite;

import com.tibco.bw.design.field.SimpleSchemaTreeField;
import com.tibco.bw.design.propertysection.AbstractInlineSchemaSection;

import com.example.bw.mytools.palette.mytools.model.mytools.Hello;
import com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage;

/**
 * Input Editor: lets the user define or select the input root element at
 * design time.
 */
public class HelloInputEditorSection extends AbstractInlineSchemaSection {

    @Override
    protected Class<?> getModelClass() {
        return Hello.class;
    }

    @Override
    protected EStructuralFeature getBindingFeature() {
        return MyToolsPackage.eINSTANCE.getHello_InputElementQName();
    }

    @Override
    protected SimpleSchemaTreeField createSchemaTree(Composite parent) {
        return new HelloSchemaEditorTree(parent, this,
                new HelloSchemaCreationStrategy(false));
    }
}
