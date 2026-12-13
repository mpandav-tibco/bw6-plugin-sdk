package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design.@@ACTIVITY_LOWER@@;

import org.eclipse.emf.ecore.EObject;

import com.tibco.bw.design.api.BWAbstractModelHelper;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Factory;

public class @@ACTIVITY_NAME@@ModelHelper extends BWAbstractModelHelper {

    @Override
    public EObject createInstance() {
        @@ACTIVITY_NAME@@ activity = @@PALETTE_NAME@@Factory.eINSTANCE.create@@ACTIVITY_NAME@@();
        activity.set@@PROPERTY_NAME_CAMEL@@("@@PROPERTY_DEFAULT@@");
        activity.setAdvancedConfig(@@ADVANCED_DEFAULTS@@);
        return activity;
    }
}
