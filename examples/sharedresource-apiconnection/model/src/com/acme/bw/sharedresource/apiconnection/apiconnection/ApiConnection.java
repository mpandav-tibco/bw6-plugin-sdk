/**
 */
package com.acme.bw.sharedresource.apiconnection.apiconnection;

import org.eclipse.emf.ecore.EObject;

/**
 * <!-- begin-user-doc -->
 * A representation of the model object '<em><b>Api Connection</b></em>'.
 * <!-- end-user-doc -->
 *
 * <p>
 * The following features are supported:
 * </p>
 * <ul>
 *   <li>{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getBaseUrl <em>Base Url</em>}</li>
 *   <li>{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getApiKey <em>Api Key</em>}</li>
 *   <li>{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getTimeout <em>Timeout</em>}</li>
 * </ul>
 *
 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionPackage#getApiConnection()
 * @model
 * @generated
 */
public interface ApiConnection extends EObject {
	/**
	 * Returns the value of the '<em><b>Base Url</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the value of the '<em>Base Url</em>' attribute.
	 * @see #setBaseUrl(String)
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionPackage#getApiConnection_BaseUrl()
	 * @model
	 * @generated
	 */
	String getBaseUrl();

	/**
	 * Sets the value of the '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getBaseUrl <em>Base Url</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @param value the new value of the '<em>Base Url</em>' attribute.
	 * @see #getBaseUrl()
	 * @generated
	 */
	void setBaseUrl(String value);

	/**
	 * Returns the value of the '<em><b>Api Key</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the value of the '<em>Api Key</em>' attribute.
	 * @see #setApiKey(String)
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionPackage#getApiConnection_ApiKey()
	 * @model
	 * @generated
	 */
	String getApiKey();

	/**
	 * Sets the value of the '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getApiKey <em>Api Key</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @param value the new value of the '<em>Api Key</em>' attribute.
	 * @see #getApiKey()
	 * @generated
	 */
	void setApiKey(String value);

	/**
	 * Returns the value of the '<em><b>Timeout</b></em>' attribute.
	 * The default value is <code>"30000"</code>.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the value of the '<em>Timeout</em>' attribute.
	 * @see #setTimeout(int)
	 * @see com.acme.bw.sharedresource.apiconnection.apiconnection.ApiconnectionPackage#getApiConnection_Timeout()
	 * @model default="30000"
	 * @generated
	 */
	int getTimeout();

	/**
	 * Sets the value of the '{@link com.acme.bw.sharedresource.apiconnection.apiconnection.ApiConnection#getTimeout <em>Timeout</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @param value the new value of the '<em>Timeout</em>' attribute.
	 * @see #getTimeout()
	 * @generated
	 */
	void setTimeout(int value);

} // ApiConnection
