package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design.@@ACTIVITY_LOWER@@;

import org.eclipse.jface.action.ContributionManager;
import org.eclipse.jface.viewers.TreeViewer;
import org.eclipse.swt.widgets.Composite;

import com.tibco.bw.design.field.BWFieldFactory;
import com.tibco.bw.design.field.SimpleSchemaTreeField;
import com.tibco.bw.design.field.actions.SimpleSchemaRemoveElementAction;
import com.tibco.bw.design.field.actions.SimpleSchemaSelectElementAction;
import com.tibco.bw.design.field.dialogs.SchemaCreationStrategy;
import com.tibco.bw.design.propertysection.AbstractInlineSchemaSection;
import com.tibco.zion.common.component.xsdtree.action.AddAnonymousElementAction;
import com.tibco.zion.common.component.xsdtree.action.AddComplexElementAction;
import com.tibco.zion.common.component.xsdtree.action.AddSimpleElementAction;

/**
 * Schema tree used by the Input/Output Editor sections.
 */
public class @@ACTIVITY_NAME@@SchemaEditorTree extends SimpleSchemaTreeField {

    private final AbstractInlineSchemaSection section;

    public @@ACTIVITY_NAME@@SchemaEditorTree(Composite parent, AbstractInlineSchemaSection section,
                                             SchemaCreationStrategy strategy) {
        super(parent);
        this.section = section;
        setSchemaCreationStrategy(strategy);
    }

    @Override
    public org.eclipse.emf.ecore.EObject getContainerInput() {
        return section.getInput();
    }

    @Override
    protected void createStandardActions(ContributionManager manager, TreeViewer viewer) {
        final SimpleSchemaSelectElementAction select =
                BWFieldFactory.getInstance().createSchemaSelectElementAction(
                        viewer, "Select Root Element", this);
        select.setSchemaCreationStrategy(getSchemaCreationStrategy());
        manager.add(select);

        manager.add(new AddAnonymousElementAction(viewer));
        manager.add(new AddComplexElementAction(viewer));
        manager.add(new AddSimpleElementAction(viewer));
        manager.add(new SimpleSchemaRemoveElementAction(viewer, "Remove Element", this));
    }

}
