/**
 */
package com.acme.bw.sharedresource.apiconnection.apiconnection.impl;

import com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection;
import com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionFactory;
import com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionPackage;

import org.eclipse.emf.ecore.EAttribute;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EPackage;

import org.eclipse.emf.ecore.impl.EPackageImpl;

/**
 * <!-- begin-user-doc -->
 * An implementation of the model <b>Package</b>.
 * <!-- end-user-doc -->
 * @generated
 */
public class ApiconnectionPackageImpl extends EPackageImpl implements ApiconnectionPackage {
	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	private EClass apiConnectionEClass = null;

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
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionPackage#eNS_URI
	 * @see #init()
	 * @generated
	 */
	private ApiconnectionPackageImpl() {
		super(eNS_URI, ApiconnectionFactory.eINSTANCE);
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
	 * <p>This method is used to initialize {@link ApiconnectionPackage#eINSTANCE} when that field is accessed.
	 * Clients should not invoke it directly. Instead, they should simply access that field to obtain the package.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see #eNS_URI
	 * @see #createPackageContents()
	 * @see #initializePackageContents()
	 * @generated
	 */
	public static ApiconnectionPackage init() {
		if (isInited) return (ApiconnectionPackage)EPackage.Registry.INSTANCE.getEPackage(ApiconnectionPackage.eNS_URI);

		// Obtain or create and register package
		Object registeredApiconnectionPackage = EPackage.Registry.INSTANCE.get(eNS_URI);
		ApiconnectionPackageImpl theApiconnectionPackage = registeredApiconnectionPackage instanceof ApiconnectionPackageImpl ? (ApiconnectionPackageImpl)registeredApiconnectionPackage : new ApiconnectionPackageImpl();

		isInited = true;

		// Create package meta-data objects
		theApiconnectionPackage.createPackageContents();

		// Initialize created meta-data
		theApiconnectionPackage.initializePackageContents();

		// Mark meta-data to indicate it can't be changed
		theApiconnectionPackage.freeze();

		// Update the registry and return the package
		EPackage.Registry.INSTANCE.put(ApiconnectionPackage.eNS_URI, theApiconnectionPackage);
		return theApiconnectionPackage;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public EClass getApiConnection() {
		return apiConnectionEClass;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public EAttribute getApiConnection_BaseUrl() {
		return (EAttribute)apiConnectionEClass.getEStructuralFeatures().get(0);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public EAttribute getApiConnection_ApiKey() {
		return (EAttribute)apiConnectionEClass.getEStructuralFeatures().get(1);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public EAttribute getApiConnection_Timeout() {
		return (EAttribute)apiConnectionEClass.getEStructuralFeatures().get(2);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public ApiconnectionFactory getApiconnectionFactory() {
		return (ApiconnectionFactory)getEFactoryInstance();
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
		apiConnectionEClass = createEClass(API_CONNECTION);
		createEAttribute(apiConnectionEClass, API_CONNECTION__BASE_URL);
		createEAttribute(apiConnectionEClass, API_CONNECTION__API_KEY);
		createEAttribute(apiConnectionEClass, API_CONNECTION__TIMEOUT);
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
		initEClass(apiConnectionEClass, ApiConnection.class, "ApiConnection", !IS_ABSTRACT, !IS_INTERFACE, IS_GENERATED_INSTANCE_CLASS);
		initEAttribute(getApiConnection_BaseUrl(), ecorePackage.getEString(), "baseUrl", null, 0, 1, ApiConnection.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);
		initEAttribute(getApiConnection_ApiKey(), ecorePackage.getEString(), "apiKey", null, 0, 1, ApiConnection.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);
		initEAttribute(getApiConnection_Timeout(), ecorePackage.getEInt(), "timeout", "30000", 0, 1, ApiConnection.class, !IS_TRANSIENT, !IS_VOLATILE, IS_CHANGEABLE, !IS_UNSETTABLE, !IS_ID, IS_UNIQUE, !IS_DERIVED, IS_ORDERED);

		// Create resource
		createResource(eNS_URI);
	}

} //ApiconnectionPackageImpl
