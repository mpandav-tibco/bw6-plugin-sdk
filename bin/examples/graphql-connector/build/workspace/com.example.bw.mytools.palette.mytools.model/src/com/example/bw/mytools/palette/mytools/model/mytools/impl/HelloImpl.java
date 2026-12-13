/**
 */
package com.example.bw.mytools.palette.mytools.model.mytools.impl;

import com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage;
import com.example.bw.mytools.palette.mytools.model.mytools.Hello;

import org.eclipse.emf.common.notify.Notification;

import org.eclipse.emf.ecore.EClass;

import org.eclipse.emf.ecore.impl.ENotificationImpl;
import org.eclipse.emf.ecore.impl.EObjectImpl;

import javax.xml.namespace.QName;

/**
 * <!-- begin-user-doc -->
 * An implementation of the model object '<em><b>Java To Json</b></em>'.
 * <!-- end-user-doc -->
 * <p>
 * The following features are implemented:
 * <ul>
 *   <li>{@link com.example.bw.mytools.palette.mytools.model.mytools.impl.HelloImpl#getProperty <em>Java Class Resource</em>}</li>
 * </ul>
 * </p>
 *
 * @generated
 */
public class HelloImpl extends EObjectImpl implements Hello {
	/**
	 * The default value of the '{@link #getProperty() <em>Java Class Resource</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see #getProperty()
	 * @generated
	 * @ordered
	 */
	protected static final String PROPERTY_EDEFAULT = null;

	/**
	 * The cached value of the '{@link #getProperty() <em>Java Class Resource</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see #getProperty()
	 * @generated
	 * @ordered
	 */
	protected String property = PROPERTY_EDEFAULT;

	/**
	 * The default value of the '{@link #getAdvancedConfig() <em>Advanced Config</em>}' attribute.
	 * @see #getAdvancedConfig()
	 * @generated
	 */
	protected static final String ADVANCEDCONFIG_EDEFAULT = null;

	/**
	 * The cached value of the '{@link #getAdvancedConfig() <em>Advanced Config</em>}' attribute.
	 * @see #getAdvancedConfig()
	 * @generated
	 */
	protected String advancedConfig = ADVANCEDCONFIG_EDEFAULT;

	/**
	 * The cached value of the '{@link #getOutputElementQName() <em>Output Editor Element</em>}' reference.
	 * @see #getOutputElementQName()
	 * @generated
	 */
	protected QName outputElementQName;

	/**
	 * The cached value of the '{@link #getInputElementQName() <em>Input Editor Element</em>}' reference.
	 * @see #getInputElementQName()
	 * @generated
	 */
	protected QName inputElementQName;

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	protected HelloImpl() {
		super();
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	protected EClass eStaticClass() {
		return MyToolsPackage.Literals.HELLO;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public String getProperty() {
		return property;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public void setProperty(String newProperty) {
		String oldProperty = property;
		property = newProperty;
		if (eNotificationRequired())
			eNotify(new ENotificationImpl(this, Notification.SET, MyToolsPackage.HELLO__PROPERTY, oldProperty, property));
	}

	/**
	 * @generated
	 */
	public String getAdvancedConfig() {
		return advancedConfig;
	}

	/**
	 * @generated
	 */
	public void setAdvancedConfig(String newAdvancedConfig) {
		String oldAdvancedConfig = advancedConfig;
		advancedConfig = newAdvancedConfig;
		if (eNotificationRequired())
			eNotify(new ENotificationImpl(this, Notification.SET, MyToolsPackage.HELLO__ADVANCEDCONFIG, oldAdvancedConfig, advancedConfig));
	}

	/**
	 * @generated
	 */
	public QName getOutputElementQName() {
		return outputElementQName;
	}

	/**
	 * @generated
	 */
	public void setOutputElementQName(QName newOutputElementQName) {
		QName oldOutputElementQName = outputElementQName;
		outputElementQName = newOutputElementQName;
		if (eNotificationRequired())
			eNotify(new ENotificationImpl(this, Notification.SET, MyToolsPackage.HELLO__OUTPUTELEMENTQNAME, oldOutputElementQName, outputElementQName));
	}

	/**
	 * @generated
	 */
	public QName getInputElementQName() {
		return inputElementQName;
	}

	/**
	 * @generated
	 */
	public void setInputElementQName(QName newInputElementQName) {
		QName oldInputElementQName = inputElementQName;
		inputElementQName = newInputElementQName;
		if (eNotificationRequired())
			eNotify(new ENotificationImpl(this, Notification.SET, MyToolsPackage.HELLO__INPUTELEMENTQNAME, oldInputElementQName, inputElementQName));
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public Object eGet(int featureID, boolean resolve, boolean coreType) {
		switch (featureID) {
			case MyToolsPackage.HELLO__PROPERTY:
				return getProperty();
			case MyToolsPackage.HELLO__ADVANCEDCONFIG:
				return getAdvancedConfig();
			case MyToolsPackage.HELLO__OUTPUTELEMENTQNAME:
				return getOutputElementQName();
			case MyToolsPackage.HELLO__INPUTELEMENTQNAME:
				return getInputElementQName();
		}
		return super.eGet(featureID, resolve, coreType);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public void eSet(int featureID, Object newValue) {
		switch (featureID) {
			case MyToolsPackage.HELLO__PROPERTY:
				setProperty((String)newValue);
				return;
			case MyToolsPackage.HELLO__ADVANCEDCONFIG:
				setAdvancedConfig((String)newValue);
				return;
			case MyToolsPackage.HELLO__OUTPUTELEMENTQNAME:
				setOutputElementQName((QName)newValue);
				return;
			case MyToolsPackage.HELLO__INPUTELEMENTQNAME:
				setInputElementQName((QName)newValue);
				return;
		}
		super.eSet(featureID, newValue);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public void eUnset(int featureID) {
		switch (featureID) {
			case MyToolsPackage.HELLO__PROPERTY:
				setProperty(PROPERTY_EDEFAULT);
				return;
			case MyToolsPackage.HELLO__ADVANCEDCONFIG:
				setAdvancedConfig(ADVANCEDCONFIG_EDEFAULT);
				return;
			case MyToolsPackage.HELLO__OUTPUTELEMENTQNAME:
				setOutputElementQName((QName)null);
				return;
			case MyToolsPackage.HELLO__INPUTELEMENTQNAME:
				setInputElementQName((QName)null);
				return;
		}
		super.eUnset(featureID);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public boolean eIsSet(int featureID) {
		switch (featureID) {
			case MyToolsPackage.HELLO__PROPERTY:
				return PROPERTY_EDEFAULT == null ? property != null : !PROPERTY_EDEFAULT.equals(property);
			case MyToolsPackage.HELLO__ADVANCEDCONFIG:
				return ADVANCEDCONFIG_EDEFAULT == null ? advancedConfig != null : !ADVANCEDCONFIG_EDEFAULT.equals(advancedConfig);
			case MyToolsPackage.HELLO__OUTPUTELEMENTQNAME:
				return outputElementQName != null;
			case MyToolsPackage.HELLO__INPUTELEMENTQNAME:
				return inputElementQName != null;
		}
		return super.eIsSet(featureID);
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public String toString() {
		if (eIsProxy()) return super.toString();

		StringBuffer result = new StringBuffer(super.toString());
		result.append(" (Property: ");
		result.append(property);
		result.append(')');
		return result.toString();
	}

} //HelloImpl
