from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path
from typing import Dict, List

from parser.ast_parser import ParsedUnit
from refactor.header_builder import HeaderBuilder
from refactor.type_extractor import TypeExtractor


class ProjectBuilder:
    def __init__(self) -> None:
        self.header_builder = HeaderBuilder()
        self.type_extractor = TypeExtractor()

    def build(self, parsed: ParsedUnit, grouping: Dict[str, List[str]], project_name: str = "modular_c_project") -> Path:
        root = Path(tempfile.mkdtemp(prefix="cmod_")) / project_name
        root.mkdir(parents=True, exist_ok=True)

        (root / "shared_types.h").write_text(self.type_extractor.build_shared_types_header(parsed), encoding="utf-8")

        if parsed.globals:
            (root / "globals.h").write_text(self.header_builder.build_globals_header(parsed.globals), encoding="utf-8")
            (root / "globals.c").write_text(self.header_builder.build_globals_c(parsed.globals), encoding="utf-8")
        else:
            (root / "globals.h").write_text("#ifndef GLOBALS_H\n#define GLOBALS_H\n#endif\n", encoding="utf-8")
            (root / "globals.c").write_text('#include "globals.h"\n', encoding="utf-8")

        for module_name, fn_names in grouping.items():
            module_fns = [parsed.functions[n] for n in fn_names if n in parsed.functions and n != "main"]
            if not module_fns:
                continue
            module_dir = root / module_name
            module_dir.mkdir(parents=True, exist_ok=True)

            header = self.header_builder.build_module_header(module_name, module_fns, include_globals=bool(parsed.globals))
            (module_dir / f"{module_name}.h").write_text(header, encoding="utf-8")

            c_content = [f'#include "{module_name}.h"', ""]
            c_content.extend([fn.code.rstrip() + "\n" for fn in module_fns])
            (module_dir / f"{module_name}.c").write_text("\n".join(c_content), encoding="utf-8")

        main_code = self._build_main_c(parsed, grouping)
        (root / "main.c").write_text(main_code, encoding="utf-8")
        return root

    def zip_project(self, project_dir: Path) -> Path:
        zip_path = project_dir.parent / f"{project_dir.name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for path in project_dir.rglob("*"):
                if path.is_file():
                    zf.write(path, path.relative_to(project_dir))
        return zip_path

    def _build_main_c(self, parsed: ParsedUnit, grouping: Dict[str, List[str]]) -> str:
        lines: List[str] = []
        includes = list(parsed.includes)
        includes.append('#include "shared_types.h"')
        includes.append('#include "globals.h"')
        for module_name in grouping.keys():
            includes.append(f'#include "{module_name}/{module_name}.h"')

        lines.extend(list(dict.fromkeys(includes)))
        lines.append("")

        main_fn = parsed.functions.get("main")
        if main_fn:
            lines.append(main_fn.code.rstrip())
        else:
            lines.append("int main(void) { return 0; }")

        lines.append("")
        return "\n".join(lines)
