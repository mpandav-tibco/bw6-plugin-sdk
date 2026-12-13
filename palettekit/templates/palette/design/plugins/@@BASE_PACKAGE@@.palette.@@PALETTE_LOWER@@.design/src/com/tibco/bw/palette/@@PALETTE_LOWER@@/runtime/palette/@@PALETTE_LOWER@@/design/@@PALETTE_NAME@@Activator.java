package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design;

import org.eclipse.ui.plugin.AbstractUIPlugin;
import org.osgi.framework.BundleContext;


public class @@PALETTE_NAME@@Activator extends AbstractUIPlugin {

	// The plug-in ID
	public static final String PLUGIN_ID = "@@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design"; //$NON-NLS-1$

	// The shared instance
	private static @@PALETTE_NAME@@Activator plugin;
	
	/**
	 * The constructor
	 */
	public @@PALETTE_NAME@@Activator() {
	}

	/*
	 * (non-Javadoc)
	 * @see org.eclipse.ui.plugin.AbstractUIPlugin#start(org.osgi.framework.BundleContext)
	 */
	public void start(BundleContext context) throws Exception {
		super.start(context);
		plugin = this;
	}

	/*
	 * (non-Javadoc)
	 * @see org.eclipse.ui.plugin.AbstractUIPlugin#stop(org.osgi.framework.BundleContext)
	 */
	public void stop(BundleContext context) throws Exception {
		plugin = null;
		super.stop(context);
	}

	/**
	 * Returns the shared instance
	 *
	 * @return the shared instance
	 */
	public static @@PALETTE_NAME@@Activator getDefault() {
		return plugin;
	}

}
