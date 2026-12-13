/**
 */
package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@;

import org.eclipse.emf.ecore.EFactory;

/**
 * <!-- begin-user-doc -->
 * The <b>Factory</b> for the model.
 * It provides a create method for each non-abstract class of the model.
 * <!-- end-user-doc -->
 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package
 * @generated
 */
public interface @@PALETTE_NAME@@Factory extends EFactory {
	/**
	 * The singleton instance of the factory.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @generated
	 */
	@@PALETTE_NAME@@Factory eINSTANCE = @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.impl.@@PALETTE_NAME@@FactoryImpl.init();

	/**
	 * Returns a new object of class '<em>Java To Json</em>'.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return a new object of class '<em>Java To Json</em>'.
	 * @generated
	 */
	@@ACTIVITY_NAME@@ create@@ACTIVITY_NAME@@();

	/**
	 * Returns the package supported by this factory.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @return the package supported by this factory.
	 * @generated
	 */
	@@PALETTE_NAME@@Package get@@PALETTE_NAME@@Package();

} //@@PALETTE_NAME@@Factory
