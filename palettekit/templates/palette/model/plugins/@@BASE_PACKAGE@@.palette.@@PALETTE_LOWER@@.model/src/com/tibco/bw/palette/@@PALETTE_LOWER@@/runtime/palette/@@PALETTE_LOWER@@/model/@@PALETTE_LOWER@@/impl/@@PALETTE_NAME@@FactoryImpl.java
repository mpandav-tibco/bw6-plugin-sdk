/**
 */
package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl;

import @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.*;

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
public class @@PALETTE_NAME@@FactoryImpl extends EFactoryImpl implements @@PALETTE_NAME@@Factory {
	/**
	 * Creates the default factory implementation.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public static @@PALETTE_NAME@@Factory init() {
		try {
			@@PALETTE_NAME@@Factory the@@PALETTE_NAME@@Factory = (@@PALETTE_NAME@@Factory)EPackage.Registry.INSTANCE.getEFactory(@@PALETTE_NAME@@Package.eNS_URI);
			if (the@@PALETTE_NAME@@Factory != null) {
				return the@@PALETTE_NAME@@Factory;
			}
		}
		catch (Exception exception) {
			EcorePlugin.INSTANCE.log(exception);
		}
		return new @@PALETTE_NAME@@FactoryImpl();
	}

	/**
	 * Creates an instance of the factory.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public @@PALETTE_NAME@@FactoryImpl() {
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
			case @@PALETTE_NAME@@Package.@@ACTIVITY_UPPER@@: return create@@ACTIVITY_NAME@@();
			default:
				throw new IllegalArgumentException("The class '" + eClass.getName() + "' is not a valid classifier");
		}
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public @@ACTIVITY_NAME@@ create@@ACTIVITY_NAME@@() {
		@@ACTIVITY_NAME@@Impl javaToJson = new @@ACTIVITY_NAME@@Impl();
		return javaToJson;
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	public @@PALETTE_NAME@@Package get@@PALETTE_NAME@@Package() {
		return (@@PALETTE_NAME@@Package)getEPackage();
	}

	/**
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @deprecated
	 * @generated
	 */
	@Deprecated
	public static @@PALETTE_NAME@@Package getPackage() {
		return @@PALETTE_NAME@@Package.eINSTANCE;
	}

} //@@PALETTE_NAME@@FactoryImpl
