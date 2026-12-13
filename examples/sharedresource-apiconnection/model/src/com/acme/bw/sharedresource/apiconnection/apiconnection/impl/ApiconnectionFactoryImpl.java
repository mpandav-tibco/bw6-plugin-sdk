/**
 */
package com.acme.bw.sharedresource.apiconnection.apiconnection.impl;

import com.acme.bw.sharedresource.apiconnection.apiconnection.*;

import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EObject;
import org.eclipse.emf.ecore.EPackage;

import org.eclipse.emf.ecore.impl.EFactoryImpl;

import org.eclipse.emf.ecore.plugin.EcorePlugin;

/**
 * <!-- begin-user-doc -->
 * An implementation of the model <b>Factory</b>.
 * <!-- end-user-doc -->
 * @generated
 */
public class ApiconnectionFactoryImpl extends EFactoryImpl implements ApiconnectionFactory {
	/**
	 * Creates the default factory implementation.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public static ApiconnectionFactory init() {
		try {
			ApiconnectionFactory theApiconnectionFactory = (ApiconnectionFactory)EPackage.Registry.INSTANCE.getEFactory(ApiconnectionPackage.eNS_URI);
			if (theApiconnectionFactory != null) {
				return theApiconnectionFactory;
			}
		}
		catch (Exception exception) {
			EcorePlugin.INSTANCE.log(exception);
		}
		return new ApiconnectionFactoryImpl();
	}

	/**
	 * Creates an instance of the factory.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public ApiconnectionFactoryImpl() {
		super();
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public EObject create(EClass eClass) {
		switch (eClass.getClassifierID()) {
			case ApiconnectionPackage.API_CONNECTION: return createApiConnection();
			default:
				throw new IllegalArgumentException("The class '" + eClass.getName() + "' is not a valid classifier");
		}
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public ApiConnection createApiConnection() {
		ApiConnectionImpl apiConnection = new ApiConnectionImpl();
		return apiConnection;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public ApiconnectionPackage getApiconnectionPackage() {
		return (ApiconnectionPackage)getEPackage();
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @deprecated
	 * @generated
	 */
	@Deprecated
	public static ApiconnectionPackage getPackage() {
		return ApiconnectionPackage.eINSTANCE;
	}

} //ApiconnectionFactoryImpl
