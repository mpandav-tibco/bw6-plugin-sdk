package com.example.bw.mytools.palette.mytools.runtime.fault;

import javax.xml.namespace.QName;
import org.genxdm.ProcessingContext;
import com.tibco.bw.runtime.ActivityContext;
import com.tibco.neo.localized.BundleMessage;
import org.genxdm.mutable.MutableModel;
import org.genxdm.mutable.NodeFactory;

// begin-custom-code
// add your own business code here
// end-custom-code

public class HelloFault extends MYTOOLSActivityBaseException {
	// begin-custom-code
	// add your own business code here
	// end-custom-code

	private static final long serialVersionUID = 1L;
	
	@SuppressWarnings("unused")
	private Object[] data = null;
	
	public <N> HelloFault(ActivityContext<N> activityContext, Integer code,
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
		return new QName("http://ns.example.com/bw/palette/mytools/Hello","HelloFault");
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
		N HelloFault = this.createFaultMessageElement(pcx);
		HelloFault = this.constructErrData(HelloFault, pcx);
		this.setData(HelloFault);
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
	 * @param HelloFault
	 *			the root element of fault		
	 * @param processingContext
	 *			XML processing context.  
	 * @return An XML Element which adheres to the fault schema of the activity
	 */
	private <N, A> N constructErrData(N HelloFault, ProcessingContext<N> processingContext) {
		MutableModel<N> mutableModel = processingContext.getMutableContext().getModel();
		
		NodeFactory<N> noteFactory = mutableModel.getFactory(HelloFault);
		
		// if the element's MinOccurs are 0, that means this element is optional and it's presence depends on the business logic
		N errorCode = noteFactory.createElement("", "errorCode", "");
		mutableModel.appendChild(HelloFault, errorCode);
		//set default value here, please set value by your business
		N errorCodevalueNode = noteFactory.createText("default value");
		mutableModel.appendChild(errorCode, errorCodevalueNode);
		
		// if the element's MinOccurs are 0, that means this element is optional and it's presence depends on the business logic
		N errorMsg = noteFactory.createElement("", "errorMsg", "");
		mutableModel.appendChild(HelloFault, errorMsg);
		//set default value here, please set value by your business
		N errorMsgvalueNode = noteFactory.createText("default value");
		mutableModel.appendChild(errorMsg, errorMsgvalueNode);
		// begin-custom-code
        // add your own business code here
        // end-custom-code
		return HelloFault;
	}

}
