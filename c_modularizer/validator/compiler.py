from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Tuple


class Compiler:
    def compile(self, project_dir: Path) -> Tuple[bool, str, str]:
        root_c = [str(p.name) for p in project_dir.glob("*.c")]
        module_c = [str(p.relative_to(project_dir)) for p in project_dir.glob("*/*.c")]
        cmd = ["gcc", "-Wall", "-Werror", *root_c, *module_c, "-o", "app.out"]

        proc = subprocess.run(
            cmd,
            cwd=project_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        output = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        return proc.returncode == 0, " ".join(cmd), output.strip()
