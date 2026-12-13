package com.example.bw.mytools.palette.mytools.design.hello;

import org.eclipse.core.runtime.IStatus;
import org.eclipse.core.runtime.Status;
import org.eclipse.xsd.XSDElementDeclaration;
import org.eclipse.xsd.XSDNamedComponent;
import org.eclipse.xsd.XSDSchema;

import com.tibco.bw.design.field.dialogs.SchemaCreationStrategy;
import com.tibco.zion.common.component.xsdtree.SimpleXsdTree;

/**
 * Creates the schema shown in the Input/Output Editor and validates the
 * selected root element.
 */
public class HelloSchemaCreationStrategy implements SchemaCreationStrategy {

    private final boolean output;

    public HelloSchemaCreationStrategy(boolean output) {
        this.output = output;
    }

    @Override
    public String getDefaultResourceName() {
        return output ? "HelloOutputSchema" : "HelloInputSchema";
    }

    @Override
    public int getSchemaTreeStandardActions() {
        return SimpleXsdTree.ADD_ANONYMOUS_ELEMENT
                | SimpleXsdTree.ADD_COMPLEX_ELEMENT
                | SimpleXsdTree.ADD_SIMPLE_ELEMENT
                | SimpleXsdTree.XSD_MOVE_UP
                | SimpleXsdTree.XSD_MOVE_DOWN
                | SimpleXsdTree.XSD_REMOVE;
    }

    @Override
    public XSDSchema createSchema() {
        return HelloSchema.newEditorSchema(output);
    }

    @Override
    public XSDNamedComponent getSchemaEditorInput(Object value) {
        if (value instanceof XSDSchema) {
            return ((XSDSchema) value).resolveElementDeclaration(rootElementName());
        }
        return null;
    }

    @Override
    public IStatus validateSchemaNamedComponent(XSDNamedComponent component, boolean flag) {
        if (component instanceof XSDElementDeclaration && ((XSDElementDeclaration) component).isGlobal()) {
            return Status.OK_STATUS;
        }
        return new Status(IStatus.ERROR, "com.example.bw.mytools.palette.mytools.design",
                "Select a global schema element.");
    }

    private String rootElementName() {
        return output ? "HelloOutput" : "HelloInput";
    }
}
