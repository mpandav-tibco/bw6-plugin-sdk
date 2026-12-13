/*
 * This software is confidential and proprietary information of TIBCO Software Inc.
 * Overridable true
 */
package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.utils;

import java.util.ResourceBundle;
import org.eclipse.osgi.util.NLS;

public class Messages extends NLS {

	private static final String BUNDLE_NAME = "@@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.model.utils.messages";

	static {
		// initialize resource bundle
		NLS.initializeMessages(Messages.BUNDLE_NAME, Messages.class);
	}

	public static ResourceBundle getBundle() {
		return ResourceBundle.getBundle(BUNDLE_NAME);
	}
    
	
	public static String JAVATOJSON_JAVACLASSRESOURCE;
	public static String JAVATOJSON_JAVACLASSRESOURCE_TOOLTIP;
	public static String PALETTE_PARAMETER_VALUE_INVALID;	
}
