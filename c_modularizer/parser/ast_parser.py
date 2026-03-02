from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class FunctionDef:
    name: str
    signature: str
    code: str
    start_offset: int
    end_offset: int
    calls: Set[str] = field(default_factory=set)


@dataclass
class GlobalVar:
    name: str
    declaration: str


@dataclass
class ParsedUnit:
    source_code: str
    includes: List[str]
    macros: List[str]
    typedefs: List[str]
    structs: List[str]
    enums: List[str]
    globals: List[GlobalVar]
    functions: Dict[str, FunctionDef]


class ASTParser:
    def parse(self, source_code: str) -> ParsedUnit:
        parsed = self._parse_with_clang(source_code)
        if parsed is not None:
            return parsed
        return self._parse_with_pycparser(source_code)

    def _parse_with_clang(self, source_code: str) -> Optional[ParsedUnit]:
        try:
            from clang import cindex
            from clang.cindex import CursorKind, TranslationUnit
        except Exception:
            return None

        try:
            native_dir = Path(cindex.__file__).resolve().parent / "native"
            lib_path = native_dir / "libclang.so"
            if lib_path.exists():
                cindex.Config.set_library_file(str(lib_path))
        except Exception:
            pass

        with tempfile.NamedTemporaryFile(suffix=".c", mode="w", delete=False, encoding="utf-8") as tmp:
            tmp.write(source_code)
            file_path = Path(tmp.name)

        try:
            index = cindex.Index.create()
            tu = index.parse(
                str(file_path),
                args=["-x", "c", "-std=c11"],
                options=TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD,
            )

            includes = self._extract_includes(source_code)
            macros: List[str] = []
            typedefs: List[str] = []
            structs: List[str] = []
            enums: List[str] = []
            globals_list: List[GlobalVar] = []
            functions: Dict[str, FunctionDef] = {}

            for node in tu.cursor.get_children():
                if not node.location.file or Path(node.location.file.name) != file_path:
                    continue

                start = node.extent.start.offset
                end = node.extent.end.offset
                snippet = source_code[start:end].strip()

                if node.kind == CursorKind.MACRO_DEFINITION:
                    macro_line = source_code[start:end].strip()
                    if macro_line.startswith("#define"):
                        macros.append(macro_line)
                    continue

                if node.kind == CursorKind.TYPEDEF_DECL and snippet:
                    typedef_code = snippet if snippet.endswith(";") else snippet + ";"
                    typedefs.append(typedef_code)
                    continue

                if node.kind == CursorKind.STRUCT_DECL and node.is_definition() and snippet:
                    structs.append(snippet)
                    continue

                if node.kind == CursorKind.ENUM_DECL and node.is_definition() and snippet:
                    enums.append(snippet)
                    continue

                if node.kind == CursorKind.VAR_DECL and node.semantic_parent == tu.cursor and snippet:
                    decl = snippet if snippet.endswith(";") else snippet + ";"
                    globals_list.append(GlobalVar(name=node.spelling, declaration=decl))
                    continue

                if node.kind == CursorKind.FUNCTION_DECL and node.is_definition():
                    code = source_code[start:end]
                    signature = self._extract_signature(code)
                    functions[node.spelling] = FunctionDef(
                        name=node.spelling,
                        signature=signature,
                        code=code,
                        start_offset=start,
                        end_offset=end,
                        calls=self._collect_calls(node),
                    )

            fn_names = set(functions.keys())
            for fn in functions.values():
                fn.calls = {c for c in fn.calls if c in fn_names and c != fn.name}

            return ParsedUnit(
                source_code=source_code,
                includes=includes,
                macros=self._dedupe(macros),
                typedefs=self._dedupe(typedefs),
                structs=self._dedupe(structs),
                enums=self._dedupe(enums),
                globals=self._dedupe_globals(globals_list),
                functions=functions,
            )
        except Exception:
            return None
        finally:
            file_path.unlink(missing_ok=True)

    def _parse_with_pycparser(self, source_code: str) -> ParsedUnit:
        from pycparser import c_ast, c_generator, c_parser

        generator = c_generator.CGenerator()
        parser = c_parser.CParser()
        stripped = self._remove_preprocessor_lines(source_code)
        ast = parser.parse(stripped)

        includes = self._extract_includes(source_code)
        macros = [line.strip() for line in source_code.splitlines() if line.strip().startswith("#define")]

        typedefs: List[str] = []
        structs: List[str] = []
        enums: List[str] = []
        globals_list: List[GlobalVar] = []
        functions: Dict[str, FunctionDef] = {}

        for ext in ast.ext:
            if isinstance(ext, c_ast.Typedef):
                typedefs.append(generator.visit(ext) + ";")
            elif isinstance(ext, c_ast.Decl) and not isinstance(ext.type, c_ast.FuncDecl):
                globals_list.append(GlobalVar(name=ext.name, declaration=generator.visit(ext) + ";"))
            elif isinstance(ext, c_ast.FuncDef):
                fn_code = generator.visit(ext)
                fn_name = ext.decl.name
                functions[fn_name] = FunctionDef(
                    name=fn_name,
                    signature=self._extract_signature(fn_code),
                    code=fn_code,
                    start_offset=0,
                    end_offset=len(fn_code),
                    calls=self._collect_calls_pycparser(ext),
                )

        return ParsedUnit(
            source_code=source_code,
            includes=includes,
            macros=self._dedupe(macros),
            typedefs=self._dedupe(typedefs),
            structs=self._dedupe(structs),
            enums=self._dedupe(enums),
            globals=self._dedupe_globals(globals_list),
            functions=functions,
        )

    def _collect_calls(self, node) -> Set[str]:
        from clang.cindex import CursorKind

        calls: Set[str] = set()
        for child in node.walk_preorder():
            if child.kind == CursorKind.CALL_EXPR and child.spelling:
                calls.add(child.spelling)
        return calls

    def _collect_calls_pycparser(self, node) -> Set[str]:
        from pycparser import c_ast

        calls: Set[str] = set()

        class Visitor(c_ast.NodeVisitor):
            def visit_FuncCall(self, call_node):
                if isinstance(call_node.name, c_ast.ID):
                    calls.add(call_node.name.name)

        Visitor().visit(node)
        return calls

    def _extract_signature(self, fn_code: str) -> str:
        return " ".join(fn_code.split("{", 1)[0].replace("\n", " ").split())

    def _extract_includes(self, source_code: str) -> List[str]:
        return [line.strip() for line in source_code.splitlines() if line.strip().startswith("#include")]

    def _remove_preprocessor_lines(self, source_code: str) -> str:
        return "\n".join([line for line in source_code.splitlines() if not line.strip().startswith("#")])

    def _dedupe(self, items: List[str]) -> List[str]:
        return list(dict.fromkeys([item.strip() for item in items if item and item.strip()]))

    def _dedupe_globals(self, globals_list: List[GlobalVar]) -> List[GlobalVar]:
        seen: Set[Tuple[str, str]] = set()
        out: List[GlobalVar] = []
        for g in globals_list:
            key = (g.name, g.declaration.strip())
            if key not in seen:
                seen.add(key)
                out.append(g)
        return out
