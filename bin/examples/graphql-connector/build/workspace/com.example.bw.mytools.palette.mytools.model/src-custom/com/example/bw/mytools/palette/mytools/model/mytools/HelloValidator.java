package com.example.bw.mytools.palette.mytools.model.mytools;

import com.example.bw.mytools.palette.mytools.model.mytools.Hello;
import com.tibco.bw.validation.process.ActivityConfigurationValidator;
import com.tibco.bw.validation.process.ActivityValidationContext;
import com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage;
import com.example.bw.mytools.palette.mytools.model.utils.Messages;
import com.example.bw.mytools.palette.mytools.model.utils.MessageCode;
import org.eclipse.osgi.util.NLS;

// begin-custom-code
// add your own business code here
// end-custom-code

public class HelloValidator implements ActivityConfigurationValidator {	

	// begin-custom-code
	// add your own business code here
	// end-custom-code

	/**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 * Validates Activity model configuration.
	 * @param context
	 *			The activity validation context.Developers can retrieve following informations:
	 *          <li> Activity Configuration Model(EMF model)</li>
 	 *          <li> Name of the EventSource Activity</li>
     *          <li> Value of process property used in Activity Configuration</li>
     *          <li> Name of property configured in the Attribute Binding Field</li>
     *          <li> Name of the process</li><br>
	 */	
	@Override
	public void validateBWActivityConfiguration(ActivityValidationContext context) {
	    Hello model = (Hello) context.getActivityConfigurationModel();    	
		
	    String PropertyModul = context.getAttributeBindingPropertyName("Property");
		if(PropertyModul == null || "".equals(PropertyModul)){
		    String Property = model.getProperty(); 
		    if(Property == null || "".equals(Property)) {
		        String message = ""; //$NON-NLS-1$
		        message = NLS.bind(Messages.PALETTE_PARAMETER_VALUE_INVALID, new String[] {"Label"});
		        context.createError(message, null, MessageCode.PARAMETER_NOT_SPECIFIED, MyToolsPackage.eINSTANCE.getHello_Property());
		    }
		}	
		// begin-custom-code
		// add your own business code here
		// end-custom-code
  	}
}
