from __future__ import annotations

from typing import List

from parser.ast_parser import ParsedUnit


class TypeExtractor:
    def build_shared_types_header(self, parsed: ParsedUnit) -> str:
        chunks: List[str] = []
        chunks.extend(parsed.macros)
        chunks.extend([self._ensure_semicolon(t) for t in parsed.typedefs])

        typedef_blob = "\n".join(parsed.typedefs)
        for struct_def in parsed.structs:
            if struct_def and struct_def not in typedef_blob:
                chunks.append(self._ensure_semicolon(struct_def))

        chunks.extend([self._ensure_semicolon(e) for e in parsed.enums])

        body = "\n\n".join([c.strip() for c in chunks if c.strip()])
        return (
            "#ifndef SHARED_TYPES_H\n"
            "#define SHARED_TYPES_H\n\n"
            f"{body}\n\n"
            "#endif\n"
        )

    def _ensure_semicolon(self, code: str) -> str:
        text = code.strip()
        if not text:
            return text
        if text.endswith(";") or text.startswith("#"):
            return text
        return text + ";"
