/**
 */
package com.example.bw.mytools.palette.mytools.model.mytools;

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
 *   <li>{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getProperty <em>Java Class Resource</em>}</li>
 * </ul>
 * </p>
 *
 * @see com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage#getHello()
 * @model annotation="dkactivityconfig activitytype='Synchronous' schemaType='XSD Editor' schemaFile='HelloSchema.xsd' inputelementname='HelloInput' outputelementname='HelloOutput' faultelementname='HelloFault' helpdocuuid='49c77885-49cb-400b-8456-55dfbad697b7'"
 * @generated
 */
public interface Hello extends EObject {
	/**
	 * Returns the value of the '<em><b>Java Class Resource</b></em>' attribute.
	 * <!-- begin-user-doc -->
	 * <p>
	 * If the meaning of the '<em>Java Class Resource</em>' attribute isn't clear,
	 * there really should be more of a description here...
	 * </p>
	 * <!-- end-user-doc -->
	 * @return the value of the '<em>Java Class Resource</em>' attribute.
	 * @see #setProperty(String)
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage#getHello_Property()
	 * @model annotation="dkcontrolconfig sectionName='General' isRequired='true' label='Label' isModelProperty='true' control='PropertyField' value='Java Global Instance' tooltip='Tooltip'"
	 * @generated
	 */
	String getProperty();

	/**
	 * Sets the value of the '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getProperty <em>Java Class Resource</em>}' attribute.
	 * <!-- begin-user-doc -->
	 * <!-- end-user-doc -->
	 * @param value the new value of the '<em>Java Class Resource</em>' attribute.
	 * @see #getProperty()
	 * @generated
	 */
	void setProperty(String value);

	/**
	 * Returns the value of the '<em><b>Advanced Config</b></em>' attribute.
	 * @return the value of the '<em>Advanced Config</em>' attribute.
	 * @see #setAdvancedConfig(String)
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage#getHello_AdvancedConfig()
	 * @model
	 * @generated
	 */
	String getAdvancedConfig();

	/**
	 * Sets the value of the '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getAdvancedConfig <em>Advanced Config</em>}' attribute.
	 * @param value the new value of the '<em>Advanced Config</em>' attribute.
	 * @see #getAdvancedConfig()
	 * @generated
	 */
	void setAdvancedConfig(String value);

	/**
	 * Returns the value of the '<em><b>Output Editor Element</b></em>' reference.
	 * @return the value of the '<em>Output Editor Element</em>' reference.
	 * @see #setOutputElementQName(QName)
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage#getHello_OutputElementQName()
	 * @model
	 * @generated
	 */
	QName getOutputElementQName();

	/**
	 * Sets the value of the '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getOutputElementQName <em>Output Editor Element</em>}' reference.
	 * @param value the new value of the '<em>Output Editor Element</em>' reference.
	 * @see #getOutputElementQName()
	 * @generated
	 */
	void setOutputElementQName(QName value);

	/**
	 * Returns the value of the '<em><b>Input Editor Element</b></em>' reference.
	 * @return the value of the '<em>Input Editor Element</em>' reference.
	 * @see #setInputElementQName(QName)
	 * @see com.example.bw.mytools.palette.mytools.model.mytools.MyToolsPackage#getHello_InputElementQName()
	 * @model
	 * @generated
	 */
	QName getInputElementQName();

	/**
	 * Sets the value of the '{@link com.example.bw.mytools.palette.mytools.model.mytools.Hello#getInputElementQName <em>Input Editor Element</em>}' reference.
	 * @param value the new value of the '<em>Input Editor Element</em>' reference.
	 * @see #getInputElementQName()
	 * @generated
	 */
	void setInputElementQName(QName value);

} // Hello
