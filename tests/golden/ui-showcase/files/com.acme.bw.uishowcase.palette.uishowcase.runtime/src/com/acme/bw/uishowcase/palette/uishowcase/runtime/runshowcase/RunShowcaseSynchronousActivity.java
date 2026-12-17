package com.acme.bw.uishowcase.palette.uishowcase.runtime.runshowcase;

import com.acme.bw.uishowcase.palette.uishowcase.model.runshowcase.uishowcase.RunShowcase;
import com.acme.bw.uishowcase.palette.uishowcase.model.runshowcase.uishowcase.RunShowcaseHeadersEntry;
import com.acme.bw.uishowcase.sharedresource.showcaseclient.runtime.ShowcaseClientResource;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the RunShowcase activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (RunShowcaseInput, RunShowcaseOutput) and all BW plumbing live in
 * the generated RunShowcaseActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getShowcaseClient()  - Showcase Client
 *   activityConfig.getHeaders()         - typed table rows (one per Headers row)
 */
public class RunShowcaseSynchronousActivity<N> extends RunShowcaseActivityBase<N> {

    @Property
    public RunShowcase activityConfig;

    /** The UI Showcase Client bound in the Showcase Client property; injected by BW. */
    @Property(name = "ShowcaseClient")
    public ShowcaseClientResource showcaseClient;

    @Override
    protected RunShowcaseOutput execute(final RunShowcaseInput input) throws Exception {
        final RunShowcaseOutput output = new RunShowcaseOutput();
        // Demo logic: echo the request together with the property values set
        // on the General tab, so a run shows that the new controls (file,
        // directory, datetime, table, target activity) reached the runtime.
        // The table property is read as typed rows - no string parsing:
        // getHeaders() returns one RunShowcaseHeadersEntry per row.
        int enabledHeaders = 0;
        for (final RunShowcaseHeadersEntry row : activityConfig.getHeaders()) {
            if (row.isEnabled()) {
                enabledHeaders++;
            }
        }
        // The shared resource is also null-safe to read: it can be unbound
        // while a process is being edited, and BW injects it only at run
        // time. The password-type token is never printed here; only whether
        // one is set.
        final String endpoint = showcaseClient == null ? "<not bound>"
                : showcaseClient.getEndpoint() + ":" + showcaseClient.getPort()
                + " (scheme=" + showcaseClient.getScheme()
                + ", mode=" + showcaseClient.getMode()
                + ", token=" + (showcaseClient.getToken() == null || showcaseClient.getToken().isEmpty()
                        ? "not set" : "set")
                + ", debugLevel=" + showcaseClient.getDebugLevel() + ")";
        output.setResponse("RunShowcase got '" + input.getRequest()
                + "' (configFile=" + activityConfig.getConfigFile()
                + ", workDir=" + activityConfig.getWorkDir()
                + ", runAt=" + activityConfig.getRunAt()
                + ", targetActivity=" + activityConfig.getTargetActivity()
                + ", enabledHeaders=" + enabledHeaders
                + ", endpoint=" + endpoint + ")");
        return output;
    }
}
