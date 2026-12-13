/**
 */
package com.acme.bw.sharedresource.apiconnection.apiconnection;

import org.eclipse.emf.ecore.EAttribute;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EPackage;

/**
 * <!-- begin-user-doc -->
 * The <b>Package</b> for the model.
 * It contains accessors for the meta objects to represent
 * <ul>
 *   <li>each class,</li>
 *   <li>each feature of each class,</li>
 *   <li>each enum,</li>
 *   <li>and each data type</li>
 * </ul>
 * <!-- end-user-doc -->
 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionFactory
 * @model kind="package"
 * @generated
 */
public interface ApiconnectionPackage extends EPackage {
	/**
	 * The package name.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNAME = "apiconnection";

	/**
	 * The package namespace URI.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNS_URI = "http://ns.acme.com/bw/sharedresource/apiconnection";

	/**
	 * The package namespace name.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNS_PREFIX = "apiconnection";

	/**
	 * The singleton instance of the package.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	ApiconnectionPackage eINSTANCE = com.acme.bw.sharedresource.apiconnection.apiconnection.impl.ApiconnectionPackageImpl.init();

	/**
	 * The meta object id for the '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.impl.ApiConnectionImpl <em>Api Connection</em>}' class.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.impl.ApiConnectionImpl
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.impl.ApiconnectionPackageImpl#getApiConnection()
	 * @generated
	 */
	int API_CONNECTION = 0;

	/**
	 * The feature id for the '<em><b>Base Url</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int API_CONNECTION__BASE_URL = 0;

	/**
	 * The feature id for the '<em><b>Api Key</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int API_CONNECTION__API_KEY = 1;

	/**
	 * The feature id for the '<em><b>Timeout</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int API_CONNECTION__TIMEOUT = 2;

	/**
	 * The number of structural features of the '<em>Api Connection</em>' class.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int API_CONNECTION_FEATURE_COUNT = 3;


	/**
	 * Returns the meta object for class '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection <em>Api Connection</em>}'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the meta object for class '<em>Api Connection</em>'.
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection
	 * @generated
	 */
	EClass getApiConnection();

	/**
	 * Returns the meta object for the attribute '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getBaseUrl <em>Base Url</em>}'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the meta object for the attribute '<em>Base Url</em>'.
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getBaseUrl()
	 * @see #getApiConnection()
	 * @generated
	 */
	EAttribute getApiConnection_BaseUrl();

	/**
	 * Returns the meta object for the attribute '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getApiKey <em>Api Key</em>}'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the meta object for the attribute '<em>Api Key</em>'.
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getApiKey()
	 * @see #getApiConnection()
	 * @generated
	 */
	EAttribute getApiConnection_ApiKey();

	/**
	 * Returns the meta object for the attribute '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getTimeout <em>Timeout</em>}'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the meta object for the attribute '<em>Timeout</em>'.
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getTimeout()
	 * @see #getApiConnection()
	 * @generated
	 */
	EAttribute getApiConnection_Timeout();

	/**
	 * Returns the factory that creates the instances of the model.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the factory that creates the instances of the model.
	 * @generated
	 */
	ApiconnectionFactory getApiconnectionFactory();

	/**
	 * <!-- begin-user-doc -->
	 * Defines literals for the meta objects that represent
	 * <ul>
	 *   <li>each class,</li>
	 *   <li>each feature of each class,</li>
	 *   <li>each enum,</li>
	 *   <li>and each data type</li>
	 * </ul>
	 * <!-- end-user-doc -->
	 * @generated
	 */
	interface Literals {
		/**
		 * The meta object literal for the '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.impl.ApiConnectionImpl <em>Api Connection</em>}' class.
		 * <!-- begin-user-doc -->
		 * <!-- end-user-doc -->
		 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.impl.ApiConnectionImpl
		 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.impl.ApiconnectionPackageImpl#getApiConnection()
		 * @generated
		 */
		EClass API_CONNECTION = eINSTANCE.getApiConnection();

		/**
		 * The meta object literal for the '<em><b>Base Url</b></em>' attribute feature.
		 * <!-- begin-user-doc -->
		 * <!-- end-user-doc -->
		 * @generated
		 */
		EAttribute API_CONNECTION__BASE_URL = eINSTANCE.getApiConnection_BaseUrl();

		/**
		 * The meta object literal for the '<em><b>Api Key</b></em>' attribute feature.
		 * <!-- begin-user-doc -->
		 * <!-- end-user-doc -->
		 * @generated
		 */
		EAttribute API_CONNECTION__API_KEY = eINSTANCE.getApiConnection_ApiKey();

		/**
		 * The meta object literal for the '<em><b>Timeout</b></em>' attribute feature.
		 * <!-- begin-user-doc -->
		 * <!-- end-user-doc -->
		 * @generated
		 */
		EAttribute API_CONNECTION__TIMEOUT = eINSTANCE.getApiConnection_Timeout();

	}

} //ApiconnectionPackage
