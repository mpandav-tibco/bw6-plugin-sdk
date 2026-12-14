package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import org.genxdm.Model;
import org.genxdm.ProcessingContext;
import org.genxdm.io.FragmentBuilder;

/** Reading and writing the flat XML of the asynchronous and starter activities, which have no typed wrapper. */
final class GraphQLXml {
    private GraphQLXml() {
    }

    /** Text of the first child element called {@code name}, or null when it is absent. */
    static <N> String text(final Model<N> model, final N parent, final String name) {
        if (parent == null) {
            return null;
        }
        final N child = model.getFirstChildElementByName(parent, null, name);
        return child == null ? null : model.getStringValue(child);
    }

    /**
     * Builds {@code <root>} in namespace {@code ns} with one child element per name/value pair, in order.
     * A pair whose value is null is left out (optional elements).
     */
    static <N> N element(final ProcessingContext<N> pc, final String ns, final String root, final String... nameValue) {
        final FragmentBuilder<N> b = pc.newFragmentBuilder();
        b.startDocument(null, "xml");
        b.startElement(ns, root, "ns0");
        for (int i = 0; i + 1 < nameValue.length; i += 2) {
            if (nameValue[i + 1] != null) {
                b.startElement("", nameValue[i], "");
                b.text(nameValue[i + 1]);
                b.endElement();
            }
        }
        b.endElement();
        b.endDocument();
        return pc.getModel().getFirstChildElement(b.getNode());
    }
}
