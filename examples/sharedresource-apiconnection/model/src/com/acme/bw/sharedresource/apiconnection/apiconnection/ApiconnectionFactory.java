/**
 */
package com.acme.bw.sharedresource.apiconnection.apiconnection;

import org.eclipse.emf.ecore.EFactory;

/**
 * <!-- begin-user-doc -->
 * The <b>Factory</b> for the model.
 * It provides a create method for each non-abstract class of the model.
 * <!-- end-user-doc -->
 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionPackage
 * @generated
 */
public interface ApiconnectionFactory extends EFactory {
	/**
	 * The singleton instance of the factory.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	ApiconnectionFactory eINSTANCE = com.acme.bw.sharedresource.apiconnection.apiconnection.impl.ApiconnectionFactoryImpl.init();

	/**
	 * Returns a new object of class '<em>Api Connection</em>'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return a new object of class '<em>Api Connection</em>'.
	 * @generated
	 */
	ApiConnection createApiConnection();

	/**
	 * Returns the package supported by this factory.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the package supported by this factory.
	 * @generated
	 */
	ApiconnectionPackage getApiconnectionPackage();

} //ApiconnectionFactory
