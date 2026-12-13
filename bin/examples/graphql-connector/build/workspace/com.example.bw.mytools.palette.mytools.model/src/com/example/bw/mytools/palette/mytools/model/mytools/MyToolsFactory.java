/**
 */
package com.example.bw.mytools.palette.mytools.model.mytools;

import org.eclipse.emf.ecore.EFactory;

/**
 * <!-- begin-user-doc -->
 * The <b>Factory</b> for the model.
 * It provides a create method for each non-abstract class of the model.
 * <!-- end-user-doc -->
 * @see com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage
 * @generated
 */
public interface MyToolsFactory extends EFactory {
	/**
	 * The singleton instance of the factory.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	MyToolsFactory eINSTANCE = com.example.bw.mytools.palette.mytools.model.mytools.impl.MyToolsFactoryImpl.init();

	/**
	 * Returns a new object of class '<em>Java To Json</em>'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return a new object of class '<em>Java To Json</em>'.
	 * @generated
	 */
	Hello createHello();

	/**
	 * Returns the package supported by this factory.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the package supported by this factory.
	 * @generated
	 */
	MyToolsPackage getMyToolsPackage();

} //MyToolsFactory
