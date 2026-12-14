package com.acme.bw.connect.palette.acmeconnect.runtime;

import com.acme.bw.connect.palette.acmeconnect.model.acmeconnect.LookupCustomer;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the LookupCustomer activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (LookupCustomerInput, LookupCustomerOutput) and all BW plumbing live in
 * the generated LookupCustomerActivityBase.
 *
 * Activity properties available through activityConfig:
 *   (this activity declares no properties)
 */
public class LookupCustomerSynchronousActivity<N> extends LookupCustomerActivityBase<N> {

    @Property
    public LookupCustomer activityConfig;

    @Override
    protected LookupCustomerOutput execute(final LookupCustomerInput input) throws Exception {
        final LookupCustomerOutput output = new LookupCustomerOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   (no input fields)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   (no output fields)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
