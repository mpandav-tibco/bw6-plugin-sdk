"""Runtime-bundle generation for shared resources."""
from __future__ import annotations

from pathlib import Path

from ..descriptor import Field, SharedResource
from ..java_emitter import (
    Access,
    Assign,
    BinOp,
    Call,
    CallStmt,
    Cast,
    Catch,
    Decl,
    Expr,
    If,
    JavaFile,
    Lit,
    Method,
    New,
    Param,
    Raw,
    Ref,
    Return,
    Ternary,
    Try,
)
from ..java_emitter import Class as JavaClass
from ..java_emitter import Field as JavaField
from ..java_emitter import Interface as JavaInterface
from ..render_model import RenderModel
from .common import (
    JAVA_TYPE,
    _cap,
    _flatten_fields,
    _manifest,
    _ns,
    _pkg,
    _write,
    qualified_version,
)

# Activities of one palette live in separate bundles, so a static in shared code exists once per bundle.
# The resource object is the one thing they all hold, so it carries the state they must share
# (an HTTP client and its connection pool, a cached token). Keep only JDK types in it.
_SHARED_STATE_TYPE = "java.util.concurrent.ConcurrentMap<String, Object>"


_RESOURCE_REFERENCE = "com.tibco.bw.sharedresource.runtime.ResourceReference"


def _reference_dependency_code(fname: str, f: Field, impl: str) -> str:
    """Statements that make BW hand the shared resource picked in `fname` to the resource.

    This is how TIBCO's own HTTP Client resource receives its SSL Client, Identity and OAuth resources: a
    dependency filtered on the picked resource's name, with bind/unbind methods on the resource object.
    """
    rtype = str(f.resource_type)
    cap = _cap(fname)
    # a reference the user must fill in is mandatory; BW then reports the resource as unresolved without it
    cardinality = "OPTIONAL_SINGULAR" if getattr(f, "optional", False) else "MANDATORY_SINGULAR"
    code = f"""final String {fname}Name = {impl}.referenceName(config, "{rtype}", "{fname}");
                if (!{fname}Name.isEmpty()) {{
                    builder.withReference(ResourceDependencyBuilder.builder()
                            .withName("{fname}")
                            .withInterface(ResourceReference.class)
                            .withTargetFilter("(.name=" + {fname}Name + ")")
                            .withBindMethod("bind{cap}Reference")
                            .withUnbindMethod("unbind{cap}Reference")
                            .withCardinality(ResourceDependencyDescriptor.Cardinality.{cardinality})
                            .withUpdatePolicy(ResourceDependencyDescriptor.UpdatePolicy.DYNAMIC)
                            .build());
                }}"""
    return "\n".join(line[16:] if line.startswith(" " * 16) else line for line in code.splitlines())


# The name of the resource picked in a reference field. Studio stores it either in the list of identity
# references (typed by resource type) or as `.resourceref.<attribute>.value`.
_REFERENCE_NAME_CODE = (
    "final Object identities = config.get(\".identityReferences\");\n"
    "        if (identities instanceof Iterable) {\n"
    "            for (Object entry : (Iterable<?>) identities) {\n"
    "                if (entry instanceof String[]) {\n"
    "                    final String[] pair = (String[]) entry;\n"
    "                    if (pair.length > 1 && type.equals(pair[0]) && pair[1] != null && !pair[1].isEmpty()) {\n"
    "                        return pair[1];\n"
    "                    }\n"
    "                }\n"
    "            }\n"
    "        }\n"
    "        final String capital = Character.toUpperCase(attribute.charAt(0)) + attribute.substring(1);\n"
    "        for (String key : new String[] {\".resourceref.\" + attribute + \".value\", \".resourceref.\" + capital + \".value\"}) {\n"
    "            final Object value = config.get(key);\n"
    "            if (value instanceof String && !((String) value).isEmpty()) {\n"
    "                return (String) value;\n"
    "            }\n"
    "        }\n"
    "        return \"\";")


def _runtime_interface(
    r: SharedResource,
    ref_fields: list[tuple[str, Field]],
    *,
    iface: str,
    runtime_pkg: str,
) -> JavaFile:
    """Return the runtime resource interface."""
    # interface
    methods = (*(
        Method(JAVA_TYPE[f.type], f"get{_cap(fname)}", body=None)
        for fname, f in _flatten_fields(r.fields)
    ), *(
        # the BW shared resource picked in this field, once BW has bound it (null while unbound)
        Method(_RESOURCE_REFERENCE, f"get{_cap(fname)}Reference", body=None)
        for fname, _f in ref_fields
    ), Method(_SHARED_STATE_TYPE, "getSharedState", body=None))
    return JavaFile(
        package=runtime_pkg,
        types=(JavaInterface(iface, members=methods),),
    )


def _runtime_impl_fields(r: SharedResource) -> tuple[list, list, list, list]:
    """Collect impl fields, constructor assigns, getters and toString parts."""
    impl_fields = []
    ctor_assigns = []
    getters = []
    to_string_parts = []
    for fname, f in _flatten_fields(r.fields):
        jt = JAVA_TYPE[f.type]
        impl_fields.append(JavaField(jt, fname, modifiers=("private", "final")))
        if f.type in ("string", "password"):
            dval = (f.default if getattr(f, "default", "") else "")
            value = Call(None, "string", [Ref("config"), Lit(fname), Lit(dval)])
            if getattr(f, "resource_type", None):
                # the picked resource's name is stored as `.resourceref.<Attribute>.value`, not under the field name
                value = Call(None, "referenceName", [Ref("config"), Lit(str(f.resource_type)), Lit(fname)])
            if f.type == "password":
                # Studio stores passwords obfuscated (#!...); plain text passes through unchanged.
                value = Call(Ref("context"), "getDecryptedPasswordValue", [value])
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), value))
        elif f.type in ("int","integer","short","long"):
            dval = (f.default if getattr(f, "default", "") else "0")
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), Call(None, "integer", [Ref("config"), Lit(fname), Ref(str(dval))])))
        elif f.type in ("boolean","bool"):
            dval = "true" if str(getattr(f, "default", "")).lower() == "true" else "false"
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), Call(None, "bool", [Ref("config"), Lit(fname), Ref(dval)])))
        elif f.type in ("float","double"):
            dval = (f.default if getattr(f, "default", "") else "0.0")
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), Call(None, "decimal", [Ref("config"), Lit(fname), Ref(str(dval))])))
        elif f.type == "decimal":
            dval = (f.default if getattr(f, "default", "") else "0")
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), Call(None, "bd", [Ref("config"), Lit(fname), Lit(dval)])))
        getters.append(Method(jt, f"get{_cap(fname)}", body=(Return(Ref(fname)),),
                              modifiers=("public",), annotations=("Override",)))
        if f.type != "password" and fname.lower() not in ("password","apikey","secret","token","authorization"):
            to_string_parts.append(fname)
    return impl_fields, ctor_assigns, getters, to_string_parts


def _runtime_to_string(name: str, to_string_parts: list[str]):
    """Build the impl `toString` expression."""
    if to_string_parts:
        to_string: Expr = Lit(f"{name} [")
        for i, part in enumerate(to_string_parts):
            if i:
                to_string = BinOp(to_string, "+", Lit(", "))
            to_string = BinOp(to_string, "+", BinOp(Lit(f"{part}="), "+", Ref(part)))
        to_string = BinOp(to_string, "+", Lit("]"))
    else:
        to_string = Lit(name)
    return to_string


def _runtime_helpers(ref_fields: list[tuple[str, Field]]) -> tuple:
    """Build the impl private static helper methods."""
    map_param = Param("Map<String, ?>", "config")
    helpers: tuple[Method, ...] = (
        Method("String", "string",
               params=(map_param, Param("String", "key"), Param("String", "fallback")),
               body=(
                   Decl("Object", "value",
                        Ternary(BinOp(Ref("config"), "==", Lit(None)), Lit(None),
                                Call(Ref("config"), "get", [Ref("key")]))),
                   Return(Ternary(BinOp(Ref("value"), "==", Lit(None)), Ref("fallback"),
                                  Call(Ref("String"), "valueOf", [Ref("value")]))),
               ),
               modifiers=("private", "static")),
        Method("int", "integer",
               params=(map_param, Param("String", "key"), Param("int", "fallback")),
               body=(
                   Try(
                       body=(Return(Call(Ref("Integer"), "parseInt", [
                           Call(None, "string", [Ref("config"), Ref("key"),
                                                 Call(Ref("String"), "valueOf", [Ref("fallback")])])])),),
                       catches=(Catch("NumberFormatException e", (Return(Ref("fallback")),)),),
                   ),
               ),
               modifiers=("private", "static")),
        Method("boolean", "bool",
               params=(map_param, Param("String", "key"), Param("boolean", "fallback")),
               body=(
                   Decl("Object", "value",
                        Ternary(BinOp(Ref("config"), "==", Lit(None)), Lit(None),
                                Call(Ref("config"), "get", [Ref("key")]))),
                   If(BinOp(Ref("value"), "==", Lit(None)), then=(Return(Ref("fallback")),)),
                   Return(Call(Ref("Boolean"), "parseBoolean",
                               [Call(Ref("String"), "valueOf", [Ref("value")])])),
               ),
               modifiers=("private", "static")),
        Method("double", "decimal",
               params=(map_param, Param("String", "key"), Param("double", "fallback")),
               body=(
                   Try(
                       body=(Return(Call(Ref("Double"), "parseDouble", [
                           Call(None, "string", [Ref("config"), Ref("key"),
                                                 Call(Ref("String"), "valueOf", [Ref("fallback")])])])),),
                       catches=(Catch("NumberFormatException e", (Return(Ref("fallback")),)),),
                   ),
               ),
               modifiers=("private", "static")),
        Method("java.math.BigDecimal", "bd",
               params=(map_param, Param("String", "key")),
               body=(
                   Try(
                       body=(Return(New("java.math.BigDecimal", [
                           Call(None, "string", [Ref("config"), Ref("key"), Lit("0")])])),),
                       catches=(Catch("NumberFormatException e",
                                      (Return(Ref("java.math.BigDecimal.ZERO")),)),),
                   ),
               ),
               modifiers=("private", "static")),
    )

    if ref_fields:
        helpers = (*helpers, Method(
            "String", "referenceName",
            params=(Param("Map<String, ?>", "config"), Param("String", "type"), Param("String", "attribute")),
            body=(Raw(_REFERENCE_NAME_CODE),), modifiers=("static",)))
    return helpers


def _runtime_reference_members(ref_fields: list[tuple[str, Field]]) -> list:
    """Build the impl reference bind/unbind/getter members."""
    reference_members = []
    for fname, _f in ref_fields:
        cap = _cap(fname)
        reference_members += [
            JavaField(_RESOURCE_REFERENCE, f"{fname}Reference", modifiers=("private", "volatile")),
            # called by BW (named in the dependency the factory declares) when the picked resource appears,
            # changes or goes away
            Method("void", f"bind{cap}Reference", params=(Param(_RESOURCE_REFERENCE, "reference"),),
                   body=(Assign(Ref(f"this.{fname}Reference"), Ref("reference")),), modifiers=("public",)),
            Method("void", f"unbind{cap}Reference",
                   body=(Assign(Ref(f"this.{fname}Reference"), Lit(None)),), modifiers=("public",)),
            Method(_RESOURCE_REFERENCE, f"get{cap}Reference", body=(Return(Ref(f"{fname}Reference")),),
                   modifiers=("public",), annotations=("Override",)),
        ]
    return reference_members


def _runtime_impl(
    r: SharedResource,
    ref_fields: list[tuple[str, Field]],
    *,
    name: str,
    iface: str,
    impl: str,
    runtime_pkg: str,
) -> JavaFile:
    """Return the runtime resource implementation class."""
    # impl
    impl_fields, ctor_assigns, getters, to_string_parts = _runtime_impl_fields(r)
    to_string = _runtime_to_string(name, to_string_parts)
    helpers = _runtime_helpers(ref_fields)
    ctor = Method(None, impl, params=(Param("SharedResourceContext", "context"),),
                  body=(Decl("Map<String, ?>", "config",
                             Call(Ref("context"), "getSharedResourceConfiguration", [])),
                        *ctor_assigns),
                  modifiers=("public",))
    shared_state_field = JavaField(_SHARED_STATE_TYPE, "sharedState", modifiers=("private", "final"),
                                   init=New("java.util.concurrent.ConcurrentHashMap<String, Object>", []))
    shared_state_getter = Method(_SHARED_STATE_TYPE, "getSharedState", body=(Return(Ref("sharedState")),),
                                 modifiers=("public",), annotations=("Override",))
    reference_members = _runtime_reference_members(ref_fields)
    to_string_method = Method("String", "toString", body=(Return(to_string),),
                              modifiers=("public",), annotations=("Override",))
    return JavaFile(
        package=runtime_pkg,
        imports=("java.util.Map",
                 "com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext"),
        types=(JavaClass(impl, modifiers=("public",), implements=(iface,),
                         members=(*impl_fields, shared_state_field, *reference_members, ctor, *helpers, *getters,
                                  shared_state_getter, to_string_method)),),
    )


def _runtime_factory_create(
    context_param: Param,
    *,
    iface: str,
    impl: str,
    factory: str,
    fault: str,
) -> Method:
    """Build the factory `create` method."""
    return Method("ResourceDependencyHandler", "create", params=(context_param,),
           throws=(fault,), modifiers=("public",), annotations=("Override",),
           body=(
               Decl(iface, "resource", New(impl, [Ref("context")])),
               Decl("BundleContext", "bundleContext",
                    Call(Call(Ref("FrameworkUtil"), "getBundle",
                              [Access(Ref(factory), "class")]),
                         "getBundleContext", [])),
               Decl("Dictionary<String, Object>", "properties",
                    New("java.util.Hashtable<String, Object>")),
               CallStmt(Call(Ref("properties"), "put",
                             [Lit("resource.type"), Ref("RESOURCE_TYPE")])),
               CallStmt(Call(Ref("properties"), "put",
                             [Lit("resource.name"),
                              Call(Ref("context"), "getSharedResourceName", [])])),
               Assign(Ref("registration"),
                      Call(Ref("bundleContext"), "registerService",
                           [Call(Access(Ref(iface), "class"), "getName", []),
                            Ref("resource"), Ref("properties")])),
               # Build the dependency handler ourselves (this is what TIBCO's own
               # SharedResourceFactory implementations do): the runtime only hands
               # one to SharedResourceContext after create() returns, and newer BW
               # versions no longer expose it there at all.
               Assign(Ref("handler"),
                      Call(Ref("this"), "buildHandler",
                           [Ref("context"), Ref("resource")])),
               Return(Ref("handler")),
           ))


def _runtime_factory_build_handler(
    context_param: Param,
    *,
    iface: str,
    impl: str,
    ref_fields: list[tuple[str, Field]],
) -> Method:
    """Build the factory `buildHandler` method."""
    return Method("ResourceDependencyHandler", "buildHandler",
           params=(context_param, Param("Object", "resource")),
           modifiers=("private",),
           body=(Try(
               body=(
                   Decl("Map<String, Object>", "config", Cast(
                       "Map<String, Object>",
                       Call(Ref("context"), "getSharedResourceConfiguration", []))),
                   Decl("ResourceReferenceDescriptorBuilder", "builder",
                        Call(Call(Call(Call(Call(
                            Call(Ref("ResourceReferenceDescriptorBuilder"), "builder", []),
                            "withName", [Call(Ref("context"), "getSharedResourceName", [])]),
                            "withType", [Ref("RESOURCE_TYPE")]),
                            "withResource", [Ref("resource")]),
                            "withConfiguration", [Ref("config")]),
                            "withBusinessInterface",
                            [Call(Access(Ref(iface), "class"), "getName", [])])),
                   *(Raw(_reference_dependency_code(fname, f, impl)) for fname, f in ref_fields),
                   Decl("ResourceReferenceDescriptor", "descriptor", Call(Ref("builder"), "build", [])),
                   Return(New("ResourceDependencyHandler", [Ref("descriptor")])),
               ),
               catches=(Catch("ResourceException e",
                              (Raw("throw new IllegalStateException(e);"),)),),
           ),))


def _runtime_factory(
    *,
    name: str,
    ns: str,
    iface: str,
    impl: str,
    factory: str,
    runtime_pkg: str,
    ref_fields: list[tuple[str, Field]],
) -> JavaFile:
    """Return the runtime resource factory class."""
    # factory
    fault = "SharedResourceLifeCycleFault"
    context_param = Param("SharedResourceContext", "context")
    return JavaFile(
        package=runtime_pkg,
        imports=("java.util.Dictionary", "java.util.Hashtable", "java.util.Map",
                 "org.osgi.framework.BundleContext", "org.osgi.framework.FrameworkUtil",
                 "org.osgi.framework.ServiceRegistration",
                 "com.tibco.bw.sharedresource.runtime.ResourceDependencyHandler",
                 "com.tibco.bw.sharedresource.runtime.ResourceDependencyDescriptor",
                 "com.tibco.bw.sharedresource.runtime.ResourceReference",
                 "com.tibco.bw.sharedresource.runtime.ResourceReferenceDescriptor",
                 "com.tibco.bw.sharedresource.runtime.builder.ResourceDependencyBuilder",
                 "com.tibco.bw.sharedresource.runtime.builder.ResourceReferenceDescriptorBuilder",
                 "com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext",
                 "com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory",
                 "com.tibco.bw.sharedresource.runtime.exception.ResourceException",
                 f"com.tibco.bw.sharedresource.runtime.configuration.{fault}"),
        types=(JavaClass(
            factory, modifiers=("public",), implements=("SharedResourceFactory",),
            members=(
                JavaField("String", "RESOURCE_TYPE", init=Lit(f"{{{ns}}}{name}"),
                          modifiers=("static", "final")),
                JavaField("ServiceRegistration<?>", "registration", modifiers=("private",)),
                JavaField("ResourceDependencyHandler", "handler", modifiers=("private",)),
                Method("String", "getName", body=(Return(Lit(name)),),
                       modifiers=("public",), annotations=("Override",)),
                _runtime_factory_create(
                    context_param,
                    iface=iface,
                    impl=impl,
                    factory=factory,
                    fault=fault,
                ),
                _runtime_factory_build_handler(
                    context_param,
                    iface=iface,
                    impl=impl,
                    ref_fields=ref_fields,
                ),
                Method("void", "start", params=(context_param,), throws=(fault,),
                       modifiers=("public",), annotations=("Override",), body=()),
                Method("void", "stop", params=(context_param,), throws=(fault,),
                       modifiers=("public",), annotations=("Override",), body=()),
                Method("ResourceDependencyHandler", "update", params=(context_param,),
                       throws=(fault,), modifiers=("public",), annotations=("Override",),
                       body=(
                           If(BinOp(Ref("handler"), "!=", Lit(None)),
                              then=(Return(Ref("handler")),)),
                           Decl("Object", "instance",
                                Call(Ref("context"), "getSharedResourceInstance", [])),
                           If(BinOp(Ref("instance"), "==", Lit(None)),
                              then=(Return(Lit(None)),)),
                           Assign(Ref("handler"),
                                  Call(Ref("this"), "buildHandler",
                                       [Ref("context"), Ref("instance")])),
                           Return(Ref("handler")),
                       )),
                Method("void", "delete", params=(context_param,), throws=(fault,),
                       modifiers=("public",), annotations=("Override",),
                       body=(If(BinOp(Ref("registration"), "!=", Lit(None)),
                                then=(CallStmt(Call(Ref("registration"), "unregister", [])),
                                      Assign(Ref("registration"), Lit(None)))),)),
            ),
        ),),
    )


def _runtime_project(ws: Path, rm: RenderModel, r: SharedResource) -> None:
    d = rm.descriptor
    pkg = _pkg(d.palette.package, r)
    name = r.name
    lower = name.lower()
    ns = _ns(d, r)
    proj = ws / f"{pkg}.runtime"
    runtime_pkg = f"{pkg}.runtime"
    rdir = proj / "src" / runtime_pkg.replace(".", "/")
    iface = f"{name}Resource"
    impl = f"{name}ResourceImpl"
    factory = f"{name}ResourceFactory"

    ref_fields = [(fname, f) for fname, f in _flatten_fields(r.fields) if getattr(f, "resource_type", None)]

    _write(rdir / f"{iface}.java", _runtime_interface(
        r,
        ref_fields,
        iface=iface,
        runtime_pkg=runtime_pkg,
    ).render())

    _write(rdir / f"{impl}.java", _runtime_impl(
        r,
        ref_fields,
        name=name,
        iface=iface,
        impl=impl,
        runtime_pkg=runtime_pkg,
    ).render())

    _write(rdir / f"{factory}.java", _runtime_factory(
        name=name,
        ns=ns,
        iface=iface,
        impl=impl,
        factory=factory,
        runtime_pkg=runtime_pkg,
        ref_fields=ref_fields,
    ).render())

    _write(proj / "OSGI-INF" / f"{lower}factory.xml", f'''<?xml version="1.0" encoding="UTF-8"?>
<scr:component xmlns:scr="http://www.osgi.org/xmlns/scr/v1.1.0"
      name="bw.sharedresource.{lower}" configuration-policy="optional">
   <implementation class="{runtime_pkg}.{factory}"/>
   <service>
      <provide interface="com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory"/>
   </service>
   <property name="resource.type" type="String" value="{{{ns}}}{name}"/>
</scr:component>
''')

    _manifest(proj / "META-INF" / "MANIFEST.MF", [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Runtime",
        f"Bundle-SymbolicName: {pkg}.runtime",
        f"Bundle-Version: {qualified_version(d.palette.version)}",
        f"Bundle-Vendor: {d.palette.provider}",
        "Bundle-RequiredExecutionEnvironment: JavaSE-17",
        f"Service-Component: OSGI-INF/{lower}factory.xml",
        f"Export-Package: {runtime_pkg};version=\"{d.palette.version}\"",
        "Import-Package: com.tibco.bw.sharedresource.runtime;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.runtime.builder;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.runtime.configuration;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.runtime.exception;version=\"[6.0.0,7.0.0)\",",
        " org.osgi.framework;version=\"[1.8.0,2.0.0)\",",
        " org.osgi.service.component;version=\"[1.3.0,2.0.0)\"",
    ])
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               OSGI-INF/\\nsource.. = src/\\n")
