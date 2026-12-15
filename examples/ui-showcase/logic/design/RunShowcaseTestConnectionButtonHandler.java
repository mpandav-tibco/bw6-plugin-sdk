package com.acme.bw.uishowcase.palette.uishowcase.design.runshowcase;

import org.eclipse.jface.dialogs.MessageDialog;

import com.acme.bw.uishowcase.palette.uishowcase.model.uishowcase.RunShowcase;

/**
 * Click handler for the 'Test Connection' button of the RunShowcase activity.
 *
 * <p>This file is yours: PaletteKit created it once under
 * {@code logic/design/} and never overwrites it. The generated section calls
 * {@link #onClick} on the UI thread inside a recording command on its
 * transactional editing domain, so plain model setters here are
 * transactional and undoable.</p>
 */
public class RunShowcaseTestConnectionButtonHandler {

    /**
     * Runs when the Test Connection button is clicked.
     *
     * @param shell shell of the clicked button (parent for dialogs)
     * @param model the RunShowcase activity model object; its other
     *              properties can be read or modified here
     */
    public void onClick(org.eclipse.swt.widgets.Shell shell, RunShowcase model) {
        MessageDialog.openInformation(shell, "Button clicked",
                "The Test Connection button was clicked.");
    }
}
