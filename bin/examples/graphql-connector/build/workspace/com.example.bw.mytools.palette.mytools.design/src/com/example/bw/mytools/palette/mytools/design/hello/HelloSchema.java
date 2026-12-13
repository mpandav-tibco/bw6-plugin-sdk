package com.example.bw.mytools.palette.mytools.design.hello;
import org.eclipse.xsd.XSDElementDeclaration;
import com.tibco.bw.design.api.BWExtensionActivitySchema;
import com.tibco.bw.design.util.XSDUtility;
import java.io.InputStream;
import org.eclipse.xsd.XSDCompositor;
import org.eclipse.xsd.XSDModelGroup;
import org.eclipse.xsd.XSDSchema;
import java.util.ArrayList;
import java.util.List;

// begin-custom-code
// add your own business code here
// end-custom-code

public class HelloSchema extends BWExtensionActivitySchema {

	// begin-custom-code
	// add your own business code here
	// end-custom-code

	public static HelloSchema INSTANCE = new HelloSchema();

    public static final String SCHEMA_NAMESPACE = "http://ns.example.com/bw/palette/mytools/Hello";
    /**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * File location.
	 */
	private static final String SCHEMA_FILE_PATH = "/schema/HelloSchema.xsd";
    /**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * The name of the input element.
	 */
	private static final String INPUT_TYPE_ELEMENT_NAME = "HelloInput";
    /**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * The name of the output element.
	 */
	private static final String OUTPUT_TYPE_ELEMENT_NAME = "HelloOutput";
    /**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * The name of the fault elements
	 */
    private static final String[] MYTOOLS_PLUGIN_FAULT_TYPE_ELEMENT_NAMES = new String[] { "HelloFault" }; //$NON-NLS-1$
    /**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * Get the input element according to the input name.
	 *
	 * @return input element
	 */
	public static XSDElementDeclaration getInputType() {
     	XSDSchema activitySignatureSchema = INSTANCE.loadSchema();
		XSDElementDeclaration activityInputType = null;
		if (activitySignatureSchema != null) {
			activityInputType = activitySignatureSchema.resolveElementDeclaration(INPUT_TYPE_ELEMENT_NAME);
		}
		// begin-custom-code
		// add your own business code here
		// end-custom-code
		return activityInputType;
	}

	/**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * Get the output element according to the output name.
	 *
	 * @return output element
	 */
	public static XSDElementDeclaration getOutputType() {
     	XSDSchema activitySignatureSchema = INSTANCE.loadSchema(); 
		XSDElementDeclaration activityOutputType = null;
		if (activitySignatureSchema != null) {
			activityOutputType = activitySignatureSchema.resolveElementDeclaration(OUTPUT_TYPE_ELEMENT_NAME);
		}
		// begin-custom-code
		// add your own business code here
		// end-custom-code
		return activityOutputType;
	}	
	/**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * Get the fault elements according to the fault names.
	 *
	 * @return list of fault elements
	 */
   public static List<XSDElementDeclaration> getFaultElements() {
      List<XSDElementDeclaration> faultTypeElements = new ArrayList<XSDElementDeclaration>();
      XSDSchema faultSchema = INSTANCE.loadSchema(); 
      if(faultSchema != null) {
         for (String faultElementName : MYTOOLS_PLUGIN_FAULT_TYPE_ELEMENT_NAMES) {
            XSDElementDeclaration faultTypesElement = faultSchema.resolveElementDeclaration(faultElementName);
            if(faultTypesElement != null) {
               faultTypeElements.add(faultTypesElement);
            }
         }
      }
      
      // begin-custom-code
      // add your own business code here
      // end-custom-code
      return faultTypeElements;
    }
	
	/**
	 * <!-- begin-custom-doc -->
	 * 
	 * <!-- end-custom-doc -->
	 * @generated
	 *
	 * Use the Java class loader to find and create a stream to the resource based on schema location in the workspace.
	 * @return stream to read the schema resource.	
	 */
	/**
	 * Creates and compiles an editable schema for the Input/Output Editor.
	 */
	public static XSDSchema newEditorSchema(final boolean output) {
		final XSDSchema schema = XSDUtility.createSchema(SCHEMA_NAMESPACE);
		final String rootName = output ? OUTPUT_TYPE_ELEMENT_NAME : INPUT_TYPE_ELEMENT_NAME;
		final XSDModelGroup group = XSDUtility.addComplexTypeElement(
				schema, rootName, rootName + "Type", XSDCompositor.SEQUENCE_LITERAL);
		XSDUtility.addSimpleTypeElement(group, "sample", "string", 0, 1);
		return INSTANCE.compileSchema(schema);
	}

	@Override
	protected InputStream getSchemaAsInputStream() {
		return this.getClass().getResourceAsStream(SCHEMA_FILE_PATH);
	}
	
}
