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
		
	    @@VALIDATOR_PROPERTY_BLOCK@@
		// begin-custom-code
		// add your own business code here
		// end-custom-code
  	}
}
