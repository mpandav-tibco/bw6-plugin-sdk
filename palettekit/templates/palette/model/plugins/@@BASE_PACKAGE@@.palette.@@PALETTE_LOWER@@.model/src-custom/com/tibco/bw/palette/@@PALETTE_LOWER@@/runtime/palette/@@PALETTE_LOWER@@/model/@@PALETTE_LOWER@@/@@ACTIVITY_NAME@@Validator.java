package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;
import com.tibco.bw.validation.process.ActivityConfigurationValidator;
import com.tibco.bw.validation.process.ActivityValidationContext;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.utils.Messages;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.utils.MessageCode;
import org.eclipse.osgi.util.NLS;

// begin-custom-code
// add your own business code here
// end-custom-code

public class @@ACTIVITY_NAME@@Validator implements ActivityConfigurationValidator {	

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
	    @@ACTIVITY_NAME@@ model = (@@ACTIVITY_NAME@@) context.getActivityConfigurationModel();    	
		
	    String @@PROPERTY_NAME_CAMEL@@Modul = context.getAttributeBindingPropertyName("@@PROPERTY_NAME_CAMEL@@");
		if(@@PROPERTY_NAME_CAMEL@@Modul == null || "".equals(@@PROPERTY_NAME_CAMEL@@Modul)){
		    String @@PROPERTY_NAME_CAMEL@@ = model.get@@PROPERTY_NAME_CAMEL@@(); 
		    if(@@PROPERTY_NAME_CAMEL@@ == null || "".equals(@@PROPERTY_NAME_CAMEL@@)) {
		        String message = ""; //$NON-NLS-1$
		        message = NLS.bind(Messages.PALETTE_PARAMETER_VALUE_INVALID, new String[] {"Label"});
		        context.createError(message, null, MessageCode.PARAMETER_NOT_SPECIFIED, @@PALETTE_NAME@@Package.eINSTANCE.get@@ACTIVITY_NAME@@_@@PROPERTY_NAME_CAMEL@@());
		    }
		}	
		// begin-custom-code
		// add your own business code here
		// end-custom-code
  	}
}
