package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime.fault;

import javax.xml.namespace.QName;
import org.genxdm.ProcessingContext;
import com.tibco.bw.runtime.ActivityContext;
import com.tibco.neo.localized.BundleMessage;
import org.genxdm.mutable.MutableModel;
import org.genxdm.mutable.NodeFactory;

// begin-custom-code
// add your own business code here
// end-custom-code

public class @@ACTIVITY_NAME@@Fault extends @@PALETTE_UPPER@@ActivityBaseException {
	// begin-custom-code
	// add your own business code here
	// end-custom-code

	private static final long serialVersionUID = 1L;
	
	@SuppressWarnings("unused")
	private Object[] data = null;
	
	public <N> @@ACTIVITY_NAME@@Fault(ActivityContext<N> activityContext, Integer code,
			BundleMessage bundleMessage, Object[] data) {
		super(activityContext, code, bundleMessage, data);
		this.data = data;
	}
	
	/**
 	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 */
	public QName getFaultElementQName() {
		// begin-custom-code
        // add your own business code here
        // end-custom-code
		return new QName("@@NS_URI@@/@@ACTIVITY_NAME@@","@@ACTIVITY_NAME@@Fault");
	}
	/**
 	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * This method to set fault data according to design time
	 * @param processingContext
	 *			XML processing context.  
	 */
	public <N> void buildFault(ProcessingContext<N> pcx) {
		N @@ACTIVITY_NAME@@Fault = this.createFaultMessageElement(pcx);
		@@ACTIVITY_NAME@@Fault = this.constructErrData(@@ACTIVITY_NAME@@Fault, pcx);
		this.setData(@@ACTIVITY_NAME@@Fault);
		// begin-custom-code
        // add your own business code here
        // end-custom-code
	}
	
	/**
 	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * This method to generate fault data
	 * @param @@ACTIVITY_NAME@@Fault
	 *			the root element of fault		
	 * @param processingContext
	 *			XML processing context.  
	 * @return An XML Element which adheres to the fault schema of the activity
	 */
	private <N, A> N constructErrData(N @@ACTIVITY_NAME@@Fault, ProcessingContext<N> processingContext) {
		MutableModel<N> mutableModel = processingContext.getMutableContext().getModel();
		
		NodeFactory<N> noteFactory = mutableModel.getFactory(@@ACTIVITY_NAME@@Fault);
		
		// if the element's MinOccurs are 0, that means this element is optional and it's presence depends on the business logic
		N errorCode = noteFactory.createElement("", "errorCode", "");
		mutableModel.appendChild(@@ACTIVITY_NAME@@Fault, errorCode);
		//set default value here, please set value by your business
		N errorCodevalueNode = noteFactory.createText("default value");
		mutableModel.appendChild(errorCode, errorCodevalueNode);
		
		// if the element's MinOccurs are 0, that means this element is optional and it's presence depends on the business logic
		N errorMsg = noteFactory.createElement("", "errorMsg", "");
		mutableModel.appendChild(@@ACTIVITY_NAME@@Fault, errorMsg);
		//set default value here, please set value by your business
		N errorMsgvalueNode = noteFactory.createText("default value");
		mutableModel.appendChild(errorMsg, errorMsgvalueNode);
		// begin-custom-code
        // add your own business code here
        // end-custom-code
		return @@ACTIVITY_NAME@@Fault;
	}

}
