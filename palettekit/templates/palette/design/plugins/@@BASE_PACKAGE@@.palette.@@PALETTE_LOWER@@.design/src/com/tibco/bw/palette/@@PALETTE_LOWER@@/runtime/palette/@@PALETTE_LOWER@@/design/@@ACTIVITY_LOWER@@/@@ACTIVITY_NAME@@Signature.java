package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design.@@ACTIVITY_LOWER@@;

import java.util.List;

import javax.xml.namespace.QName;

import org.eclipse.emf.ecore.EObject;
import org.eclipse.xsd.XSDElementDeclaration;
import com.tibco.bw.design.api.BWActivitySignature;
import com.tibco.bw.design.util.ModelHelper;
import com.tibco.bw.model.activityconfig.Configuration;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;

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
public class @@ACTIVITY_NAME@@Signature extends BWActivitySignature {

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
        return @@HAS_INPUT@@;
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
        return @@HAS_OUTPUT@@;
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
        if (configObject instanceof @@ACTIVITY_NAME@@) {
            final QName qname = ((@@ACTIVITY_NAME@@) configObject).getInputElementQName();
            if (qname != null) {
                inputType = ModelHelper.INSTANCE.getXSDElementByQName(configObject, qname);
            }
        }
        if (inputType == null) {
            inputType = @@ACTIVITY_NAME@@Schema.getInputType();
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
        if (configObject instanceof @@ACTIVITY_NAME@@) {
            final QName qname = ((@@ACTIVITY_NAME@@) configObject).getOutputElementQName();
            if (qname != null) {
                outPutType = ModelHelper.INSTANCE.getXSDElementByQName(configObject, qname);
            }
        }
        if (outPutType == null) {
            outPutType = @@ACTIVITY_NAME@@Schema.getOutputType();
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
        faultType =  @@ACTIVITY_NAME@@Schema.getFaultElements();
			// begin-custom-code
			// add your own business code here
			// end-custom-code
		return faultType;
    }
}
