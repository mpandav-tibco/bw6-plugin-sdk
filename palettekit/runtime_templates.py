"""Emitter-backed runtime activity sources.

This replaces the ``@@PLACEHOLDER@@`` Java templates under
``templates/variants``: each runtime class is assembled as a small emitter
AST (``JavaFile``/``Class``/``Method``/``Field``/statements) instead of being
text-substituted.  Static method bodies that are pure business logic stay as
``Raw`` fragments, which is exactly what the emitter's escape hatch is for;
everything structural (package, imports, type header, members, dynamic names)
goes through the typed nodes.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass

from .java_emitter import (
    Access, Assign, BinOp, Call, CallStmt, Cast, Catch, Class, Comment, Decl, Field,
    If, JavaFile, Lit, Method, New, Param, Raw, Ref, Return, Ternary, Try, While,
)
from .render_model import RenderModel, as_render_model


@dataclass(frozen=True)
class RuntimeSource:
    """One generated Java file: its name and the emitter file that renders it."""

    filename: str
    java_file: JavaFile

    def render(self) -> str:
        return self.java_file.render()


def _raw(code: str) -> Raw:
    """A static Java fragment, dedented so the statement list re-indents it."""
    return Raw(textwrap.dedent(code).strip("\n"))


def _cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def _pkg(rm: RenderModel) -> str:
    return f"{rm.palette.package}.palette.{rm.palette.name.lower()}.runtime"


def _model_type(rm: RenderModel) -> str:
    palette = rm.palette.name.lower()
    return f"{rm.palette.package}.palette.{palette}.model.{palette}.{rm.activity.name}"


def _constants(rm: RenderModel) -> str:
    return f"{rm.palette.name.upper()}Constants"


def _runtime_class_name(rm: RenderModel) -> str:
    name = rm.activity.name
    return {
        "sync": f"{name}SynchronousActivity",
        "async": f"{name}AsynchronousActivity",
        "starter": f"{name}EventSource",
    }.get(rm.activity.kind, f"{name}SynchronousActivity")


def _runtime_property_getter(rm: RenderModel) -> str:
    props = rm.activity.general_properties
    if not props:
        return Lit(None).render()
    return Call(Ref("activityConfig"), f"get{_cap(props[0].name)}", []).render()


def _activity_config(rm: RenderModel) -> Field:
    return Field(_model_type(rm), "activityConfig", modifiers=("public",),
                 annotations=("Property",))


def _lifecycle_members(rm: RenderModel) -> tuple[Method, ...]:
    return (
        Method("void", "init", body=(Raw("super.init();"),), modifiers=("public",),
               annotations=("Override",), throws=("ActivityLifecycleFault",)),
        Method("void", "destroy", body=(Raw("super.destroy();"),), modifiers=("public",),
               annotations=("Override",)),
    )


# ---------------------------------------------------------------------------
# generic SDK activities
# ---------------------------------------------------------------------------


def _sync_activity(rm: RenderModel) -> JavaFile:
    a = rm.activity
    imports = (
        "java.math.BigDecimal",
        "java.math.RoundingMode",
        "java.util.ArrayList",
        "java.util.List",
        "org.genxdm.Model",
        "org.genxdm.ProcessingContext",
        "org.genxdm.io.FragmentBuilder",
        "com.tibco.bw.runtime.ActivityFault",
        "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.ProcessContext",
        "com.tibco.bw.runtime.SyncActivity",
        "com.tibco.bw.runtime.annotation.Property",
        "com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource",
        _model_type(rm),
    )
    constants = (
        ("HUNDRED", "100"),
        ("TEN_PERCENT", "0.10"),
        ("FIVE_PERCENT", "0.05"),
        ("EXPRESS_SHIPPING", "25.00"),
        ("STANDARD_SHIPPING", "10.00"),
        ("FREE_SHIPPING_THRESHOLD", "500.00"),
    )
    price_fields = tuple(
        Field("BigDecimal", name, init=New("BigDecimal", [Lit(value)]),
              modifiers=("private", "static", "final"))
        for name, value in constants
    )

    tax_rate = Decl(
        "BigDecimal", "taxRate",
        New("BigDecimal", [Call(None, "emptyToZero", [
            Ternary(BinOp(Ref("activityConfig"), "==", Lit(None)), Lit(None),
                    Ref(_runtime_property_getter(rm)))
        ])]),
        final=True,
    )

    execute = Method(
        "N", "execute",
        params=(Param("N", "input"), Param("ProcessContext<N>", "processContext")),
        throws=("ActivityFault",), modifiers=("public",), annotations=("Override",),
        body=(Try(
            body=(
                _raw('''
                    final ProcessingContext<N> pc = processContext.getXMLProcessingContext();
                    final Model<N> model = pc.getModel();

                    final String orderId = childText(model, input, "orderId");
                    final N customer = model.getFirstChildElementByName(input, null, "customer");
                    final String segment = childText(model, customer, "segment");
                    final N shipping = model.getFirstChildElementByName(input, null, "shipping");
                    final boolean express = Boolean.parseBoolean(childText(model, shipping, "express"));
                    final String discountCode = childText(model, input, "discountCode");

                    final N items = model.getFirstChildElementByName(input, null, "items");
                    N item = model.getFirstChildElementByName(items, null, "item");
                    if (item == null) {
                        throw new ActivityFault(activityContext, "Order [" + orderId + "] contains no items");
                    }

                    BigDecimal subtotal = BigDecimal.ZERO;
                    final List<LineItem> lines = new ArrayList<LineItem>();
                    while (item != null) {
                        final String sku = childText(model, item, "sku");
                        final int quantity = Integer.parseInt(childText(model, item, "quantity"));
                        final BigDecimal unitPrice = new BigDecimal(childText(model, item, "unitPrice"));
                        if (quantity <= 0) {
                            throw new ActivityFault(activityContext, "Invalid quantity for SKU [" + sku + "]");
                        }
                        final BigDecimal extended = unitPrice.multiply(BigDecimal.valueOf(quantity));
                        subtotal = subtotal.add(extended);
                        lines.add(new LineItem(sku, quantity, unitPrice, extended));
                        item = model.getNextSiblingElementByName(item, null, "item");
                    }

                    BigDecimal discount = BigDecimal.ZERO;
                    if (discountCode != null && discountCode.toUpperCase().startsWith("SAVE")) {
                        discount = discount.add(subtotal.multiply(TEN_PERCENT));
                    }
                    if ("GOLD".equals(segment)) {
                        discount = discount.add(subtotal.multiply(FIVE_PERCENT));
                    }
                    if (discount.compareTo(subtotal) > 0) {
                        discount = subtotal;
                    }

                    final BigDecimal taxable = subtotal.subtract(discount);
                '''),
                tax_rate,
                _raw('''
                    final BigDecimal tax = taxable.multiply(taxRate).divide(HUNDRED, 2, RoundingMode.HALF_UP);

                    BigDecimal shippingCost = express ? EXPRESS_SHIPPING : STANDARD_SHIPPING;
                    if (subtotal.compareTo(FREE_SHIPPING_THRESHOLD) >= 0) {
                        shippingCost = BigDecimal.ZERO;
                    }

                    final BigDecimal total = taxable.add(tax).add(shippingCost);
                    return buildOutput(pc, orderId, segment, lines, subtotal, discount, tax, shippingCost, total);
                '''),
            ),
            catches=(
                Catch("ActivityFault e", (_raw("throw e;"),)),
                Catch("Exception e", (_raw('''
                    throw new ActivityFault(activityContext,
                            e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
                '''),)),
            ),
        ),),
    )

    build_output = Method(
        "N", "buildOutput",
        params=(
            Param("ProcessingContext<N>", "pc", final=True),
            Param("String", "orderId", final=True),
            Param("String", "segment", final=True),
            Param("List<LineItem>", "lines", final=True),
            Param("BigDecimal", "subtotal", final=True),
            Param("BigDecimal", "discount", final=True),
            Param("BigDecimal", "tax", final=True),
            Param("BigDecimal", "shipping", final=True),
            Param("BigDecimal", "total", final=True),
        ),
        throws=("Exception",), modifiers=("private",),
        body=(
            _raw('''
                final Model<N> model = pc.getModel();
                final FragmentBuilder<N> b = pc.newFragmentBuilder();
                final String ns = activityContext.getActivityOutputType().getTargetNamespace();

                b.startDocument(null, "xml");
            '''),
            CallStmt(Call(Ref("b"), "startElement",
                          [Ref("ns"), Lit(f"{a.name}Output"), Lit("ns0")])),
            _raw('''
                element(b, "orderId", orderId);
                element(b, "customerSegment", segment);
                b.startElement("", "lineItems", "");
                for (LineItem line : lines) {
                    b.startElement("", "lineItem", "");
                    element(b, "sku", line.sku);
                    element(b, "quantity", String.valueOf(line.quantity));
                    element(b, "unitPrice", money(line.unitPrice));
                    element(b, "extendedPrice", money(line.extended));
                    b.endElement();
                }
                b.endElement();
                element(b, "subtotal", money(subtotal));
                element(b, "discount", money(discount));
                element(b, "tax", money(tax));
                element(b, "shipping", money(shipping));
                element(b, "total", money(total));
                element(b, "currency", "USD");
                b.endElement();
                b.endDocument();

                return model.getFirstChildElement(b.getNode());
            '''),
        ),
    )

    element = Method(
        "void", "element",
        params=(Param("FragmentBuilder<N>", "b", final=True),
                Param("String", "name", final=True),
                Param("String", "value", final=True)),
        modifiers=("private",),
        body=(_raw('''
            b.startElement("", name, "");
            b.text(value == null ? "" : value);
            b.endElement();
        '''),),
    )
    child_text = Method(
        "String", "childText",
        params=(Param("Model<N>", "model", final=True), Param("N", "parent", final=True),
                Param("String", "name", final=True)),
        modifiers=("private",),
        body=(_raw('''
            if (parent == null) {
                return "";
            }
            final N child = model.getFirstChildElementByName(parent, null, name);
            return child == null ? "" : model.getStringValue(child);
        '''),),
    )
    money = Method(
        "String", "money", params=(Param("BigDecimal", "value", final=True),),
        modifiers=("private",),
        body=(_raw('return value.setScale(2, RoundingMode.HALF_UP).toPlainString();'),),
    )
    empty_to_zero = Method(
        "String", "emptyToZero", params=(Param("String", "value", final=True),),
        modifiers=("private",),
        body=(_raw('return value == null || value.trim().isEmpty() ? "0" : value.trim();'),),
    )

    line_item = Class(
        "LineItem", modifiers=("private", "static", "final"),
        members=(
            Field("String", "sku", modifiers=("private", "final")),
            Field("int", "quantity", modifiers=("private", "final")),
            Field("BigDecimal", "unitPrice", modifiers=("private", "final")),
            Field("BigDecimal", "extended", modifiers=("private", "final")),
            Method(None, "LineItem",
                   params=(Param("String", "sku"), Param("int", "quantity"),
                           Param("BigDecimal", "unitPrice"), Param("BigDecimal", "extended")),
                   modifiers=("private",),
                   body=(Assign(Ref("this.sku"), Ref("sku")),
                         Assign(Ref("this.quantity"), Ref("quantity")),
                         Assign(Ref("this.unitPrice"), Ref("unitPrice")),
                         Assign(Ref("this.extended"), Ref("extended")))),
        ),
    )

    activity = Class(
        f"{_runtime_class_name(rm)}<N>",
        modifiers=("public",),
        extends="SyncActivity<N>",
        implements=(_constants(rm),),
        doc=(f"{a.name} activity.\n\n"
             "Prices an order: validates the line items, applies discounts from the\n"
             "discount code and the customer segment, adds tax from the activity\n"
             "configuration and shipping, and returns a structured priced order."),
        members=(*price_fields, _activity_config(rm), *_lifecycle_members(rm),
                 execute, build_output, element, child_text, money, empty_to_zero, line_item),
    )
    return JavaFile(package=_pkg(rm), imports=imports, types=(activity,), auto_imports=False)


def _async_activity(rm: RenderModel) -> JavaFile:
    imports = (
        "java.io.Serializable",
        "com.tibco.bw.runtime.ActivityFault",
        "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.ActivityRetryableFault",
        "com.tibco.bw.runtime.AsyncActivity",
        "com.tibco.bw.runtime.AsyncActivityController",
        "com.tibco.bw.runtime.ProcessContext",
        "com.tibco.bw.runtime.annotation.Property",
        "com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource",
        _model_type(rm),
    )
    execute = Method(
        "void", "execute",
        params=(Param("N", "input", final=True),
                Param("ProcessContext<N>", "processContext", final=True),
                Param("AsyncActivityController", "controller", final=True)),
        throws=("ActivityFault", "ActivityRetryableFault"),
        modifiers=("public",), annotations=("Override",),
        body=(Try(
            body=(
                Comment("TODO: start the asynchronous work. Call controller.setDone(state)"),
                Comment("when it is finished; postExecute() receives that state."),
                CallStmt(Call(Ref("controller"), "setDone", [Lit(None)])),
            ),
            catches=(Catch("Exception e", (_raw('''
                throw new ActivityFault(activityContext,
                        e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
            '''),)),),
        ),),
    )
    post_execute = Method(
        "N", "postExecute",
        params=(Param("Serializable", "jobId", final=True),
                Param("ProcessContext<N>", "processContext", final=True)),
        throws=("ActivityFault",), modifiers=("public",), annotations=("Override",),
        body=(Comment("TODO: return the result stored for jobId"), Return(Lit(None))),
    )
    cancel = Method(
        "void", "cancel", params=(Param("ProcessContext<N>", "processContext", final=True),),
        modifiers=("public",), annotations=("Override",),
        body=(Comment("TODO: cancel outstanding work"),),
    )
    activity = Class(
        f"{_runtime_class_name(rm)}<N>", modifiers=("public",),
        extends="AsyncActivity<N>", implements=(_constants(rm),),
        doc=(f"{rm.activity.name} asynchronous activity scaffold.\n\n"
             "Implement the asynchronous work in execute(), store the result for the job\n"
             "and return it from postExecute()."),
        members=(_activity_config(rm), *_lifecycle_members(rm), execute, post_execute, cancel),
    )
    return JavaFile(package=_pkg(rm), imports=imports, types=(activity,), auto_imports=False)


def _event_source(rm: RenderModel) -> JavaFile:
    imports = (
        "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.EventSource",
        "com.tibco.bw.runtime.annotation.Property",
        "com.tibco.bw.sharedresource.java.runtime.JavaGlobalInstanceResource",
        _model_type(rm),
    )
    init = Method(
        "void", "init", params=(Param("EventSource.EventSourceKind", "kind", final=True),),
        throws=("ActivityLifecycleFault",), modifiers=("public",), annotations=("Override",),
        body=(Comment("TODO: read configuration and prepare the trigger"),),
    )
    start = Method(
        "void", "start", throws=("ActivityLifecycleFault",),
        modifiers=("public",), annotations=("Override",),
        body=(Assign(Ref("started"), Lit(True)),
              Comment("TODO: emit an event, for example:"),
              Comment("eventSourceContext.newEvent(output);")),
    )
    stop = Method(
        "void", "stop", modifiers=("public",), annotations=("Override",),
        body=(Assign(Ref("started"), Lit(False)),),
    )
    destroy = Method(
        "void", "destroy", modifiers=("public",), annotations=("Override",),
        body=(Comment("TODO: release resources"),),
    )
    is_started = Method(
        "boolean", "isStarted", modifiers=("public",), annotations=("Override",),
        body=(Return(Ref("started")),),
    )
    activity = Class(
        f"{_runtime_class_name(rm)}<N>", modifiers=("public",),
        extends="EventSource<N>", implements=(_constants(rm),),
        doc=(f"{rm.activity.name} event source (process starter).\n\n"
             "Implement the external trigger in start() and emit events with\n"
             "eventSourceContext.newEvent(...)."),
        members=(
            _activity_config(rm),
            Field("boolean", "started", modifiers=("private", "volatile")),
            init, start, stop, destroy, is_started,
        ),
    )
    return JavaFile(package=_pkg(rm), imports=imports, types=(activity,), auto_imports=False)


# ---------------------------------------------------------------------------
# GraphQL connector activities
# ---------------------------------------------------------------------------


def _resource_ctx(rm: RenderModel) -> dict[str, str]:
    from .generator_sections import resource_runtime_ctx
    return resource_runtime_ctx(rm)


def _resource_class(rm: RenderModel) -> str:
    return _resource_ctx(rm)["RESOURCE_CLASS"]


def _resource_getter(rm: RenderModel) -> str:
    return _resource_ctx(rm)["RESOURCE_PROPERTY_GETTER"]


def _graphql_imports(rm: RenderModel, extra: tuple[str, ...]) -> tuple[str, ...]:
    imports = [
        "org.genxdm.Model",
        "org.genxdm.ProcessingContext",
        "org.genxdm.io.FragmentBuilder",
        "org.osgi.framework.BundleContext",
        "org.osgi.framework.FrameworkUtil",
        "org.osgi.framework.ServiceReference",
        *extra,
        _model_type(rm),
    ]
    resource_import = _resource_ctx(rm)["RESOURCE_IMPORT"]
    if resource_import.startswith("import ") and resource_import.endswith(";"):
        imports.append(resource_import[len("import "):-1])
    return tuple(imports)


def _safe(expr) -> Call:
    return Call(None, "safe", [expr])


def _conn_get(name: str) -> Call:
    return Call(Ref("conn"), f"get{name}", [])


def _cfg(name: str) -> Access:
    return Access(Ref("cfg"), name)


def _graphql_to_config(rm: RenderModel, *, include_ssl_client: bool = True) -> Method:
    assignments = [
        Assign(_cfg("scheme"), _safe(_conn_get("Scheme"))),
        Assign(_cfg("host"), _safe(_conn_get("Host"))),
        Assign(_cfg("port"), Ternary(BinOp(_conn_get("Port"), ">", Lit(0)),
                                    _conn_get("Port"), Lit(443))),
        Assign(_cfg("basePath"), _safe(_conn_get("BasePath"))),
        Assign(_cfg("endpointPath"), _safe(_conn_get("EndpointPath"))),
        Assign(_cfg("useWebSocket"), _conn_get("UseWebSocket")),
        Assign(_cfg("wsPath"), _safe(_conn_get("WsPath"))),
        Assign(_cfg("connectionTimeoutMs"), Ternary(
            BinOp(_conn_get("ConnectionTimeoutMs"), ">", Lit(0)),
            _conn_get("ConnectionTimeoutMs"), Lit(10000))),
        Assign(_cfg("requestTimeoutMs"), Ternary(
            BinOp(_conn_get("RequestTimeoutMs"), ">", Lit(0)),
            _conn_get("RequestTimeoutMs"), Lit(30000))),
        Assign(_cfg("enableSsl"), _conn_get("EnableSsl")),
        Assign(_cfg("validateServerCertificate"), _conn_get("ValidateServerCertificate")),
    ]
    if include_ssl_client:
        assignments.append(Assign(_cfg("sslClient"), _safe(_conn_get("SslClient"))))
    assignments += [
        Assign(_cfg("authType"), _safe(_conn_get("AuthType"))),
        Assign(_cfg("username"), _safe(_conn_get("Username"))),
        Assign(_cfg("password"), _safe(_conn_get("Password"))),
        Assign(_cfg("bearerToken"), _safe(_conn_get("BearerToken"))),
        Assign(_cfg("apiKeyHeaderName"), _safe(_conn_get("ApiKeyHeaderName"))),
        Assign(_cfg("apiKeyValue"), _safe(_conn_get("ApiKeyValue"))),
        Assign(_cfg("oauthTokenUrl"), _safe(_conn_get("OauthTokenUrl"))),
        Assign(_cfg("oauthClientId"), _safe(_conn_get("OauthClientId"))),
        Assign(_cfg("oauthClientSecret"), _safe(_conn_get("OauthClientSecret"))),
        Assign(_cfg("oauthScope"), _safe(_conn_get("OauthScope"))),
        Assign(_cfg("defaultHeadersJson"), _safe(_conn_get("DefaultHeadersJson"))),
        Assign(_cfg("followRedirects"), _conn_get("FollowRedirects")),
        Assign(_cfg("maxRetries"), Call(Ref("Math"), "max", [Lit(0), _conn_get("MaxRetries")])),
        Assign(_cfg("retryBackoffMs"), Call(Ref("Math"), "max", [Lit(0), _conn_get("RetryBackoffMs")])),
        Assign(_cfg("proxyHost"), _safe(_conn_get("ProxyHost"))),
        Assign(_cfg("proxyPort"), _conn_get("ProxyPort")),
        Assign(_cfg("enableRequestLogging"), _conn_get("EnableRequestLogging")),
        Assign(_cfg("httpClientResourceName"), _safe(_conn_get("HttpClient"))),
    ]
    return Method(
        "GraphQLSupport.Config", "toConfig",
        params=(Param(_resource_class(rm), "conn"),),
        modifiers=("private",),
        body=(
            Decl("GraphQLSupport.Config", "cfg", New("GraphQLSupport.Config")),
            If(BinOp(Ref("conn"), "==", Lit(None)), then=(Return(Ref("cfg")),)),
            *assignments,
            Return(Ref("cfg")),
        ),
    )


def _graphql_resolve_connection(rm: RenderModel) -> Method:
    resource = _resource_class(rm)
    getter = _resource_getter(rm)
    name_empty = Call(Call(Ref("name"), "trim", []), "isEmpty", [])
    return Method(
        resource, "resolveConnection", modifiers=("private",),
        body=(
            Decl("String", "name", Ternary(BinOp(Ref("activityConfig"), "==", Lit(None)),
                                          Lit(None), Call(Ref("activityConfig"), getter, []))),
            If(BinOp(BinOp(Ref("name"), "==", Lit(None)), "||", name_empty),
               then=(Return(Lit(None)),)),
            Try(
                body=(
                    Decl("BundleContext", "ctx", Call(
                        Call(Ref("FrameworkUtil"), "getBundle", [Ref("getClass()")]),
                        "getBundleContext", [])),
                    If(BinOp(Ref("ctx"), "==", Lit(None)), then=(Return(Lit(None)),)),
                    Decl("ServiceReference<?>[]", "refs", Call(
                        Ref("ctx"), "getServiceReferences", [
                            Ref(f"{resource}.class.getName()"),
                            BinOp(BinOp(Lit("(resource.name="), "+",
                                        Call(Ref("name"), "trim", [])), "+", Lit(")")),
                        ])),
                    If(BinOp(BinOp(Ref("refs"), "==", Lit(None)), "||",
                             BinOp(Access(Ref("refs"), "length"), "==", Lit(0))),
                       then=(Return(Lit(None)),)),
                    Decl("Object", "svc", Call(Ref("ctx"), "getService", [Ref("refs[0]")])),
                    Return(Ternary(BinOp(Ref("svc"), "instanceof", Ref(resource)),
                                   Cast(resource, Ref("svc")), Lit(None))),
                ),
                catches=(Catch("Exception e", (Return(Lit(None)),)),),
            ),
        ),
    )


def _element_method() -> Method:
    return Method(
        "void", "element",
        params=(Param("FragmentBuilder<N>", "b", final=True),
                Param("String", "name", final=True),
                Param("String", "value", final=True)),
        modifiers=("private",),
        body=(
            CallStmt(Call(Ref("b"), "startElement", [Lit(""), Ref("name"), Lit("")])),
            CallStmt(Call(Ref("b"), "text", [Ternary(
                BinOp(Ref("value"), "==", Lit(None)), Lit(""), Ref("value"))])),
            CallStmt(Call(Ref("b"), "endElement", [])),
        ),
    )


def _child_text_method() -> Method:
    return Method(
        "String", "childText",
        params=(Param("Model<N>", "model", final=True), Param("N", "parent", final=True),
                Param("String", "name", final=True)),
        modifiers=("private",),
        body=(
            If(BinOp(Ref("parent"), "==", Lit(None)), then=(Return(Lit("")),)),
            Decl("N", "child", Call(Ref("model"), "getFirstChildElementByName",
                                    [Ref("parent"), Lit(None), Ref("name")]), final=True),
            Return(Ternary(BinOp(Ref("child"), "==", Lit(None)), Lit(""),
                           Call(Ref("model"), "getStringValue", [Ref("child")]))),
        ),
    )


def _graphql_build_output(rm: RenderModel, *, subscription: bool = False) -> Method:
    if subscription:
        params = (Param("GraphQLSupport.GraphQLResponse", "response", final=True),)
        prefix = '''
            final ProcessingContext<N> pc = eventSourceContext.getXMLProcessingContext();
            final Model<N> model = pc.getModel();
            final FragmentBuilder<N> b = pc.newFragmentBuilder();
            final String ns = eventSourceContext.getEventSourceOutputType().getTargetNamespace();
            b.startDocument(null, "xml");
        '''
        suffix = '''
            element(b, "eventId", String.valueOf(System.currentTimeMillis()));
            element(b, "dataJson", response.dataJson == null ? "null" : response.dataJson);
            element(b, "errorsJson", response.errorsJson == null ? "" : response.errorsJson);
            element(b, "payloadJson", response.body == null ? "" : response.body);
            b.endElement();
            b.endDocument();
            return model.getFirstChildElement(b.getNode());
        '''
    else:
        params = (Param("ProcessingContext<N>", "pc", final=True),
                  Param("GraphQLSupport.GraphQLResponse", "response", final=True))
        prefix = '''
            final Model<N> model = pc.getModel();
            final FragmentBuilder<N> b = pc.newFragmentBuilder();
            final String ns = activityContext.getActivityOutputType().getTargetNamespace();
            b.startDocument(null, "xml");
        '''
        suffix = '''
            element(b, "statusCode", String.valueOf(response.statusCode));
            element(b, "dataJson", response.dataJson == null ? "null" : response.dataJson);
            element(b, "errorsJson", response.errorsJson == null ? "" : response.errorsJson);
            element(b, "extensionsJson", response.extensionsJson == null ? "" : response.extensionsJson);
            element(b, "responseJson", response.body == null ? "" : response.body);
            b.endElement();
            b.endDocument();
            return model.getFirstChildElement(b.getNode());
        '''
    return Method(
        "N", "buildOutput", params=params, modifiers=("private",),
        body=(
            _raw(prefix),
            CallStmt(Call(Ref("b"), "startElement",
                          [Ref("ns"), Lit(f"{rm.activity.name}Output"), Lit("ns0")])),
            _raw(suffix),
        ),
    )


def _graphql_helpers() -> tuple[Method, ...]:
    return (
        Method("boolean", "isTrue", params=(Param("String", "v"),),
               modifiers=("private", "static"), body=(_raw('''
                   return v != null && ("true".equalsIgnoreCase(v.trim()) || "1".equals(v.trim()) || "yes".equalsIgnoreCase(v.trim()));
               '''),)),
        Method("int", "parseInt", params=(Param("String", "v"),),
               modifiers=("private", "static"), body=(_raw('''
                   try { return Integer.parseInt(v == null ? "0" : v.trim()); } catch (Exception e) { return 0; }
               '''),)),
        Method("String", "safe", params=(Param("String", "v"),),
               modifiers=("private", "static"),
               body=(Return(Ternary(BinOp(Ref("v"), "==", Lit(None)), Lit(""), Ref("v"))),)),
    )


def _graphql_query(rm: RenderModel) -> JavaFile:
    a = rm.activity
    execute = Method(
        "N", "execute",
        params=(Param("N", "input"), Param("ProcessContext<N>", "processContext")),
        throws=("ActivityFault",), modifiers=("public",), annotations=("Override",),
        body=(Try(
            body=(
                _raw('''
                    final ProcessingContext<N> pc = processContext.getXMLProcessingContext();
                    final Model<N> model = pc.getModel();
                '''),
                Decl(_resource_class(rm), "conn", Call(None, "resolveConnection", [])),
                _raw('''
                    GraphQLSupport.Config cfg = toConfig(conn);
                    GraphQLSupport.applyBwSslClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
                    GraphQLSupport.applyHttpClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
                    GraphQLSupport support = new GraphQLSupport(cfg);

                    String query = childText(model, input, "query");
                    String variablesJson = childText(model, input, "variablesJson");
                    String op = childText(model, input, "operationName");
                    if (op == null || op.trim().isEmpty()) op = activityConfig == null ? "" : safe(activityConfig.getOperationName());
                    String headersJson = childText(model, input, "headersJson");
                    int timeoutOverride = 0;
                    try { timeoutOverride = activityConfig == null ? 0 : parseInt(activityConfig.getTimeoutMs()); } catch (Exception ignore) {}

                    GraphQLSupport.GraphQLResponse response = support.execute(query, variablesJson, op, headersJson, timeoutOverride);

                    if (isTrue(activityConfig == null ? "true" : activityConfig.getFailOnGraphQLErrors()) && response.hasErrors) {
                        throw new ActivityFault(activityContext, "GRAPHQL_ERRORS",
                                "GraphQL response contains errors", (Throwable) null);
                    }

                    return buildOutput(pc, response);
                '''),
            ),
            catches=(
                Catch("ActivityFault af", (_raw("throw af;"),)),
                Catch("Exception e", (_raw('''
                    throw new ActivityFault(activityContext, "GRAPHQL_REQUEST_FAILED",
                            e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
                '''),)),
            ),
        ),),
    )
    activity = Class(
        f"{_runtime_class_name(rm)}<N>", modifiers=("public",),
        extends="SyncActivity<N>", implements=(_constants(rm),),
        doc="Executes a GraphQL request (query/mutation) using a shared GraphQL Client resource.",
        members=(
            _activity_config(rm), *_lifecycle_members(rm), execute,
            _graphql_to_config(rm), _graphql_resolve_connection(rm),
            _graphql_build_output(rm), _element_method(), _child_text_method(),
            *_graphql_helpers(),
        ),
    )
    return JavaFile(
        package=_pkg(rm),
        imports=_graphql_imports(rm, (
            "com.tibco.bw.runtime.ActivityFault",
            "com.tibco.bw.runtime.ActivityLifecycleFault",
            "com.tibco.bw.runtime.ProcessContext",
            "com.tibco.bw.runtime.SyncActivity",
            "com.tibco.bw.runtime.annotation.Property",
        )),
        types=(activity,), auto_imports=False,
    )


def _graphql_async(rm: RenderModel) -> JavaFile:
    execute = Method(
        "void", "execute",
        params=(Param("N", "input", final=True),
                Param("ProcessContext<N>", "processContext", final=True),
                Param("AsyncActivityController", "controller", final=True)),
        throws=("ActivityFault", "ActivityRetryableFault"),
        modifiers=("public",), annotations=("Override",),
        body=(Try(
            body=(
                _raw('''
                    final ProcessingContext<N> pc = processContext.getXMLProcessingContext();
                    final Model<N> model = pc.getModel();
                '''),
                Decl(_resource_class(rm), "conn", Call(None, "resolveConnection", [])),
                _raw('''
                    GraphQLSupport.Config cfg = toConfig(conn);
                    GraphQLSupport.applyBwSslClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
                    GraphQLSupport.applyHttpClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
                    GraphQLSupport support = new GraphQLSupport(cfg);

                    String query = childText(model, input, "query");
                    String variablesJson = childText(model, input, "variablesJson");
                    String op = childText(model, input, "operationName");
                    if (op == null || op.trim().isEmpty()) op = activityConfig == null ? "" : safe(activityConfig.getOperationName());
                    String headersJson = childText(model, input, "headersJson");
                    int timeoutOverride = 0;
                    try { timeoutOverride = activityConfig == null ? 0 : parseInt(activityConfig.getTimeoutMs()); } catch (Exception ignore) {}

                    GraphQLSupport.GraphQLResponse response = support.execute(query, variablesJson, op, headersJson, timeoutOverride);
                    if (isTrue(activityConfig == null ? "true" : activityConfig.getFailOnGraphQLErrors()) && response.hasErrors) {
                        throw new ActivityFault(activityContext, "GRAPHQL_ERRORS", "GraphQL response contains errors", (Throwable) null);
                    }

                    // The HTTP call finished inside execute(), so hand the final
                    // activity output to the engine directly (setDone's value is the
                    // output when the activity completes synchronously).
                '''),
                CallStmt(Call(Ref("controller"), "setDone",
                              [Call(None, "buildOutput", [Ref("pc"), Ref("response")])])),
            ),
            catches=(
                Catch("ActivityFault af", (_raw("throw af;"),)),
                Catch("Exception e", (_raw('''
                    throw new ActivityFault(activityContext, "GRAPHQL_REQUEST_FAILED",
                            e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
                '''),)),
            ),
        ),),
    )
    post_execute = Method(
        "N", "postExecute",
        params=(Param("Serializable", "jobId", final=True),
                Param("ProcessContext<N>", "processContext", final=True)),
        throws=("ActivityFault",), modifiers=("public",), annotations=("Override",),
        body=(Comment("execute() already completed synchronously through setDone(output)."),
              Return(Lit(None))),
    )
    cancel = Method(
        "void", "cancel", params=(Param("ProcessContext<N>", "processContext", final=True),),
        modifiers=("public",), annotations=("Override",), body=(),
    )
    activity = Class(
        f"{_runtime_class_name(rm)}<N>", modifiers=("public",),
        extends="AsyncActivity<N>", implements=(_constants(rm),),
        doc="Asynchronous GraphQL request using a shared GraphQL Client resource.",
        members=(
            _activity_config(rm), *_lifecycle_members(rm), execute, post_execute, cancel,
            _graphql_to_config(rm), _graphql_resolve_connection(rm),
            _graphql_build_output(rm), _element_method(), _child_text_method(),
            *_graphql_helpers(),
        ),
    )
    return JavaFile(
        package=_pkg(rm),
        imports=_graphql_imports(rm, (
            "java.io.Serializable",
            "com.tibco.bw.runtime.ActivityFault",
            "com.tibco.bw.runtime.ActivityLifecycleFault",
            "com.tibco.bw.runtime.ActivityRetryableFault",
            "com.tibco.bw.runtime.AsyncActivity",
            "com.tibco.bw.runtime.AsyncActivityController",
            "com.tibco.bw.runtime.ProcessContext",
            "com.tibco.bw.runtime.annotation.Property",
        )),
        types=(activity,), auto_imports=False,
    )


def _graphql_subscription(rm: RenderModel) -> JavaFile:
    start = Method(
        "void", "start", throws=("ActivityLifecycleFault",),
        modifiers=("public",), annotations=("Override",),
        body=(_raw('''
            started = true;
            worker = new Thread(new Runnable() { @Override public void run() { runLoop(); } },
                    "GraphQLSubscription-" + eventSourceContext.getEventSourceName());
            worker.setDaemon(true);
            worker.start();
        '''),),
    )
    stop = Method(
        "void", "stop", modifiers=("public",), annotations=("Override",),
        body=(
            Assign(Ref("started"), Lit(False)),
            CallStmt(Call(Ref("wsRunning"), "set", [Lit(False)])),
            If(BinOp(Ref("worker"), "!=", Lit(None)), then=(
                CallStmt(Call(Ref("worker"), "interrupt", [])),
                Assign(Ref("worker"), Lit(None)),
            )),
        ),
    )
    destroy = Method(
        "void", "destroy", modifiers=("public",), annotations=("Override",),
        body=(CallStmt(Call(None, "stop", [])),),
    )
    is_started = Method(
        "boolean", "isStarted", modifiers=("public",), annotations=("Override",),
        body=(Return(Ref("started")),),
    )

    run_loop_try = Try(
        body=(
            Decl(_resource_class(rm), "conn", Call(None, "resolveConnection", [])),
            _raw('''
                GraphQLSupport.Config cfg = toConfig(conn);
                GraphQLSupport.applyBwSslClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
                GraphQLSupport.applyHttpClient(cfg, FrameworkUtil.getBundle(getClass()).getBundleContext());
                String query = safe(activityConfig == null ? "" : activityConfig.getQuery());
                if (query.trim().isEmpty()) query = "subscription { __typename }";
                String variables = safe(activityConfig == null ? "{}" : activityConfig.getVariablesJson());
                if (variables.trim().isEmpty()) variables = "{}";
                String op = safe(activityConfig == null ? "" : activityConfig.getOperationName());
                long pollMs = Math.max(1000, parseLong(activityConfig == null ? "5000" : activityConfig.getPollingIntervalMs(), 5000));
                long reconnectMs = Math.max(500, parseLong(activityConfig == null ? "3000" : activityConfig.getReconnectDelayMs(), 3000));

                if (cfg.useWebSocket) {
                    GraphQLSupport support = new GraphQLSupport(cfg);
                    runWebSocket(cfg, support.wsEndpointUrl(), query, variables, op, reconnectMs);
                } else {
                    runPolling(cfg, query, variables, op, pollMs);
                }
            '''),
        ),
        catches=(
            Catch("InterruptedException e", (Return(),)),
            Catch("Exception e", (_raw('''
                System.err.println("[palettekit] GraphQL subscription failed: " + e);
                sleepQuiet(3000);
            '''),)),
        ),
    )
    run_loop = Method(
        "void", "runLoop", modifiers=("private",),
        body=(While(Ref("started"), body=(run_loop_try,)),),
    )

    run_polling = Method(
        "void", "runPolling",
        params=(Param("GraphQLSupport.Config", "cfg"), Param("String", "query"),
                Param("String", "variables"), Param("String", "op"),
                Param("long", "pollMs")),
        modifiers=("private",), throws=("Exception",),
        body=(_raw('''
            GraphQLSupport support = new GraphQLSupport(cfg);
            while (started) {
                GraphQLSupport.GraphQLResponse response = support.execute(query, variables, op, "{}", 0);
                emit(response);
                Thread.sleep(pollMs);
            }
        '''),),
    )

    run_websocket = Method(
        "void", "runWebSocket",
        params=(Param("GraphQLSupport.Config", "cfg", final=True),
                Param("String", "wsUrl"),
                Param("String", "query", final=True),
                Param("String", "variables", final=True),
                Param("String", "op", final=True),
                Param("long", "reconnectMs")),
        modifiers=("private",), throws=("Exception",),
        body=(_raw('''
            wsRunning.set(true);
            final CountDownLatch done = new CountDownLatch(1);
            HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofMillis(Math.max(1000, cfg.connectionTimeoutMs))).build();
            WebSocket.Builder wb = client.newWebSocketBuilder();
            // auth header for WS handshake where supported
            if ("BEARER_TOKEN".equalsIgnoreCase(safe(cfg.authType)) && !safe(cfg.bearerToken).isEmpty()) {
                wb.header("Authorization", "Bearer " + cfg.bearerToken.trim());
            } else if ("API_KEY".equalsIgnoreCase(safe(cfg.authType)) && !safe(cfg.apiKeyValue).isEmpty()) {
                wb.header(safe(cfg.apiKeyHeaderName).isEmpty() ? "X-API-Key" : cfg.apiKeyHeaderName.trim(), cfg.apiKeyValue.trim());
            }
            wb.buildAsync(URI.create(wsUrl), new WebSocket.Listener() {
                private final StringBuilder buf = new StringBuilder();
                @Override public void onOpen(WebSocket webSocket) {
                    webSocket.request(1);
                    webSocket.sendText("{\\"type\\":\\"connection_init\\"}", true);
                    String payload = "{\\"query\\":" + GraphQLSupport.jsonQuote(query) + ",\\"variables\\":" + (variables == null || variables.trim().isEmpty() ? "{}" : variables.trim())
                            + (op != null && !op.trim().isEmpty() ? ",\\"operationName\\":" + GraphQLSupport.jsonQuote(op) : "") + "}";
                    webSocket.sendText("{\\"id\\":\\"1\\",\\"type\\":\\"subscribe\\",\\"payload\\":" + payload + "}", true);
                }
                @Override public CompletionStage<?> onText(WebSocket webSocket, CharSequence data, boolean last) {
                    buf.append(data);
                    if (last) {
                        String msg = buf.toString(); buf.setLength(0);
                        String type = GraphQLSupport.extractJsonString(msg, "type");
                        if ("next".equals(type)) {
                            String payload = GraphQLSupport.extractJsonValue(msg, "payload");
                            GraphQLSupport.GraphQLResponse r = GraphQLSupport.parseResponse(200, payload == null ? "{}" : payload);
                            try { emit(r); } catch (Exception e) { System.err.println("[palettekit] GraphQL subscription emit failed: " + e); }
                        } else if ("complete".equals(type) || "error".equals(type)) {
                            wsRunning.set(false); done.countDown(); webSocket.sendClose(WebSocket.NORMAL_CLOSURE, "done");
                        }
                    }
                    webSocket.request(1);
                    return null;
                }
                @Override public CompletionStage<?> onClose(WebSocket webSocket, int statusCode, String reason) {
                    wsRunning.set(false); done.countDown(); return null;
                }
                @Override public void onError(WebSocket webSocket, Throwable error) {
                    wsRunning.set(false); done.countDown();
                }
            });
            while (started && wsRunning.get()) {
                if (done.await(1, java.util.concurrent.TimeUnit.SECONDS)) break;
            }
            if (started) Thread.sleep(reconnectMs);
        '''),),
    )

    emit = Method(
        "void", "emit", params=(Param("GraphQLSupport.GraphQLResponse", "response"),),
        modifiers=("private",),
        body=(
            If(BinOp(Ref("response"), "==", Lit(None)), then=(Return(),)),
            CallStmt(Call(Ref("eventSourceContext"), "newEvent",
                          [Call(None, "buildOutput", [Ref("response")])])),
        ),
    )

    activity = Class(
        f"{_runtime_class_name(rm)}<N>", modifiers=("public",),
        extends="EventSource<N>", implements=(_constants(rm),),
        doc=("GraphQL subscription event source.\n"
             "Uses WebSocket (graphql-transport-ws) when wsEndpoint is configured, otherwise polls HTTP."),
        members=(
            _activity_config(rm),
            Field("boolean", "started", modifiers=("private", "volatile")),
            Field("Thread", "worker", modifiers=("private",)),
            Field("AtomicBoolean", "wsRunning", init=New("AtomicBoolean", [Lit(False)]),
                  modifiers=("private", "final")),
            Method("void", "init", params=(Param("EventSource.EventSourceKind", "kind", final=True),),
                   throws=("ActivityLifecycleFault",), modifiers=("public",),
                   annotations=("Override",), body=()),
            start, stop, destroy, is_started, run_loop, run_polling, run_websocket, emit,
            _graphql_to_config(rm, include_ssl_client=False),
            _graphql_resolve_connection(rm),
            _graphql_build_output(rm, subscription=True),
            _element_method(),
            Method("void", "sleepQuiet", params=(Param("long", "ms"),),
                   modifiers=("private",), body=(_raw('''
                       try { Thread.sleep(ms); } catch (InterruptedException ie) { Thread.currentThread().interrupt(); }
                   '''),)),
            Method("long", "parseLong", params=(Param("String", "v"), Param("long", "d")),
                   modifiers=("private", "static"), body=(_raw('''
                       try { return Long.parseLong(v == null ? "" : v.trim()); } catch (Exception e) { return d; }
                   '''),)),
            Method("String", "safe", params=(Param("String", "v"),),
                   modifiers=("private", "static"),
                   body=(Return(Ternary(BinOp(Ref("v"), "==", Lit(None)), Lit(""), Ref("v"))),)),
        ),
    )
    return JavaFile(
        package=_pkg(rm),
        imports=_graphql_imports(rm, (
            "java.net.URI",
            "java.net.http.HttpClient",
            "java.net.http.WebSocket",
            "java.time.Duration",
            "java.util.concurrent.CompletionStage",
            "java.util.concurrent.CountDownLatch",
            "java.util.concurrent.atomic.AtomicBoolean",
            "com.tibco.bw.runtime.ActivityLifecycleFault",
            "com.tibco.bw.runtime.EventSource",
            "com.tibco.bw.runtime.annotation.Property",
        )),
        types=(activity,), auto_imports=False,
    )


def _graphql_support(rm: RenderModel) -> JavaFile:
    config_fields = (
        Field("String", "scheme", init=Lit("HTTPS"), modifiers=("public",)),
        Field("String", "host", init=Lit(""), modifiers=("public",)),
        Field("int", "port", init=Lit(443), modifiers=("public",)),
        Field("String", "basePath", init=Lit(""), modifiers=("public",)),
        Field("String", "endpointPath", init=Lit("/graphql"), modifiers=("public",)),
        Field("boolean", "useWebSocket", init=Lit(False), modifiers=("public",)),
        Field("String", "wsPath", init=Lit("/graphql"), modifiers=("public",)),
        Field("int", "connectionTimeoutMs", init=Lit(10000), modifiers=("public",)),
        Field("int", "requestTimeoutMs", init=Lit(30000), modifiers=("public",)),
        Field("boolean", "enableSsl", init=Lit(True), modifiers=("public",)),
        Field("boolean", "validateServerCertificate", init=Lit(True), modifiers=("public",)),
        Field("String", "sslClient", init=Lit(""), modifiers=("public",)),
        Field("String", "authType", init=Lit("NONE"), modifiers=("public",)),
        Field("String", "username", init=Lit(""), modifiers=("public",)),
        Field("String", "password", init=Lit(""), modifiers=("public",)),
        Field("String", "bearerToken", init=Lit(""), modifiers=("public",)),
        Field("String", "apiKeyHeaderName", init=Lit("X-API-Key"), modifiers=("public",)),
        Field("String", "apiKeyValue", init=Lit(""), modifiers=("public",)),
        Field("String", "oauthTokenUrl", init=Lit(""), modifiers=("public",)),
        Field("String", "oauthClientId", init=Lit(""), modifiers=("public",)),
        Field("String", "oauthClientSecret", init=Lit(""), modifiers=("public",)),
        Field("String", "oauthScope", init=Lit(""), modifiers=("public",)),
        Field("String", "defaultHeadersJson", init=Lit("{}"), modifiers=("public",)),
        Field("boolean", "followRedirects", init=Lit(True), modifiers=("public",)),
        Field("int", "maxRetries", init=Lit(0), modifiers=("public",)),
        Field("int", "retryBackoffMs", init=Lit(500), modifiers=("public",)),
        Field("String", "proxyHost", init=Lit(""), modifiers=("public",)),
        Field("int", "proxyPort", init=Lit(0), modifiers=("public",)),
        Field("String", "httpClientResourceName", init=Lit(""), modifiers=("public",)),
        Field("boolean", "enableRequestLogging", init=Lit(False), modifiers=("public",)),
        Field("javax.net.ssl.SSLContext", "sslContext", modifiers=("public",)),
        Field("javax.net.ssl.HostnameVerifier", "hostnameVerifier", modifiers=("public",)),
    )
    response_fields = (
        Field("int", "statusCode", modifiers=("public",)),
        Field("String", "body", init=Lit(""), modifiers=("public",)),
        Field("String", "dataJson", init=Lit("null"), modifiers=("public",)),
        Field("String", "errorsJson", init=Lit(""), modifiers=("public",)),
        Field("String", "extensionsJson", init=Lit(""), modifiers=("public",)),
        Field("boolean", "hasErrors", modifiers=("public",)),
    )

    def body_method(ret, name, params, body, modifiers=("private",), throws=()):
        return Method(ret, name, params=tuple(params),
                      body=(_raw(body),) if body else (),
                      modifiers=tuple(modifiers), throws=tuple(throws))

    members = (
        Field("Config", "cfg", modifiers=("private", "final")),
        Field("HttpClient", "client", modifiers=("private", "final")),
        Method(None, "GraphQLSupport", params=(("Config", "cfg"),), modifiers=("public",),
               body=(_raw('''
                   this.cfg = cfg == null ? new Config() : cfg;
                   HttpClient.Builder b = HttpClient.newBuilder()
                           .connectTimeout(Duration.ofMillis(Math.max(1000, this.cfg.connectionTimeoutMs)))
                           .followRedirects(this.cfg.followRedirects ? HttpClient.Redirect.NORMAL : HttpClient.Redirect.NEVER);
                   // SSL/TLS: prefer BW SSL Client SR (IdentityTrust/SSLContext) when configured.
                   try {
                       javax.net.ssl.SSLContext effectiveSsl = this.cfg.sslContext;
                       if (effectiveSsl == null && !this.cfg.validateServerCertificate) {
                           // Dev-only fallback when no BW SSL Client SR is configured.
                           javax.net.ssl.TrustManager[] trustAll = new javax.net.ssl.TrustManager[] {
                               new javax.net.ssl.X509TrustManager() {
                                   public java.security.cert.X509Certificate[] getAcceptedIssuers() { return new java.security.cert.X509Certificate[0]; }
                                   public void checkClientTrusted(java.security.cert.X509Certificate[] certs, String authType) { }
                                   public void checkServerTrusted(java.security.cert.X509Certificate[] certs, String authType) { }
                               }
                           };
                           effectiveSsl = javax.net.ssl.SSLContext.getInstance("TLS");
                           effectiveSsl.init(null, trustAll, new java.security.SecureRandom());
                       }
                       if (effectiveSsl != null) {
                           b.sslContext(effectiveSsl);
                           javax.net.ssl.SSLParameters sslParams = effectiveSsl.getDefaultSSLParameters();
                           // BW6-like hostname verification behavior: HTTPS endpoint identification when validation enabled.
                           if (this.cfg.enableSsl && this.cfg.validateServerCertificate) {
                               sslParams.setEndpointIdentificationAlgorithm("HTTPS");
                           } else {
                               sslParams.setEndpointIdentificationAlgorithm(null);
                           }
                           b.sslParameters(sslParams);
                       }
                   } catch (Exception ignore) {
                       // fall back to default SSL context
                   }
                   this.client = b.build();
               '''),)),
        body_method("String", "endpointUrl", (), '''
            String scheme = safe(cfg.scheme).trim().isEmpty() ? (cfg.enableSsl ? "https" : "http") : cfg.scheme.trim().toLowerCase();
            String host = safe(cfg.host).trim();
            int port = cfg.port > 0 ? cfg.port : ("https".equals(scheme) ? 443 : 80);
            String base = normalizePath(cfg.basePath);
            String path = normalizePath(cfg.endpointPath);
            if (path.isEmpty()) path = "/graphql";
            return scheme + "://" + host + ":" + port + base + path;
        ''', modifiers=("public",)),
        body_method("String", "wsEndpointUrl", (), '''
            String scheme = safe(cfg.scheme).trim().toLowerCase();
            String wsScheme = "https".equals(scheme) || cfg.enableSsl ? "wss" : "ws";
            String host = safe(cfg.host).trim();
            int port = cfg.port > 0 ? cfg.port : ("wss".equals(wsScheme) ? 443 : 80);
            String base = normalizePath(cfg.basePath);
            String path = normalizePath(cfg.wsPath);
            if (path.isEmpty()) path = normalizePath(cfg.endpointPath);
            if (path.isEmpty()) path = "/graphql";
            return wsScheme + "://" + host + ":" + port + base + path;
        ''', modifiers=("public",)),
        body_method("String", "normalizePath", (("String", "p"),), '''
            String s = safe(p).trim();
            if (s.isEmpty()) return "";
            if (!s.startsWith("/")) s = "/" + s;
            if (s.endsWith("/") && s.length() > 1) s = s.substring(0, s.length() - 1);
            return s;
        ''', modifiers=("private", "static")),
        body_method("GraphQLResponse", "execute",
                    (("String", "query"), ("String", "variablesJson"),
                     ("String", "operationName"), ("String", "headersJson"),
                     ("int", "timeoutOverrideMs")),
                    '''
                        if (safe(cfg.host).trim().isEmpty()) {
                            throw new IOException("GraphQL host is not configured in GraphQL Client shared resource");
                        }
                        if (query == null || query.trim().isEmpty()) {
                            throw new IOException("GraphQL query is required");
                        }
                        String body = buildRequestBody(query, variablesJson, operationName);
                        int attempts = Math.max(1, cfg.maxRetries + 1);
                        Exception last = null;
                        for (int i = 0; i < attempts; i++) {
                            try {
                                HttpRequest.Builder rb = HttpRequest.newBuilder()
                                        .uri(URI.create(endpointUrl()))
                                        .timeout(Duration.ofMillis(timeoutOverrideMs > 0 ? timeoutOverrideMs : Math.max(1000, cfg.requestTimeoutMs)))
                                        .header("Content-Type", "application/json")
                                        .header("Accept", "application/graphql-response+json, application/json")
                                        .header("User-Agent", "TIBCO-BW-GraphQL-Connector/1.0")
                                        .POST(HttpRequest.BodyPublishers.ofString(body));
                                applyAuth(rb);
                                applyHeaders(rb, cfg.defaultHeadersJson);
                                applyHeaders(rb, headersJson);
                                HttpResponse<String> resp = client.send(rb.build(), HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
                                GraphQLResponse out = parseResponse(resp.statusCode(), resp.body() == null ? "" : resp.body());
                                if (resp.statusCode() >= 500 && i + 1 < attempts) {
                                    sleepBackoff(i);
                                    continue;
                                }
                                return out;
                            } catch (Exception e) {
                                last = e;
                                if (i + 1 < attempts) sleepBackoff(i); else throw e;
                            }
                        }
                        throw last == null ? new IOException("GraphQL request failed") : last;
                    ''', modifiers=("public",), throws=("Exception",)),
        body_method("void", "sleepBackoff", (("int", "attempt"),), '''
            try { Thread.sleep((long) Math.max(0, cfg.retryBackoffMs) * (attempt + 1)); } catch (InterruptedException ie) { Thread.currentThread().interrupt(); }
        '''),
        body_method("void", "applyAuth", (("HttpRequest.Builder", "rb"),), '''
            String type = safe(cfg.authType).trim().toUpperCase();
            if ("BASIC".equals(type)) {
                String token = Base64.getEncoder().encodeToString((safe(cfg.username) + ":" + safe(cfg.password)).getBytes(StandardCharsets.UTF_8));
                rb.header("Authorization", "Basic " + token);
            } else if ("BEARER_TOKEN".equals(type) && !safe(cfg.bearerToken).isEmpty()) {
                rb.header("Authorization", "Bearer " + safe(cfg.bearerToken).trim());
            } else if ("API_KEY".equals(type) && !safe(cfg.apiKeyValue).isEmpty()) {
                rb.header(safe(cfg.apiKeyHeaderName).isEmpty() ? "X-API-Key" : cfg.apiKeyHeaderName.trim(), cfg.apiKeyValue.trim());
            } else if ("OAUTH2_CLIENT_CREDENTIALS".equals(type)) {
                String token = fetchOAuthToken();
                if (!token.isEmpty()) rb.header("Authorization", "Bearer " + token);
            }
        ''', throws=("Exception",)),
        body_method("String", "fetchOAuthToken", (), '''
            if (safe(cfg.oauthTokenUrl).isEmpty()) throw new IOException("OAuth Token URL is required for OAUTH2_CLIENT_CREDENTIALS");
            StringBuilder form = new StringBuilder();
            form.append("grant_type=client_credentials");
            if (!safe(cfg.oauthScope).isEmpty()) form.append("&scope=").append(URLEncoder.encode(cfg.oauthScope.trim(), "UTF-8"));
            if (!safe(cfg.oauthClientId).isEmpty()) form.append("&client_id=").append(URLEncoder.encode(cfg.oauthClientId.trim(), "UTF-8"));
            if (!safe(cfg.oauthClientSecret).isEmpty()) form.append("&client_secret=").append(URLEncoder.encode(cfg.oauthClientSecret.trim(), "UTF-8"));
            HttpRequest req = HttpRequest.newBuilder()
                    .uri(URI.create(cfg.oauthTokenUrl.trim()))
                    .timeout(Duration.ofMillis(Math.max(1000, cfg.requestTimeoutMs)))
                    .header("Content-Type", "application/x-www-form-urlencoded")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(form.toString()))
                    .build();
            HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            if (resp.statusCode() >= 300) throw new IOException("OAuth token request failed: HTTP " + resp.statusCode());
            String token = extractJsonString(resp.body(), "access_token");
            if (token.isEmpty()) throw new IOException("OAuth token response missing access_token");
            return token;
        ''', throws=("Exception",)),
        body_method("void", "applyHeaders", (("HttpRequest.Builder", "rb"), ("String", "headersJson")), '''
            Map<String, String> headers = parseFlatJsonObject(headersJson);
            for (Map.Entry<String, String> e : headers.entrySet()) {
                if (e.getKey() != null && !e.getKey().trim().isEmpty()) rb.header(e.getKey().trim(), e.getValue() == null ? "" : e.getValue());
            }
        '''),
        body_method("String", "buildRequestBody",
                    (("String", "query"), ("String", "variablesJson"), ("String", "operationName")), '''
            StringBuilder sb = new StringBuilder();
            sb.append("{\\"query\\":").append(jsonQuote(query));
            if (variablesJson != null && !variablesJson.trim().isEmpty()) sb.append(",\\"variables\\":").append(variablesJson.trim());
            if (operationName != null && !operationName.trim().isEmpty()) sb.append(",\\"operationName\\":").append(jsonQuote(operationName.trim()));
            sb.append("}");
            return sb.toString();
        ''', modifiers=("public", "static")),
        body_method("GraphQLResponse", "parseResponse", (("int", "status"), ("String", "body")), '''
            GraphQLResponse r = new GraphQLResponse();
            r.statusCode = status;
            r.body = body == null ? "" : body;
            r.dataJson = extractJsonValue(r.body, "data");
            r.errorsJson = extractJsonValue(r.body, "errors");
            r.extensionsJson = extractJsonValue(r.body, "extensions");
            r.hasErrors = r.errorsJson != null && !r.errorsJson.isEmpty() && !"null".equals(r.errorsJson);
            if (r.dataJson == null || r.dataJson.isEmpty()) r.dataJson = "null";
            return r;
        ''', modifiers=("public", "static")),
        body_method("Map<String, String>", "parseFlatJsonObject", (("String", "json"),), '''
            Map<String, String> out = new LinkedHashMap<String, String>();
            if (json == null) return out;
            String s = json.trim();
            if (!s.startsWith("{") || !s.endsWith("}")) return out;
            int i = 1;
            while (i < s.length() - 1) {
                i = skipWs(s, i);
                if (i >= s.length() - 1 || s.charAt(i) == '}') break;
                if (s.charAt(i) != '"') { i++; continue; }
                int[] k = readString(s, i);
                String key = k == null ? null : s.substring(k[0] + 1, k[1] - 1);
                i = k == null ? i + 1 : k[1];
                i = skipWs(s, i);
                if (i < s.length() && s.charAt(i) == ':') i++;
                i = skipWs(s, i);
                int[] v = readValue(s, i);
                if (v == null) break;
                String raw = s.substring(v[0], v[1]).trim();
                out.put(key, unquoteJsonValue(raw));
                i = v[1];
                i = skipWs(s, i);
                if (i < s.length() && s.charAt(i) == ',') i++;
            }
            return out;
        ''', modifiers=("public", "static")),
        body_method("String", "unquoteJsonValue", (("String", "raw"),), '''
            if (raw == null) return "";
            raw = raw.trim();
            if (raw.startsWith("\\"") && raw.endsWith("\\"") && raw.length() >= 2) {
                return raw.substring(1, raw.length() - 1).replace("\\\\\\"", "\\"").replace("\\\\n", "\\n").replace("\\\\r", "\\r").replace("\\\\t", "\\t").replace("\\\\\\\\", "\\\\");
            }
            if ("null".equals(raw)) return "";
            return raw;
        ''', modifiers=("private", "static")),
        body_method("int[]", "readString", (("String", "s"), ("int", "i")), '''
            if (i >= s.length() || s.charAt(i) != '"') return null;
            int j = i + 1; boolean esc = false;
            while (j < s.length()) {
                char c = s.charAt(j);
                if (esc) { esc = false; j++; continue; }
                if (c == '\\\\') { esc = true; j++; continue; }
                if (c == '"') return new int[]{i, j + 1};
                j++;
            }
            return null;
        ''', modifiers=("private", "static")),
        body_method("int[]", "readValue", (("String", "s"), ("int", "i")), '''
            if (i >= s.length()) return null;
            char c = s.charAt(i);
            if (c == '"') return readString(s, i);
            if (c == '{' || c == '[') return readComposite(s, i, c == '{' ? '}' : ']');
            int j = i;
            while (j < s.length()) {
                char cj = s.charAt(j);
                if (cj == ',' || cj == '}' || cj == ']' || Character.isWhitespace(cj)) break;
                j++;
            }
            return j > i ? new int[]{i, j} : null;
        ''', modifiers=("private", "static")),
        body_method("int[]", "readComposite", (("String", "s"), ("int", "i"), ("char", "close")), '''
            int depth = 0; boolean inStr = false; boolean esc = false;
            for (int j = i; j < s.length(); j++) {
                char c = s.charAt(j);
                if (inStr) { if (esc) esc = false; else if (c == '\\\\') esc = true; else if (c == '"') inStr = false; continue; }
                if (c == '"') { inStr = true; continue; }
                if (c == s.charAt(i)) depth++; else if (c == close) { depth--; if (depth == 0) return new int[]{i, j + 1}; }
            }
            return null;
        ''', modifiers=("private", "static")),
        body_method("int", "skipWs", (("String", "s"), ("int", "i")), '''
            while (i < s.length() && Character.isWhitespace(s.charAt(i))) i++; return i;
        ''', modifiers=("private", "static")),
        body_method("String", "extractJsonString", (("String", "json"), ("String", "key")), '''
            String v = extractJsonValue(json, key); return v == null ? "" : unquoteJsonValue(v);
        ''', modifiers=("public", "static")),
        body_method("String", "extractJsonValue", (("String", "json"), ("String", "key")), '''
            if (json == null) return null;
            String needle = "\\"" + key + "\\"";
            int i = json.indexOf(needle);
            while (i >= 0) {
                int c = json.indexOf(':', i + needle.length());
                if (c < 0) return null;
                int v = skipWs(json, c + 1);
                int[] r = readValue(json, v);
                if (r != null) return json.substring(r[0], r[1]).trim();
                i = json.indexOf(needle, i + needle.length());
            }
            return null;
        ''', modifiers=("public", "static")),
        body_method("String", "jsonQuote", (("String", "value"),), '''
            if (value == null) return "null";
            StringBuilder sb = new StringBuilder("\\"");
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                switch (c) {
                    case '"': sb.append("\\\\\\""); break;
                    case '\\\\': sb.append("\\\\\\\\"); break;
                    case '\\n': sb.append("\\\\n"); break;
                    case '\\r': sb.append("\\\\r"); break;
                    case '\\t': sb.append("\\\\t"); break;
                    case '\\b': sb.append("\\\\b"); break;
                    case '\\f': sb.append("\\\\f"); break;
                    default: if (c < 0x20) sb.append(String.format("\\\\u%04x", (int) c)); else sb.append(c);
                }
            }
            sb.append('"');
            return sb.toString();
        ''', modifiers=("public", "static")),
        body_method("void", "applyBwSslClient", (("Config", "cfg"), ("org.osgi.framework.BundleContext", "ctx")), '''
            if (cfg == null || ctx == null) return;
            String name = cfg.sslClient == null ? "" : cfg.sslClient.trim();
            if (name.isEmpty()) return;
            try {
                String className = "com.tibco.bw.sharedresource.trinity.ssl.client.runtime.SSLClientResource";
                org.osgi.framework.ServiceReference<?>[] refs = ctx.getServiceReferences(className, "(name=" + name + ")");
                if (refs == null || refs.length == 0) {
                    refs = ctx.getServiceReferences(className, "(service.pid=" + name + ")");
                }
                if (refs == null || refs.length == 0) {
                    refs = ctx.getServiceReferences(className, "(resource.name=" + name + ")");
                }
                if (refs == null || refs.length == 0) {
                    refs = ctx.getServiceReferences(className, null);
                }
                if (refs == null) return;
                for (org.osgi.framework.ServiceReference<?> ref : refs) {
                    Object svc = ctx.getService(ref);
                    if (svc == null) continue;
                    if (!className.equals(svc.getClass().getName()) && !className.equals(svc.getClass().getSuperclass() == null ? "" : svc.getClass().getSuperclass().getName())) {
                        // still try by method presence
                    }
                    try {
                        java.lang.reflect.Method getName = svc.getClass().getMethod("getName");
                        Object n = getName.invoke(svc);
                        if (!(name.equals(String.valueOf(n)) || refs.length == 1)) continue;
                        java.lang.reflect.Method getIdentityTrust = svc.getClass().getMethod("getIdentityTrust");
                        Object it = getIdentityTrust.invoke(svc);
                        if (it != null) {
                            java.lang.reflect.Method getSsl = it.getClass().getMethod("getSSLContext");
                            Object sc = getSsl.invoke(it);
                            if (sc instanceof javax.net.ssl.SSLContext) cfg.sslContext = (javax.net.ssl.SSLContext) sc;
                            try {
                                java.lang.reflect.Method getHv = it.getClass().getMethod("getHostnameVerifier");
                                Object hv = getHv.invoke(it);
                                if (hv instanceof javax.net.ssl.HostnameVerifier) cfg.hostnameVerifier = (javax.net.ssl.HostnameVerifier) hv;
                            } catch (Throwable ignoreHv) { }
                        }
                        return;
                    } catch (Throwable ignoreSvc) {
                        // try next ref
                    }
                }
            } catch (Throwable ignore) {
                // leave cfg.sslContext null; fallback behavior applies
            }
        ''', modifiers=("public", "static")),
        body_method("void", "applyHttpClient", (("Config", "cfg"), ("org.osgi.framework.BundleContext", "ctx")), '''
            if (cfg == null || ctx == null) return;
            String name = cfg.httpClientResourceName == null ? "" : cfg.httpClientResourceName.trim();
            if (name.isEmpty()) return;
            try {
                String className = "com.tibco.bw.sharedresource.http.api.client.HTTPClientConfiguration";
                org.osgi.framework.ServiceReference<?>[] refs = ctx.getServiceReferences(className, null);
                if (refs == null) return;
                for (org.osgi.framework.ServiceReference<?> ref : refs) {
                    boolean match = false;
                    for (String key : ref.getPropertyKeys()) {
                        if (name.equals(String.valueOf(ref.getProperty(key)))) { match = true; break; }
                    }
                    if (!match) continue;
                    Object client = ctx.getService(ref);
                    if (client == null) continue;
                    try {
                        cfg.scheme = invokeString(client, "getScheme", cfg.scheme);
                        cfg.host = invokeString(client, "getHost", cfg.host);
                        cfg.port = invokeInt(client, "getPort", cfg.port);
                        cfg.connectionTimeoutMs = invokeInt(client, "getConnectionTimeout", cfg.connectionTimeoutMs);
                        cfg.requestTimeoutMs = invokeInt(client, "getSoTimeout", cfg.requestTimeoutMs);
                        cfg.followRedirects = invokeBoolean(client, "isAcceptRedirect", cfg.followRedirects);
                        cfg.maxRetries = invokeInt(client, "getRetryCount", cfg.maxRetries);
                        cfg.validateServerCertificate = true;
                    } finally {
                        ctx.ungetService(ref);
                    }
                    return;
                }
            } catch (Throwable ignore) {
                // fall back to the connector configuration
            }
        ''', modifiers=("public", "static")),
        body_method("String", "invokeString",
                    (("Object", "target"), ("String", "method"), ("String", "fallback")), '''
            try {
                Object value = target.getClass().getMethod(method).invoke(target);
                return value == null ? fallback : String.valueOf(value);
            } catch (Throwable t) {
                return fallback;
            }
        ''', modifiers=("private", "static")),
        body_method("int", "invokeInt", (("Object", "target"), ("String", "method"), ("int", "fallback")), '''
            try {
                Object value = target.getClass().getMethod(method).invoke(target);
                return value instanceof Number ? ((Number) value).intValue() : fallback;
            } catch (Throwable t) {
                return fallback;
            }
        ''', modifiers=("private", "static")),
        body_method("boolean", "invokeBoolean",
                    (("Object", "target"), ("String", "method"), ("boolean", "fallback")), '''
            try {
                Object value = target.getClass().getMethod(method).invoke(target);
                return value instanceof Boolean ? ((Boolean) value) : fallback;
            } catch (Throwable t) {
                return fallback;
            }
        ''', modifiers=("private", "static")),
        body_method("String", "safe", (("String", "s"),), '''
            return s == null ? "" : s;
        ''', modifiers=("private", "static")),
    )

    support = Class(
        "GraphQLSupport", modifiers=("public",),
        doc="Enterprise-grade GraphQL transport support for BW6 GraphQL connector activities.",
        members=(
            Class("Config", modifiers=("public", "static", "final"), members=config_fields),
            Class("GraphQLResponse", modifiers=("public", "static", "final"),
                  members=response_fields),
            *members,
        ),
    )
    return JavaFile(
        package=_pkg(rm),
        imports=(
            "java.io.IOException",
            "java.net.URI",
            "java.net.URLEncoder",
            "java.net.http.HttpClient",
            "java.net.http.HttpRequest",
            "java.net.http.HttpResponse",
            "java.nio.charset.StandardCharsets",
            "java.time.Duration",
            "java.util.Base64",
            "java.util.LinkedHashMap",
            "java.util.Map",
        ),
        types=(support,), auto_imports=False,
    )


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------

_BUILDERS = {
    "sync": _sync_activity,
    "async": _async_activity,
    "starter": _event_source,
    "graphql-query": _graphql_query,
    "graphql-async": _graphql_async,
    "graphql-subscription": _graphql_subscription,
}


def build_runtime_sources(rm: RenderModel) -> tuple[RuntimeSource, ...] | None:
    """Emitter sources for a built-in runtime variant, or ``None`` if unknown.

    ``None`` keeps the legacy template path working for user-supplied
    ``runtimeTemplate`` directories.
    """
    rm = as_render_model(rm)
    variant = rm.activity.runtime_template or rm.activity.kind
    builder = _BUILDERS.get(variant)
    if builder is None:
        return None
    sources = [RuntimeSource(f"{_runtime_class_name(rm)}.java", builder(rm))]
    if variant.startswith("graphql"):
        sources.append(RuntimeSource("GraphQLSupport.java", _graphql_support(rm)))
    return tuple(sources)
