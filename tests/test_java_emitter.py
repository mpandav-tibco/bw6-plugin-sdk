import unittest

from palettekit.java_emitter import (
    Access,
    AnonClass,
    ArrayInit,
    Assign,
    BinOp,
    Block,
    Call,
    CallStmt,
    Cast,
    Catch,
    Class,
    Comment,
    Decl,
    Field,
    For,
    ForC,
    If,
    Interface,
    JavaFile,
    Lit,
    Method,
    New,
    Not,
    Param,
    Raw,
    Ref,
    Return,
    Ternary,
    Try,
    While,
    java_string,
    render_statements,
)


class LiteralTest(unittest.TestCase):
    def test_string_literals_are_escaped(self):
        self.assertEqual(java_string('plain'), '"plain"')
        self.assertEqual(java_string('a"b'), '"a\\"b"')
        self.assertEqual(java_string("a\\b"), '"a\\\\b"')
        self.assertEqual(java_string("a\nb\tc\rd"), '"a\\nb\\tc\\rd"')
        self.assertEqual(java_string("\x00\x1f"), '"\\u0000\\u001f"')

    def test_lit_types(self):
        self.assertEqual(Lit("x").render(), '"x"')
        self.assertEqual(Lit(7).render(), "7")
        self.assertEqual(Lit(True).render(), "true")
        self.assertEqual(Lit(False).render(), "false")
        self.assertEqual(Lit(None).render(), "null")

    def test_array_initializer(self):
        self.assertEqual(ArrayInit((Lit("a"), Lit("b")), type="String").render(),
                         'new String[] {"a", "b"}')
        self.assertEqual(ArrayInit((Lit(1),)).render(), "{1}")


class ExpressionTest(unittest.TestCase):
    def test_access_and_call(self):
        call = Call(Ref("BWFieldFactory.getInstance()"), "createLabel",
                    [Ref("parent"), Lit("Hi"), Lit(True)])
        self.assertEqual(call.render(),
                         'BWFieldFactory.getInstance().createLabel(parent, "Hi", true)')
        self.assertEqual(Access(Ref("activity"), "setName").render(), "activity.setName")

    def test_cast_as_access_base_is_grouped(self):
        expr = Access(Cast("org.eclipse.swt.widgets.Text", Ref("control")), "getText")
        self.assertEqual(expr.render(), "((org.eclipse.swt.widgets.Text) control).getText")

    def test_new_with_generic_type(self):
        self.assertEqual(New("java.util.ArrayList<String>").render(),
                         "new java.util.ArrayList<String>()")
        self.assertEqual(New("StringBuilder", [Lit("x")]).render(), 'new StringBuilder("x")')

    def test_not_expression(self):
        self.assertEqual(Not(Ref("flag")).render(), "!flag")
        self.assertEqual(Not(BinOp(Ref("a"), "&&", Ref("b"))).render(), "!(a && b)")

    def test_anonymous_class_expression(self):
        anon = AnonClass("org.eclipse.swt.events.SelectionAdapter", members=(
            Method("void", "widgetSelected", body=(CallStmt(Call(None, "refresh", [])),),
                   modifiers=("public",), annotations=("Override",)),
        ))
        self.assertEqual(
            render_statements([CallStmt(Call(Ref("button"), "addSelectionListener", [anon]))], level=1),
            "\n".join([
                "    button.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() {",
                "        @Override",
                "        public void widgetSelected() {",
                "            refresh();",
                "        }",
                "    });",
            ]))

    def test_binop_and_ternary(self):
        cond = BinOp(Ref("a"), ">", Lit(0))
        self.assertEqual(cond.render(), "a > 0")
        self.assertEqual(Ternary(cond, Lit("yes"), Lit("no")).render(),
                         'a > 0 ? "yes" : "no"')
        self.assertEqual(Ternary(Ternary(Ref("a"), Ref("b"), Ref("c")), Ref("d"), Ref("e")).render(),
                         "(a ? b : c) ? d : e")


class StatementTest(unittest.TestCase):
    def test_nested_if_indentation(self):
        stmt = If(
            BinOp(Ref("x"), ">", Lit(0)),
            then=(CallStmt(Call(Ref("log"), "info", [Lit("positive")])),),
            else_=(Return(Lit(None)),),
        )
        self.assertEqual(render_statements([stmt], level=1), "\n".join([
            "    if (x > 0) {",
            '        log.info("positive");',
            "    } else {",
            "        return null;",
            "    }",
        ]))

    def test_else_if_chain(self):
        stmt = If(Ref("a"), then=(Raw("one();"),),
                  elifs=((Ref("b"), (Raw("two();"),)),),
                  else_=(Raw("three();"),))
        self.assertEqual(render_statements([stmt]), "\n".join([
            "if (a) {",
            "    one();",
            "} else if (b) {",
            "    two();",
            "} else {",
            "    three();",
            "}",
        ]))

    def test_for_and_try(self):
        loop = For(
            Decl("String", "part"),
            Ref("parts"),
            body=(CallStmt(Call(Ref("out"), "add", [Ref("part")])),),
        )
        self.assertEqual(render_statements([loop], level=1), "\n".join([
            "    for (String part : parts) {",
            "        out.add(part);",
            "    }",
        ]))

        attempt = Try(
            body=(CallStmt(Call(None, "work", [])),),
            catches=(Catch("Exception e", (CallStmt(Call(Ref("e"), "printStackTrace", [])),)),),
            finally_=(CallStmt(Call(Ref("cleanup"), "run", [])),),
        )
        self.assertEqual(render_statements([attempt]), "\n".join([
            "try {",
            "    work();",
            "} catch (Exception e) {",
            "    e.printStackTrace();",
            "} finally {",
            "    cleanup.run();",
            "}",
        ]))

    def test_decl_assign_and_comment(self):
        stmts = [
            Decl("int", "count", Lit(0)),
            Assign(Ref("count"), BinOp(Ref("count"), "+", Lit(1))),
            Comment("done"),
        ]
        self.assertEqual(render_statements(stmts, level=1), "\n".join([
            "    int count = 0;",
            "    count = count + 1;",
            "    // done",
        ]))

    def test_decl_without_initializer(self):
        self.assertEqual(render_statements([Decl("java.util.List<String>", "items")]),
                         "java.util.List<String> items;")

    def test_block_scope_and_while(self):
        stmts = [
            Block((Decl("boolean", "_v", Lit(True)),
                   While(Ref("_v"), body=(Assign(Ref("_v"), Lit(False)),)))),
            Block((Decl("boolean", "_v", Lit(False)),)),
        ]
        self.assertEqual(render_statements(stmts), "\n".join([
            "{",
            "    boolean _v = true;",
            "    while (_v) {",
            "        _v = false;",
            "    }",
            "}",
            "{",
            "    boolean _v = false;",
            "}",
        ]))

    def test_classic_for_loop(self):
        loop = ForC(Decl("int", "i", Lit(0)), BinOp(Ref("i"), "<", Ref("n")), "i++",
                    body=(CallStmt(Call(Ref("out"), "add", [Ref("i")])),))
        self.assertEqual(render_statements([loop], level=1), "\n".join([
            "    for (int i = 0; i < n; i++) {",
            "        out.add(i);",
            "    }",
        ]))

    def test_final_decl(self):
        self.assertEqual(
            render_statements([Decl("Text", "t", Cast("Text", Ref("c")), final=True)], level=1),
            "    final Text t = (Text) c;")

    def test_raw_block_keeps_relative_indentation(self):
        raw = Raw("int a = 1;\n    int b = 2;")
        self.assertEqual(render_statements([raw], level=1),
                         "    int a = 1;\n        int b = 2;")

    def test_raw_can_skip_indentation(self):
        raw = Raw("    already();", indent=False)
        self.assertEqual(render_statements([raw], level=2), "    already();")


class MemberTest(unittest.TestCase):
    def test_field_rendering(self):
        f = Field("QName", "TYPE", init=New("QName", [Lit("ns"), Lit("Local")]),
                  modifiers=("protected", "static", "final"))
        self.assertEqual(render_statements([], level=0), "")
        decl = Class("Holder", members=(f,))
        text = JavaFile(package="com.example", types=(decl,)).render()
        self.assertIn("    protected static final QName TYPE = new QName(\"ns\", \"Local\");", text)

    def test_interface_method_has_no_body(self):
        decl = Interface("Greeter", members=(
            Method("String", "greet", params=(Param("String", "name"),)),
        ))
        self.assertEqual("\n".join(decl.render_lines(_ctx(), 0)), "\n".join([
            "public interface Greeter {",
            "    String greet(String name);",
            "}",
        ]))

    def test_method_with_annotation_and_body(self):
        method = Method("void", "run", body=(Return(),), modifiers=("public",),
                        annotations=("Override",))
        self.assertEqual("\n".join(method.render_lines(_ctx(), 1)), "\n".join([
            "    @Override",
            "    public void run() {",
            "        return;",
            "    }",
        ]))

    def test_method_throws_clause(self):
        method = Method("void", "start", params=(Param("Context", "context"),),
                        body=(), modifiers=("public",), throws=("Exception",))
        self.assertEqual("\n".join(method.render_lines(_ctx(), 1)), "\n".join([
            "    public void start(Context context) throws Exception {",
            "    }",
        ]))

    def test_constructor_has_no_return_type(self):
        ctor = Method(None, "Widget", params=(Param("String", "name"),),
                      body=(Assign(Ref("this.name"), Ref("name")),), modifiers=("public",))
        self.assertEqual("\n".join(ctor.render_lines(_ctx(), 1)), "\n".join([
            "    public Widget(String name) {",
            "        this.name = name;",
            "    }",
        ]))


def _ctx():
    from palettekit.java_emitter import _Ctx
    return _Ctx()


class JavaFileTest(unittest.TestCase):
    def test_package_imports_and_type(self):
        source = JavaFile(
            package="com.example",
            types=(
                Class("Demo", members=(
                    Field("java.util.List<String>", "items",
                          init=New("java.util.ArrayList<String>")),
                    Method("java.util.Map<String, java.util.List<String>>", "load",
                           params=(Param("java.util.List<String>", "names"),),
                           body=(
                               Decl("java.util.List<String>", "out",
                                    New("java.util.ArrayList<String>")),
                               Return(Ref("out")),
                           )),
                )),
            ),
        ).render()
        self.assertIn("package com.example;", source)
        self.assertIn("import java.util.ArrayList;", source)
        self.assertIn("import java.util.List;", source)
        self.assertIn("import java.util.Map;", source)
        self.assertNotIn("import java.lang.String;", source)
        self.assertIn("List<String> items = new ArrayList<String>();", source)
        self.assertIn("Map<String, List<String>> load(List<String> names) {", source)
        self.assertTrue(source.endswith("\n"))

    def test_ambiguous_simple_names_stay_qualified(self):
        source = JavaFile(
            package="com.example",
            types=(Class("Demo", members=(Field("Object", "a", init=New("com.a.Widget")),
                                          Field("Object", "b", init=New("com.b.Widget")))),),
        ).render()
        self.assertNotIn("import com.a.Widget;", source)
        self.assertNotIn("import com.b.Widget;", source)
        self.assertIn("new com.a.Widget()", source)
        self.assertIn("new com.b.Widget()", source)

    def test_explicit_imports_and_wildcards(self):
        source = JavaFile(
            package="com.example",
            imports=("java.util.List", "org.eclipse.jface.viewers.*"),
            types=(Class("Demo", members=(Field("List<String>", "items"),)),),
        ).render()
        self.assertIn("import java.util.List;", source)
        self.assertIn("import org.eclipse.jface.viewers.*;", source)
        self.assertIn("List<String> items;", source)

    def test_auto_imports_can_be_disabled(self):
        source = JavaFile(
            package="com.example",
            auto_imports=False,
            imports=("java.util.List",),
            types=(Class("Demo", members=(Field("java.util.List<String>", "items"),
                                          Field("java.time.Instant", "stamp"))),),
        ).render()
        self.assertIn("import java.util.List;", source)
        # explicit imports still allow the short name ...
        self.assertIn("List<String> items;", source)
        # ... but nothing is imported automatically
        self.assertNotIn("import java.time.Instant;", source)
        self.assertIn("java.time.Instant stamp;", source)

    def test_no_package_no_imports(self):
        source = JavaFile(types=(Class("Bare", members=(Field("int", "x"),)),)).render()
        self.assertEqual(source, "public class Bare {\n    int x;\n}\n")

    def test_header_is_emitted_first(self):
        source = JavaFile(header="// generated", package="com.example").render()
        self.assertEqual(source, "// generated\n\npackage com.example;\n")


if __name__ == "__main__":
    unittest.main()
