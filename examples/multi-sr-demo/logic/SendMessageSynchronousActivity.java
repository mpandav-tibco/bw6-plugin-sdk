package com.example.bw.messaging.palette.messagingdemo.runtime;

import com.example.bw.messaging.palette.messagingdemo.model.messagingdemo.SendMessage;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the SendMessage activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (SendMessageInput, SendMessageOutput) and all BW plumbing live in
 * the generated SendMessageActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getClientConnection()  - Client Connection
 *   activityConfig.getDestination()  - Destination
 */
public class SendMessageSynchronousActivity<N> extends SendMessageActivityBase<N> {

    @Property
    public SendMessage activityConfig;

    @Override
    protected SendMessageOutput execute(final SendMessageInput input) throws Exception {
        final SendMessageOutput output = new SendMessageOutput();
        // TODO: implement the activity logic.
        //
        // Input (read these):
        //   input.getPayload() -> String  (required)
        //
        // Output (fill these; required fields must be set or the activity faults):
        //   output.setStatus(<String>)  (required)
        //
        // Throw any exception to raise an activity fault.
        return output;
    }
}
