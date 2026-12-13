/**
 */
package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@;

import org.eclipse.emf.ecore.EAttribute;
import org.eclipse.emf.ecore.EClass;
import org.eclipse.emf.ecore.EPackage;
import org.eclipse.emf.ecore.EAttribute;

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
 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Factory
 * @model kind="package"
 * @generated
 */
public interface @@PALETTE_NAME@@Package extends EPackage {
	/**
	 * The package name.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNAME = "@@PALETTE_LOWER@@";

	/**
	 * The package namespace URI.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNS_URI = "@@NS_URI@@";

	/**
	 * The package namespace name.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNS_PREFIX = "@@PALETTE_LOWER@@";

	/**
	 * The singleton instance of the package.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@@PALETTE_NAME@@Package eINSTANCE = @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@PALETTE_NAME@@PackageImpl.init();

	/**
	 * The meta object id for the '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@ACTIVITY_NAME@@Impl <em>Java To Json</em>}' class.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@ACTIVITY_NAME@@Impl
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@PALETTE_NAME@@PackageImpl#get@@ACTIVITY_NAME@@()
	 * @generated
	 */
	int @@ACTIVITY_UPPER@@ = 0;

	/**
	 * The feature id for the '<em><b>Java Class Resource</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int @@ACTIVITY_UPPER@@__@@PROPERTY_NAME_UPPER@@ = 0;

	/**
	 * The feature id for the '<em><b>Output Editor Element</b></em>' reference.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int @@ACTIVITY_UPPER@@__ADVANCEDCONFIG = 1;

	/**
	 * The feature id for the '<em><b>Output Element QName</b></em>' attribute.
	 * @generated
	 * @ordered
	 */
	int @@ACTIVITY_UPPER@@__OUTPUTELEMENTQNAME = 2;

	/**
	 * The feature id for the '<em><b>Input Editor Element</b></em>' reference.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int @@ACTIVITY_UPPER@@__INPUTELEMENTQNAME = 3;

	/**
	 * The number of structural features of the '<em>Java To Json</em>' class.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int @@ACTIVITY_UPPER@@_FEATURE_COUNT = 4;


	/**
	 * Returns the meta object for class '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@ <em>Java To Json</em>}'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the meta object for class '<em>Java To Json</em>'.
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@
	 * @generated
	 */
	EClass get@@ACTIVITY_NAME@@();

	/**
	 * Returns the meta object for the attribute '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#get@@PROPERTY_NAME_CAMEL@@ <em>Java Class Resource</em>}'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the meta object for the attribute '<em>Java Class Resource</em>'.
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#get@@PROPERTY_NAME_CAMEL@@()
	 * @see #get@@ACTIVITY_NAME@@()
	 * @generated
	 */
	EAttribute get@@ACTIVITY_NAME@@_@@PROPERTY_NAME_CAMEL@@();

	/**
	 * Returns the meta object for the attribute '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getAdvancedConfig <em>Advanced Config</em>}'.
	 * @return the meta object for the attribute '<em>Advanced Config</em>'.
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getAdvancedConfig()
	 * @see #get@@ACTIVITY_NAME@@()
	 * @generated
	 */
	EAttribute get@@ACTIVITY_NAME@@_AdvancedConfig();

	/**
	 * Returns the meta object for the reference '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getOutputElementQName <em>Output Editor Element</em>}'.
	 * @return the meta object for the reference '<em>Output Editor Element</em>'.
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getOutputElementQName()
	 * @see #get@@ACTIVITY_NAME@@()
	 * @generated
	 */
	EAttribute get@@ACTIVITY_NAME@@_OutputElementQName();

	/**
	 * Returns the meta object for the reference '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getInputElementQName <em>Input Editor Element</em>}'.
	 * @return the meta object for the reference '<em>Input Editor Element</em>'.
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getInputElementQName()
	 * @see #get@@ACTIVITY_NAME@@()
	 * @generated
	 */
	EAttribute get@@ACTIVITY_NAME@@_InputElementQName();

	/**
	 * Returns the factory that creates the instances of the model.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the factory that creates the instances of the model.
	 * @generated
	 */
	@@PALETTE_NAME@@Factory get@@PALETTE_NAME@@Factory();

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
		 * The meta object literal for the '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@ACTIVITY_NAME@@Impl <em>Java To Json</em>}' class.
		 * <!-- begin-user-doc -->
		 * <!-- end-user-doc -->
		 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@ACTIVITY_NAME@@Impl
		 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@PALETTE_NAME@@PackageImpl#get@@ACTIVITY_NAME@@()
		 * @generated
		 */
		EClass @@ACTIVITY_UPPER@@ = eINSTANCE.get@@ACTIVITY_NAME@@();

		/**
		 * The meta object literal for the '<em><b>Java Class Resource</b></em>' attribute feature.
		 * <!-- begin-user-doc -->
		 * <!-- end-user-doc -->
		 * @generated
		 */
		EAttribute @@ACTIVITY_UPPER@@__@@PROPERTY_NAME_UPPER@@ = eINSTANCE.get@@ACTIVITY_NAME@@_@@PROPERTY_NAME_CAMEL@@();

		/**
		 * The meta object literal for the '<em><b>Advanced Config</b></em>' attribute feature.
		 * @generated
		 */
		EAttribute @@ACTIVITY_UPPER@@__ADVANCEDCONFIG = eINSTANCE.get@@ACTIVITY_NAME@@_AdvancedConfig();

		/**
		 * The meta object literal for the '<em><b>Output Editor Element</b></em>' reference feature.
		 * @generated
		 */
		EAttribute @@ACTIVITY_UPPER@@__OUTPUTELEMENTQNAME = eINSTANCE.get@@ACTIVITY_NAME@@_OutputElementQName();

		/**
		 * The meta object literal for the '<em><b>Input Editor Element</b></em>' reference feature.
		 * @generated
		 */
		EAttribute @@ACTIVITY_UPPER@@__INPUTELEMENTQNAME = eINSTANCE.get@@ACTIVITY_NAME@@_InputElementQName();

	}

} //@@PALETTE_NAME@@Package
