package com.acme.bw.dynamictools.palette.dynamictools.runtime.routemessage;

import javax.xml.namespace.QName;

import com.acme.bw.dynamictools.palette.dynamictools.model.routemessage.dynamictools.RouteMessage;
import com.tibco.bw.runtime.annotation.Property;

/**
 * Logic of the RouteMessage activity - YOURS to edit.
 *
 * PaletteKit created this file once and never overwrites it (the package line
 * is kept in sync by the build; leave it as is).
 * Input and output types (RouteMessageInput, RouteMessageOutput) and all BW plumbing live in
 * the generated RouteMessageActivityBase.
 *
 * Activity properties available through activityConfig:
 *   activityConfig.getRoutingKey()  - Routing Key
 *   activityConfig.getFailOnUnknown()  - Fail On Unknown
 *   activityConfig.getInputElementQName()  - Input Editor selection
 *     (javax.xml.namespace.QName; null means no element was picked: the
 *     descriptor default RouteMessageInput applies)
 *   activityConfig.getOutputElementQName()  - Output Editor selection
 *     (javax.xml.namespace.QName; null means the descriptor default
 *     RouteMessageOutput applies)
 */
public class RouteMessageSynchronousActivity<N> extends RouteMessageActivityBase<N> {

    @Property
    public RouteMessage activityConfig;

    @Override
    protected RouteMessageOutput execute(final RouteMessageInput input) throws Exception {
        // The Input/Output Editor selection is design-time only: BW stores it
        // in the activity model, but nothing reads it for you. Read the two
        // QNames yourself and branch on them - that is what "dynamic" means
        // for the runtime code. null = the designer picked nothing, so the
        // descriptor default shape above is the one to use.
        final QName inputElement = activityConfig.getInputElementQName();
        final QName outputElement = activityConfig.getOutputElementQName();
        final String routeName = activityConfig.getRoutingKey() == null
                ? "default" : activityConfig.getRoutingKey();
        // activityConfig getters return the configured text: a boolean
        // property such as Fail On Unknown arrives as the string "true".
        final boolean failOnUnknown = "true".equals(activityConfig.getFailOnUnknown());

        // activityContext is null in engine-free unit tests, which call
        // execute(input) directly; guard the logger call.
        if (activityContext != null) {
            activityContext.getActivityLogger(getClass()).debug(
                    "RouteMessage job=" + (processContext() == null ? null : processContext().getJobId())
                            + " inputElement=" + inputElement + " outputElement=" + outputElement
                            + " route=" + routeName);
        }

        if (input.getMessage() == null || input.getMessage().isEmpty()) {
            throw fault("EMPTY_MESSAGE", "message must not be empty");
        }

        // With Fail On Unknown, refuse any picked element this code does not
        // know. A real connector lists every element it supports here and
        // writes that element's fields; this example only knows the default
        // RouteMessageInput / RouteMessageOutput pair.
        final boolean knownInput = inputElement == null
                || "RouteMessageInput".equals(inputElement.getLocalPart());
        final boolean knownOutput = outputElement == null
                || "RouteMessageOutput".equals(outputElement.getLocalPart());
        if (failOnUnknown && (!knownInput || !knownOutput)) {
            throw fault("UNKNOWN_ELEMENT", "Unsupported element input=" + inputElement
                    + " output=" + outputElement);
        }

        final RouteMessageOutput output = new RouteMessageOutput();
        output.setRoutedMessage(routeName + ":" + input.getMessage());
        output.setRouteName(routeName);
        return output;
    }

    private RouteMessageFaultException fault(final String code, final String message) {
        final RouteMessageFault data = new RouteMessageFault();
        data.setErrorCode(code);
        data.setErrorMessage(message);
        return new RouteMessageFaultException(code, message, data);
    }
}
