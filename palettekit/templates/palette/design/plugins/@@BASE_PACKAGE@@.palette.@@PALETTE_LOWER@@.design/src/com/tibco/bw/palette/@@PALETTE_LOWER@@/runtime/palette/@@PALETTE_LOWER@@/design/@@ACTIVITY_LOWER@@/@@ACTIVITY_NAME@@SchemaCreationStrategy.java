package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design.@@ACTIVITY_LOWER@@;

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
public class @@ACTIVITY_NAME@@SchemaCreationStrategy implements SchemaCreationStrategy {

    private final boolean output;

    public @@ACTIVITY_NAME@@SchemaCreationStrategy(boolean output) {
        this.output = output;
    }

    @Override
    public String getDefaultResourceName() {
        return output ? "@@ACTIVITY_NAME@@OutputSchema" : "@@ACTIVITY_NAME@@InputSchema";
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
        return @@ACTIVITY_NAME@@Schema.newEditorSchema(output);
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
        return new Status(IStatus.ERROR, "@@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design",
                "Select a global schema element.");
    }

    private String rootElementName() {
        return output ? "@@ACTIVITY_NAME@@Output" : "@@ACTIVITY_NAME@@Input";
    }
}
