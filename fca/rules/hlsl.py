"""HLSL to GLSL ES through SPIR-V: a real compiler front end, so it takes whole shaders and reports real errors."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

STAGES = ("vert", "frag", "comp", "geom", "tesc", "tese")
VERSIONS = (100, 300, 310, 320)


def _run(command: list) -> str:
    if not shutil.which(str(command[0])):
        raise ValueError(f"missing {command[0]}: pkg install glslang spirv-cross")
    result = subprocess.run([str(part) for part in command], capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise ValueError(f"{command[0]} failed:\n{(result.stdout + result.stderr).strip()[:4000]}")
    return result.stdout


def translate(source: Path, stage: str, entry: str, *, version: int = 300, include_dirs=(), defines=()) -> str:
    source = Path(source).resolve()
    if stage not in STAGES or version not in VERSIONS:
        raise ValueError(f"stage must be one of {STAGES} and version one of {VERSIONS}")
    if not source.is_file():
        raise ValueError(f"no such shader: {source}")
    with tempfile.TemporaryDirectory(prefix="fca-hlsl-") as temp:
        binary = Path(temp) / "shader.spv"
        _run(["glslang", "-D", "-V", "--auto-map-locations", "--auto-map-bindings", "-S", stage, "-e", entry,
              *(f"-D{item}" for item in defines), *(f"-I{path}" for path in include_dirs), source, "-o", binary])
        # Direct3D depth goes from 0 to 1 and OpenGL from -1 to 1
        fixup = ["--fixup-clipspace"] if stage in ("vert", "geom", "tese") else []
        return _run(["spirv-cross", binary, "--es", "--version", version, *fixup])
