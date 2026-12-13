/**
 */
package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package;
import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@;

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
 *   <li>{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@ACTIVITY_NAME@@Impl#get@@PROPERTY_NAME_CAMEL@@ <em>Java Class Resource</em>}</li>
 * </ul>
 * </p>
 *
 * @generated
 */
public class @@ACTIVITY_NAME@@Impl extends EObjectImpl implements @@ACTIVITY_NAME@@ {
	/**
	 * The default value of the '{@link #get@@PROPERTY_NAME_CAMEL@@() <em>Java Class Resource</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see #get@@PROPERTY_NAME_CAMEL@@()
	 * @generated
	 * @ordered
	 */
	protected static final String @@PROPERTY_NAME_UPPER@@_EDEFAULT = null;

	/**
	 * The cached value of the '{@link #get@@PROPERTY_NAME_CAMEL@@() <em>Java Class Resource</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see #get@@PROPERTY_NAME_CAMEL@@()
	 * @generated
	 * @ordered
	 */
	protected String @@PROPERTY_NAME@@ = @@PROPERTY_NAME_UPPER@@_EDEFAULT;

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
	protected @@ACTIVITY_NAME@@Impl() {
		super();
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	protected EClass eStaticClass() {
		return @@PALETTE_NAME@@Package.Literals.@@ACTIVITY_UPPER@@;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public String get@@PROPERTY_NAME_CAMEL@@() {
		return @@PROPERTY_NAME@@;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public void set@@PROPERTY_NAME_CAMEL@@(String new@@PROPERTY_NAME_CAMEL@@) {
		String old@@PROPERTY_NAME_CAMEL@@ = @@PROPERTY_NAME@@;
		@@PROPERTY_NAME@@ = new@@PROPERTY_NAME_CAMEL@@;
		if (eNotificationRequired())
			eNotify(new ENotificationImpl(this, Notification.SET, @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__@@PROPERTY_NAME_UPPER@@, old@@PROPERTY_NAME_CAMEL@@, @@PROPERTY_NAME@@));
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
			eNotify(new ENotificationImpl(this, Notification.SET, @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__ADVANCEDCONFIG, oldAdvancedConfig, advancedConfig));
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
			eNotify(new ENotificationImpl(this, Notification.SET, @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__OUTPUTELEMENTQNAME, oldOutputElementQName, outputElementQName));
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
			eNotify(new ENotificationImpl(this, Notification.SET, @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__INPUTELEMENTQNAME, oldInputElementQName, inputElementQName));
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@Override
	public Object eGet(int featureID, boolean resolve, boolean coreType) {
		switch (featureID) {
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__@@PROPERTY_NAME_UPPER@@:
				return get@@PROPERTY_NAME_CAMEL@@();
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__ADVANCEDCONFIG:
				return getAdvancedConfig();
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__OUTPUTELEMENTQNAME:
				return getOutputElementQName();
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__INPUTELEMENTQNAME:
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
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__@@PROPERTY_NAME_UPPER@@:
				set@@PROPERTY_NAME_CAMEL@@((String)newValue);
				return;
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__ADVANCEDCONFIG:
				setAdvancedConfig((String)newValue);
				return;
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__OUTPUTELEMENTQNAME:
				setOutputElementQName((QName)newValue);
				return;
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__INPUTELEMENTQNAME:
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
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__@@PROPERTY_NAME_UPPER@@:
				set@@PROPERTY_NAME_CAMEL@@(@@PROPERTY_NAME_UPPER@@_EDEFAULT);
				return;
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__ADVANCEDCONFIG:
				setAdvancedConfig(ADVANCEDCONFIG_EDEFAULT);
				return;
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__OUTPUTELEMENTQNAME:
				setOutputElementQName((QName)null);
				return;
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__INPUTELEMENTQNAME:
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
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__@@PROPERTY_NAME_UPPER@@:
				return @@PROPERTY_NAME_UPPER@@_EDEFAULT == null ? @@PROPERTY_NAME@@ != null : !@@PROPERTY_NAME_UPPER@@_EDEFAULT.equals(@@PROPERTY_NAME@@);
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__ADVANCEDCONFIG:
				return ADVANCEDCONFIG_EDEFAULT == null ? advancedConfig != null : !ADVANCEDCONFIG_EDEFAULT.equals(advancedConfig);
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__OUTPUTELEMENTQNAME:
				return outputElementQName != null;
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@__INPUTELEMENTQNAME:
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
		result.append(" (@@PROPERTY_NAME_CAMEL@@: ");
		result.append(@@PROPERTY_NAME@@);
		result.append(')');
		return result.toString();
	}

} //@@ACTIVITY_NAME@@Impl
