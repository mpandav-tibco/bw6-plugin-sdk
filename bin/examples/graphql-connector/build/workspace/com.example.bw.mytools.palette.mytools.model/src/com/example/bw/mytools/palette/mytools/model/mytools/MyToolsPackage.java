/**
 */
package com.example.bw.mytools.palette.mytools.model.mytools;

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
 * @see com.example.bw.mytools.palette.mytools.model.mytools.MyToolsFactory
 * @model kind="package"
 * @generated
 */
public interface MyToolsPackage extends EPackage {
	/**
	 * The package name.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNAME = "mytools";

	/**
	 * The package namespace URI.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNS_URI = "http://ns.example.com/bw/palette/mytools";

	/**
	 * The package namespace name.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	String eNS_PREFIX = "mytools";

	/**
	 * The singleton instance of the package.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	MyToolsPackage eINSTANCE = com.example.bw.mytools.palette.mytools.model.mytools.impl.MyToolsPackageImpl.init();

	/**
	 * The meta object id for the '{@link com.example.bw.mytools.palette.mytools.model.mytools.impl.HelloImpl <em>Java To Json</em>}' class.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.impl.HelloImpl
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.impl.MyToolsPackageImpl#getHello()
	 * @generated
	 */
	int HELLO = 0;

	/**
	 * The feature id for the '<em><b>Java Class Resource</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int HELLO__PROPERTY = 0;

	/**
	 * The feature id for the '<em><b>Output Editor Element</b></em>' reference.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int HELLO__ADVANCEDCONFIG = 1;

	/**
	 * The feature id for the '<em><b>Output Element QName</b></em>' attribute.
	 * @generated
	 * @ordered
	 */
	int HELLO__OUTPUTELEMENTQNAME = 2;

	/**
	 * The feature id for the '<em><b>Input Editor Element</b></em>' reference.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int HELLO__INPUTELEMENTQNAME = 3;

	/**
	 * The number of structural features of the '<em>Java To Json</em>' class.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 * @ordered
	 */
	int HELLO_FEATURE_COUNT = 4;


	/**
	 * Returns the meta object for class '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello <em>Java To Json</em>}'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the meta object for class '<em>Java To Json</em>'.
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.Hello
	 * @generated
	 */
	EClass getHello();

	/**
	 * Returns the meta object for the attribute '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getProperty <em>Java Class Resource</em>}'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the meta object for the attribute '<em>Java Class Resource</em>'.
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.Hello#getProperty()
	 * @see #getHello()
	 * @generated
	 */
	EAttribute getHello_Property();

	/**
	 * Returns the meta object for the attribute '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getAdvancedConfig <em>Advanced Config</em>}'.
	 * @return the meta object for the attribute '<em>Advanced Config</em>'.
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.Hello#getAdvancedConfig()
	 * @see #getHello()
	 * @generated
	 */
	EAttribute getHello_AdvancedConfig();

	/**
	 * Returns the meta object for the reference '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getOutputElementQName <em>Output Editor Element</em>}'.
	 * @return the meta object for the reference '<em>Output Editor Element</em>'.
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.Hello#getOutputElementQName()
	 * @see #getHello()
	 * @generated
	 */
	EAttribute getHello_OutputElementQName();

	/**
	 * Returns the meta object for the reference '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getInputElementQName <em>Input Editor Element</em>}'.
	 * @return the meta object for the reference '<em>Input Editor Element</em>'.
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.Hello#getInputElementQName()
	 * @see #getHello()
	 * @generated
	 */
	EAttribute getHello_InputElementQName();

	/**
	 * Returns the factory that creates the instances of the model.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the factory that creates the instances of the model.
	 * @generated
	 */
	MyToolsFactory getMyToolsFactory();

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
		 * The meta object literal for the '{@link com.example.bw.mytools.palette.mytools.model.mytools.impl.HelloImpl <em>Java To Json</em>}' class.
		 * <!-- begin-user-doc -->
		 * <!-- end-user-doc -->
		 * @see com.example.bw.mytools.palette.mytools.model.mytools.impl.HelloImpl
		 * @see com.example.bw.mytools.palette.mytools.model.mytools.impl.MyToolsPackageImpl#getHello()
		 * @generated
		 */
		EClass HELLO = eINSTANCE.getHello();

		/**
		 * The meta object literal for the '<em><b>Java Class Resource</b></em>' attribute feature.
		 * <!-- begin-user-doc -->
		 * <!-- end-user-doc -->
		 * @generated
		 */
		EAttribute HELLO__PROPERTY = eINSTANCE.getHello_Property();

		/**
		 * The meta object literal for the '<em><b>Advanced Config</b></em>' attribute feature.
		 * @generated
		 */
		EAttribute HELLO__ADVANCEDCONFIG = eINSTANCE.getHello_AdvancedConfig();

		/**
		 * The meta object literal for the '<em><b>Output Editor Element</b></em>' reference feature.
		 * @generated
		 */
		EAttribute HELLO__OUTPUTELEMENTQNAME = eINSTANCE.getHello_OutputElementQName();

		/**
		 * The meta object literal for the '<em><b>Input Editor Element</b></em>' reference feature.
		 * @generated
		 */
		EAttribute HELLO__INPUTELEMENTQNAME = eINSTANCE.getHello_InputElementQName();

	}

} //MyToolsPackage
