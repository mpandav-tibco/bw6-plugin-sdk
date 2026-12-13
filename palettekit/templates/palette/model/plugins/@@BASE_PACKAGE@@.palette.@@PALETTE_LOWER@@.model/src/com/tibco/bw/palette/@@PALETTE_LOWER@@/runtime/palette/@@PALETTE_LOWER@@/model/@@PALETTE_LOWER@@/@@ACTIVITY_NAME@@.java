/**
 */
package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@;

import org.eclipse.emf.ecore.EObject;
import javax.xml.namespace.QName;

/**
 * <!-- begin-user-doc -->
 * A representation of the model object '<em><b>Java To Json</b></em>'.
 * <!-- end-user-doc -->
 *
 * <p>
 * The following features are supported:
 * <ul>
 *   <li>{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#get@@PROPERTY_NAME_CAMEL@@ <em>Java Class Resource</em>}</li>
 * </ul>
 * </p>
 *
 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package#get@@ACTIVITY_NAME@@()
 * @model annotation="dkactivityconfig activitytype='@@ACTIVITY_TYPE_ECORE@@' schemaType='XSD Editor' schemaFile='@@ACTIVITY_NAME@@Schema.xsd' inputelementname='@@ACTIVITY_NAME@@Input' outputelementname='@@ACTIVITY_NAME@@Output' faultelementname='@@ACTIVITY_NAME@@Fault' helpdocuuid='49c77885-49cb-400b-8456-55dfbad697b7'"
 * @generated
 */
public interface @@ACTIVITY_NAME@@ extends EObject {
	/**
	 * Returns the value of the '<em><b>Java Class Resource</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <p>
	 * If the meaning of the '<em>Java Class Resource</em>' attribute isn't clear,
	 * there really should be more of a description here...
	 * </p>
	 * <!-- end-user-doc -->
	 * @return the value of the '<em>Java Class Resource</em>' attribute.
	 * @see #set@@PROPERTY_NAME_CAMEL@@(String)
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package#get@@ACTIVITY_NAME@@_@@PROPERTY_NAME_CAMEL@@()
	 * @model annotation="dkcontrolconfig sectionName='General' isRequired='true' label='Label' isModelProperty='true' control='PropertyField' value='Java Global Instance' tooltip='Tooltip'"
	 * @generated
	 */
	String get@@PROPERTY_NAME_CAMEL@@();

	/**
	 * Sets the value of the '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#get@@PROPERTY_NAME_CAMEL@@ <em>Java Class Resource</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @param value the new value of the '<em>Java Class Resource</em>' attribute.
	 * @see #get@@PROPERTY_NAME_CAMEL@@()
	 * @generated
	 */
	void set@@PROPERTY_NAME_CAMEL@@(String value);

	/**
	 * Returns the value of the '<em><b>Advanced Config</b></em>' attribute.
	 * @return the value of the '<em>Advanced Config</em>' attribute.
	 * @see #setAdvancedConfig(String)
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package#get@@ACTIVITY_NAME@@_AdvancedConfig()
	 * @model
	 * @generated
	 */
	String getAdvancedConfig();

	/**
	 * Sets the value of the '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getAdvancedConfig <em>Advanced Config</em>}' attribute.
	 * @param value the new value of the '<em>Advanced Config</em>' attribute.
	 * @see #getAdvancedConfig()
	 * @generated
	 */
	void setAdvancedConfig(String value);

	/**
	 * Returns the value of the '<em><b>Output Editor Element</b></em>' reference.
	 * @return the value of the '<em>Output Editor Element</em>' reference.
	 * @see #setOutputElementQName(QName)
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package#get@@ACTIVITY_NAME@@_OutputElementQName()
	 * @model
	 * @generated
	 */
	QName getOutputElementQName();

	/**
	 * Sets the value of the '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getOutputElementQName <em>Output Editor Element</em>}' reference.
	 * @param value the new value of the '<em>Output Editor Element</em>' reference.
	 * @see #getOutputElementQName()
	 * @generated
	 */
	void setOutputElementQName(QName value);

	/**
	 * Returns the value of the '<em><b>Input Editor Element</b></em>' reference.
	 * @return the value of the '<em>Input Editor Element</em>' reference.
	 * @see #setInputElementQName(QName)
	 * @see @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@PALETTE_NAME@@Package#get@@ACTIVITY_NAME@@_InputElementQName()
	 * @model
	 * @generated
	 */
	QName getInputElementQName();

	/**
	 * Sets the value of the '{@link @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.@@PALETTE_LOWER@@.@@ACTIVITY_NAME@@#getInputElementQName <em>Input Editor Element</em>}' reference.
	 * @param value the new value of the '<em>Input Editor Element</em>' reference.
	 * @see #getInputElementQName()
	 * @generated
	 */
	void setInputElementQName(QName value);

} // @@ACTIVITY_NAME@@
