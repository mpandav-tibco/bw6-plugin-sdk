package com.example.bw.messaging.palette.messagingdemo.runtime;

import com.example.bw.messaging.palette.messagingdemo.model.messagingdemo.SendMessage;
import com.example.bw.messaging.sharedresource.clientconnection.runtime.ClientConnectionResource;
import com.tibco.bw.runtime.ProcessContext;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the SendMessage activity - YOURS to edit.
 *
 * <p>This demo does not talk to a real broker. It reads the connection settings
 * from the {@code ClientConnection} shared resource the user picked on this
 * activity, checks the input, and reports where the message would be sent.
 * Replace the status line with your client-library call; keep the null checks,
 * because a resource that was never picked arrives as {@code null}.
 */
public class SendMessageSynchronousActivity<N> extends SendMessageActivityBase<N> {

    @Property
    public SendMessage activityConfig;

    /** The shared resource picked in the Client Connection property; injected by BW. */
    @Property(name = "ClientConnection")
    public ClientConnectionResource clientConnection;

    @Override
    protected SendMessageOutput execute(final SendMessageInput input) throws Exception {
        if (clientConnection == null) {
            throw new IllegalStateException(
                    "No Client Connection shared resource is selected for this SendMessage activity");
        }
        final String destination = activityConfig == null ? null : activityConfig.getDestination();
        if (destination == null || destination.isEmpty()) {
            throw new IllegalArgumentException("Destination must not be empty");
        }
        if (input.getPayload() == null || input.getPayload().isEmpty()) {
            throw new IllegalArgumentException("payload must not be empty");
        }
        // processContext() is the running job's context, or null outside the engine.
        final ProcessContext<N> ctx = processContext();
        if (activityContext != null) {
            activityContext.getActivityLogger(getClass()).debug(
                    "SendMessage job=" + (ctx == null ? "none" : ctx.getJobId())
                            + " destination=" + destination
                            + " via " + clientConnection.getHost() + ":" + clientConnection.getPort());
        }
        final SendMessageOutput output = new SendMessageOutput();
        // Never put the password (clientConnection.getPassword()) in the output or the log.
        output.setStatus("queued:" + destination + ":len=" + input.getPayload().length()
                + " via " + clientConnection.getHost() + ":" + clientConnection.getPort()
                + " as " + (clientConnection.getUsername() == null ? "" : clientConnection.getUsername()));
        return output;
    }
}
