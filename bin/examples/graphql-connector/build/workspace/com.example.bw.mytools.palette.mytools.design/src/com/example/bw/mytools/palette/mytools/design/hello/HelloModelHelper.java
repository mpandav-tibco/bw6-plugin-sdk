package com.example.bw.mytools.palette.mytools.design.hello;

import org.eclipse.emf.ecore.EObject;

import com.tibco.bw.design.api.BWAbstractModelHelper;

import com.example.bw.mytools.palette.mytools.model.mytools.Hello;
import com.example.bw.mytools.palette.mytools.model.mytools.MyToolsFactory;

public class HelloModelHelper extends BWAbstractModelHelper {

    @Override
    public EObject createInstance() {
        Hello activity = MyToolsFactory.eINSTANCE.createHello();
        activity.setProperty("");
        activity.setAdvancedConfig(null);
        return activity;
    }
}
