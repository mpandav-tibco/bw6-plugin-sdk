/**
 */
package com.example.bw.mytools.palette.mytools.model.mytools.impl;

import com.example.bw.mytools.palette.mytools.model.mytools.MyToolsFactory;
import com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage;
import com.example.bw.mytools.palette.mytools.model.mytools.Hello;

import org.eclipse.emf.ecore.EAttribute;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EPackage;

import org.eclipse.emf.ecore.impl.EPackageImpl;

import org.eclipse.emf.ecore.xml.type.XMLTypePackage;

/**
 * <!-- begin-user-doc -->
 * An implementation of the model <b>Package</b>.
 * <!-- end-user-doc -->
 * @generated
 */
public class MyToolsPackageImpl extends EPackageImpl implements MyToolsPackage {
	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	private EClass javaToJsonEClass = null;

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	private EAttribute priceOrder_AdvancedConfig = null;

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	private EAttribute priceOrder_OutputElementQName = null;

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	private EAttribute priceOrder_InputElementQName = null;

	/**
	 * Creates an instance of the model <b>Package</b>, registered with
	 * {@link org.eclipse.emf.ecore.EPackage.Registry EPackage.Registry} by the package
	 * package URI value.
	 * <p>Note: the correct way to create the package is via the static
	 * factory method {@link #init init()}, which also performs
	 * initialization of the package, or returns the registered package,
	 * if one already exists.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see org.eclipse.emf.ecore.EPackage.Registry
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage#eNS_URI
	 * @see #init()
	 * @generated
	 */
	private MyToolsPackageImpl() {
		super(eNS_URI, MyToolsFactory.eINSTANCE);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	private static boolean isInited = false;

	/**
	 * Creates, registers, and initializes the <b>Package</b> for this model, and for any others upon which it depends.
	 * 
	 * <p>This method is used to initialize {@link MyToolsPackage#eINSTANCE} when that field is accessed.
	 * Clients should not invoke it directly. Instead, they should simply access that field to obtain the package.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see #eNS_URI
	 * @see #createPackageContents()
	 * @see #initializePackageContents()
	 * @generated
	 */
	public static MyToolsPackage init() {
		if (isInited) return (MyToolsPackage)EPackage.Registry.INSTANCE.getEPackage(MyToolsPackage.eNS_URI);

		// Obtain or create and register package
		MyToolsPackageImpl theMyToolsPackage = (MyToolsPackageImpl)(EPackage.Registry.INSTANCE.get(eNS_URI) instanceof MyToolsPackageImpl ? EPackage.Registry.INSTANCE.get(eNS_URI) : new MyToolsPackageImpl());

		isInited = true;

		// Create package meta-data objects
		theMyToolsPackage.createPackageContents();

		// Initialize created meta-data
		theMyToolsPackage.initializePackageContents();

		// Mark meta-data to indicate it can't be changed
		theMyToolsPackage.freeze();

  
		// Update the registry and return the package
		EPackage.Registry.INSTANCE.put(MyToolsPackage.eNS_URI, theMyToolsPackage);
		return theMyToolsPackage;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EClass getHello() {
		return javaToJsonEClass;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EAttribute getHello_Property() {
		return (EAttribute)javaToJsonEClass.getEStructuralFeatures().get(0);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EAttribute getHello_AdvancedConfig() {
		return (EAttribute)javaToJsonEClass.getEStructuralFeatures().get(1);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EAttribute getHello_OutputElementQName() {
		return (EAttribute)javaToJsonEClass.getEStructuralFeatures().get(2);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EAttribute getHello_InputElementQName() {
		return (EAttribute)javaToJsonEClass.getEStructuralFeatures().get(3);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public MyToolsFactory getMyToolsFactory() {
		return (MyToolsFactory)getEFactoryInstance();
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	private boolean isCreated = false;

	/**
	 * Creates the meta-model objects for the package.  This method is
	 * guarded to have no affect on any invocation but its first.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public void createPackageContents() {
		if (isCreated) return;
		isCreated = true;

		// Create classes and their features
		javaToJsonEClass = createEClass(HELLO);
		createEAttribute(javaToJsonEClass, HELLO__PROPERTY);
		createEAttribute(javaToJsonEClass, HELLO__ADVANCEDCONFIG);
		createEAttribute(javaToJsonEClass, HELLO__OUTPUTELEMENTQNAME);
		createEAttribute(javaToJsonEClass, HELLO__INPUTELEMENTQNAME);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	private boolean isInitialized = false;

	/**
	 * Complete the initialization of the package and its meta-model.  This
	 * method is guarded to have no affect on any invocation but its first.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public void initializePackageContents() {
		if (isInitialized) return;
		isInitialized = true;

		// Initialize package
		setName(eNAME);
		setNsPrefix(eNS_PREFIX);
		setNsURI(eNS_URI);

		// Create type parameters

		// Set bounds for type parameters

		// Add supertypes to classes

		// Initialize classes and features; add operations and parameters
		initEClass(javaToJsonEClass, Hello.class, "Hello", !IS_ABSTRACT, !IS_INTERFACE, IS_GENERATED_INSTANCE_CLASS);
		initEAttribute(getHello_Property(), ecorePackage.getEString(), "Property", null, 0, 1, Hello.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

		initEAttribute(getHello_AdvancedConfig(), ecorePackage.getEString(), "AdvancedConfig", null, 0, 1, Hello.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

		initEAttribute(getHello_OutputElementQName(), XMLTypePackage.eINSTANCE.getQName(), "OutputElementQName", null, 0, 1, Hello.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

		initEAttribute(getHello_InputElementQName(), XMLTypePackage.eINSTANCE.getQName(), "InputElementQName", null, 0, 1, Hello.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

		// Create resource
		createResource(eNS_URI);

		// Create annotations
		// dkactivityconfig
		createDkactivityconfigAnnotations();
		// dkcontrolconfig
		createDkcontrolconfigAnnotations();
	}

	/**
	 * Initializes the annotations for <b>dkactivityconfig</b>.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	protected void createDkactivityconfigAnnotations() {
		String source = "dkactivityconfig";	
		addAnnotation
		  (javaToJsonEClass, 
		   source, 
		   new String[] {
			 "activitytype", "Synchronous",
			 "schemaType", "XSD Editor",
			 "schemaFile", "HelloSchema.xsd",
			 "inputelementname", "HelloInput",
			 "outputelementname", "HelloOutput",
			 "faultelementname", "HelloFault",
			 "helpdocuuid", "49c77885-49cb-400b-8456-55dfbad697b7"
		   });
	}

	/**
	 * Initializes the annotations for <b>dkcontrolconfig</b>.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	protected void createDkcontrolconfigAnnotations() {
		String source = "dkcontrolconfig";	
		addAnnotation
		  (getHello_Property(), 
		   source, 
		   new String[] {
			 "sectionName", "General",
			 "isRequired", "false",
			 "label", "Property",
			 "isModelProperty", "true",
			 "control", "Text",
			 "value", "",
			 "tooltip", ""
		   });
	}

} //MyToolsPackageImpl
