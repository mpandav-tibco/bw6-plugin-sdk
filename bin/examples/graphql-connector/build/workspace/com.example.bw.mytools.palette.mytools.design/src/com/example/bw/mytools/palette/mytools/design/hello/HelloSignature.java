package com.example.bw.mytools.palette.mytools.design.hello;

import java.util.List;

import javax.xml.namespace.QName;

import org.eclipse.emf.ecore.EObject;
import org.eclipse.xsd.XSDElementDeclaration;
import com.tibco.bw.design.api.BWActivitySignature;
import com.tibco.bw.design.util.ModelHelper;
import com.tibco.bw.model.activityconfig.Configuration;

import com.example.bw.mytools.palette.mytools.model.mytools.Hello;

// begin-custom-code
// add your own business code here
// end-custom-code

/**
 * <!-- begin-custom-doc -->
 * 
 * <!-- end-custom-doc -->
 * @generated
 * 
 */
public class HelloSignature extends BWActivitySignature {

	// begin-custom-code
	// add your own business code here
	// end-custom-code

	
	
	/**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * By default all activities have input.
	 * 
	 * Return false if activity doesn't want a InputTab.
	 *
	 * @return
	 */
    @Override
    public boolean hasInput() {
  			// begin-custom-code
  			// add your own business code here
  			// end-custom-code
        return true;
    }
   	
	/**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 * By default all activities have output.
	 * 
	 * Return false if activity doesn't want a OutputTab.
	 * 
	 * @return
	 */
    @Override
    public boolean hasOutput() {
  			// begin-custom-code
  			// add your own business code here
  			// end-custom-code
        return true;
    }
     
   /**
	* <!-- begin-custom-doc -->
	*
	* <!-- end-custom-doc -->
	* @generated
	*
	* Method to return the input element declaration of this activity.
	* @param config
	*			activity configuration
	* @return the input element declaration
	*/
    @Override
    public XSDElementDeclaration getInputType(final Configuration config) {
        XSDElementDeclaration inputType = null;
        final EObject configObject = getDefaultEMFConfigObject(config);
        if (configObject instanceof Hello) {
            final QName qname = ((Hello) configObject).getInputElementQName();
            if (qname != null) {
                inputType = ModelHelper.INSTANCE.getXSDElementByQName(configObject, qname);
            }
        }
        if (inputType == null) {
            inputType = HelloSchema.getInputType();
        }
  			// begin-custom-code
  			// add your own business code here
  			// end-custom-code
        return inputType;
    } 
   /**
	* <!-- begin-custom-doc -->
	* 
	* <!-- end-custom-doc -->
	* @generated
	*
	* Method to return the output element declaration of this activity.
	* @param config
	*			activity configuration
	* @return the output element declaration
	*/
    @Override
    public XSDElementDeclaration getOutputType(final Configuration config) {
        XSDElementDeclaration outPutType = null;
        final EObject configObject = getDefaultEMFConfigObject(config);
        if (configObject instanceof Hello) {
            final QName qname = ((Hello) configObject).getOutputElementQName();
            if (qname != null) {
                outPutType = ModelHelper.INSTANCE.getXSDElementByQName(configObject, qname);
            }
        }
        if (outPutType == null) {
            outPutType = HelloSchema.getOutputType();
        }
  			// begin-custom-code
  			// add your own business code here
  			// end-custom-code
        return outPutType;
    }

    /**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * Method to return the list of fault element declarations that this activity may throw.
	 * @param config
	 *            current configuration of the activity, in case the faults depend on how the activity is current configured
	 * @return list of elements or an empty list if none
	 */
    @Override
    public List<XSDElementDeclaration> getFaultTypes(final Configuration config) {
    	List<XSDElementDeclaration> faultType = null;
        faultType =  HelloSchema.getFaultElements();
			// begin-custom-code
			// add your own business code here
			// end-custom-code
		return faultType;
    }
}
