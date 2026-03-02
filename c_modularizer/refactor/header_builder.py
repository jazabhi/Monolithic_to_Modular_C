from __future__ import annotations

from typing import Iterable, List

from parser.ast_parser import FunctionDef, GlobalVar


class HeaderBuilder:
    def build_module_header(
        self,
        module_name: str,
        functions: Iterable[FunctionDef],
        include_globals: bool,
    ) -> str:
        guard = f"{module_name.upper()}_H".replace("-", "_")
        includes = ["#include \"../shared_types.h\""]
        if include_globals:
            includes.append("#include \"../globals.h\"")

        proto_lines = [f"{fn.signature};" for fn in functions]
        include_block = "\n".join(includes)
        proto_block = "\n".join(proto_lines)
        return (
            f"#ifndef {guard}\n"
            f"#define {guard}\n\n"
            f"{include_block}\n\n"
            f"{proto_block}\n\n"
            "#endif\n"
        )

    def build_globals_header(self, globals_list: List[GlobalVar]) -> str:
        declarations = [f"extern {self._strip_initializer(g.declaration)}" for g in globals_list]
        decl_block = "\n".join(declarations)
        return (
            "#ifndef GLOBALS_H\n"
            "#define GLOBALS_H\n\n"
            "#include \"shared_types.h\"\n\n"
            f"{decl_block}\n\n"
            "#endif\n"
        )

    def build_globals_c(self, globals_list: List[GlobalVar]) -> str:
        definitions = [g.declaration.strip() if g.declaration.strip().endswith(";") else g.declaration.strip() + ";" for g in globals_list]
        return '#include "globals.h"\n\n' + "\n".join(definitions) + "\n"

    def _strip_initializer(self, declaration: str) -> str:
        decl = declaration.strip().rstrip(";")
        if "=" in decl:
            left = decl.split("=", 1)[0].strip()
            return f"{left};"
        return decl + ";"
