/**
 */
package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Factory;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;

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
public class @@PALETTE_NAME@@PackageImpl extends EPackageImpl implements @@PALETTE_NAME@@Package {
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
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package#eNS_URI
	 * @see #init()
	 * @generated
	 */
	private @@PALETTE_NAME@@PackageImpl() {
		super(eNS_URI, @@PALETTE_NAME@@Factory.eINSTANCE);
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
	 * <p>This method is used to initialize {@link @@PALETTE_NAME@@Package#eINSTANCE} when that field is accessed.
	 * Clients should not invoke it directly. Instead, they should simply access that field to obtain the package.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see #eNS_URI
	 * @see #createPackageContents()
	 * @see #initializePackageContents()
	 * @generated
	 */
	public static @@PALETTE_NAME@@Package init() {
		if (isInited) return (@@PALETTE_NAME@@Package)EPackage.Registry.INSTANCE.getEPackage(@@PALETTE_NAME@@Package.eNS_URI);

		// Obtain or create and register package
		@@PALETTE_NAME@@PackageImpl the@@PALETTE_NAME@@Package = (@@PALETTE_NAME@@PackageImpl)(EPackage.Registry.INSTANCE.get(eNS_URI) instanceof @@PALETTE_NAME@@PackageImpl ? EPackage.Registry.INSTANCE.get(eNS_URI) : new @@PALETTE_NAME@@PackageImpl());

		isInited = true;

		// Create package meta-data objects
		the@@PALETTE_NAME@@Package.createPackageContents();

		// Initialize created meta-data
		the@@PALETTE_NAME@@Package.initializePackageContents();

		// Mark meta-data to indicate it can't be changed
		the@@PALETTE_NAME@@Package.freeze();

  
		// Update the registry and return the package
		EPackage.Registry.INSTANCE.put(@@PALETTE_NAME@@Package.eNS_URI, the@@PALETTE_NAME@@Package);
		return the@@PALETTE_NAME@@Package;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EClass get@@ACTIVITY_NAME@@() {
		return javaToJsonEClass;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EAttribute get@@ACTIVITY_NAME@@_@@PROPERTY_NAME_CAMEL@@() {
		return (EAttribute)javaToJsonEClass.getEStructuralFeatures().get(0);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EAttribute get@@ACTIVITY_NAME@@_AdvancedConfig() {
		return (EAttribute)javaToJsonEClass.getEStructuralFeatures().get(1);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EAttribute get@@ACTIVITY_NAME@@_OutputElementQName() {
		return (EAttribute)javaToJsonEClass.getEStructuralFeatures().get(2);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public EAttribute get@@ACTIVITY_NAME@@_InputElementQName() {
		return (EAttribute)javaToJsonEClass.getEStructuralFeatures().get(3);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public @@PALETTE_NAME@@Factory get@@PALETTE_NAME@@Factory() {
		return (@@PALETTE_NAME@@Factory)getEFactoryInstance();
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
		javaToJsonEClass = createEClass(@@ACTIVITY_UPPER@@);
		createEAttribute(javaToJsonEClass, @@ACTIVITY_UPPER@@__@@PROPERTY_NAME_UPPER@@);
		createEAttribute(javaToJsonEClass, @@ACTIVITY_UPPER@@__ADVANCEDCONFIG);
		createEAttribute(javaToJsonEClass, @@ACTIVITY_UPPER@@__OUTPUTELEMENTQNAME);
		createEAttribute(javaToJsonEClass, @@ACTIVITY_UPPER@@__INPUTELEMENTQNAME);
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
		initEClass(javaToJsonEClass, @@ACTIVITY_NAME@@.class, "@@ACTIVITY_NAME@@", !IS_ABSTRACT, !IS_INTERFACE, IS_GENERATED_INSTANCE_CLASS);
		initEAttribute(get@@ACTIVITY_NAME@@_@@PROPERTY_NAME_CAMEL@@(), ecorePackage.getEString(), "@@PROPERTY_NAME_CAMEL@@", null, 0, 1, @@ACTIVITY_NAME@@.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

		initEAttribute(get@@ACTIVITY_NAME@@_AdvancedConfig(), ecorePackage.getEString(), "AdvancedConfig", null, 0, 1, @@ACTIVITY_NAME@@.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

		initEAttribute(get@@ACTIVITY_NAME@@_OutputElementQName(), XMLTypePackage.eINSTANCE.getQName(), "OutputElementQName", null, 0, 1, @@ACTIVITY_NAME@@.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

		initEAttribute(get@@ACTIVITY_NAME@@_InputElementQName(), XMLTypePackage.eINSTANCE.getQName(), "InputElementQName", null, 0, 1, @@ACTIVITY_NAME@@.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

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
			 "activitytype", "@@ACTIVITY_TYPE_ECORE@@",
			 "schemaType", "XSD Editor",
			 "schemaFile", "@@ACTIVITY_NAME@@Schema.xsd",
			 "inputelementname", "@@ACTIVITY_NAME@@Input",
			 "outputelementname", "@@ACTIVITY_NAME@@Output",
			 "faultelementname", "@@ACTIVITY_NAME@@Fault",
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
		  (get@@ACTIVITY_NAME@@_@@PROPERTY_NAME_CAMEL@@(), 
		   source, 
		   new String[] {
			 "sectionName", "General",
			 "isRequired", "false",
			 "label", "@@PROPERTY_LABEL@@",
			 "isModelProperty", "true",
			 "control", "Text",
			 "value", "@@PROPERTY_DEFAULT@@",
			 "tooltip", "@@PROPERTY_TOOLTIP@@"
		   });
	}

} //@@PALETTE_NAME@@PackageImpl
