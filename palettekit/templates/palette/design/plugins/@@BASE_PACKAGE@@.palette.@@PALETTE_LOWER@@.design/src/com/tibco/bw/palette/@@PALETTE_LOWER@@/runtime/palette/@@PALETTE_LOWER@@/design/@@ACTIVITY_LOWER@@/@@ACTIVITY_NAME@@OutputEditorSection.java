package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design.@@ACTIVITY_LOWER@@;

import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.EStructuralFeature;
import org.eclipse.swt.widgets.Composite;

import com.tibco.bw.design.field.SimpleSchemaTreeField;
import com.tibco.bw.design.propertysection.AbstractInlineSchemaSection;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package;

/**
 * Output Editor: lets the user define or select the output root element at
 * design time.
 */
public class @@ACTIVITY_NAME@@OutputEditorSection extends AbstractInlineSchemaSection {

    @Override
    protected Class<?> getModelClass() {
        return @@ACTIVITY_NAME@@.class;
    }

    @Override
    protected EStructuralFeature getBindingFeature() {
        return @@PALETTE_NAME@@Package.eINSTANCE.get@@ACTIVITY_NAME@@_OutputElementQName();
    }

    @Override
    protected SimpleSchemaTreeField createSchemaTree(Composite parent) {
        return new @@ACTIVITY_NAME@@SchemaEditorTree(parent, this,
                new @@ACTIVITY_NAME@@SchemaCreationStrategy(true));
    }
}
