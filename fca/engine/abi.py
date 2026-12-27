from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from fca.engine import ndk

TOOLCHAIN = Path(__file__).with_name("compat") / "fca_android.toolchain.cmake"


@dataclass(frozen=True)
class Abi:
    name: str
    triple: str
    clang: str
    arch: str

    def target(self, api: int = 24) -> str:
        return f"--target={self.clang}{api}"


ARM64 = Abi("arm64-v8a", "aarch64-linux-android", "aarch64-linux-android", "aarch64")
ARM32 = Abi("armeabi-v7a", "arm-linux-androideabi", "armv7a-linux-androideabi", "arm")
TARGETS = {"android-arm64": ARM64, "android-arm32": ARM32}


def _run(command: list, log: Path) -> None:
    with log.open("a") as stream:
        if subprocess.run([str(part) for part in command], stdout=stream, stderr=subprocess.STDOUT).returncode:
            raise ValueError(f"{Path(command[0]).name} failed, see {log}")


def prepare_arm32(deps: Path | None = None, api: int = 24) -> dict:
    """Downloads the 32-bit NDK libraries and builds SDL2 and SDL2_gfx for them, once."""
    deps = Path(deps or os.environ.get("FCA_DEPS", Path.home() / "fca-deps"))
    sysroot = Path(os.environ.get("NDK_SYSROOT", deps / "ndk/sysroot"))
    ndk.ensure_abi(sysroot, api, ARM32)
    root = deps / "build/armeabi-v7a"
    sdl_source = deps / "export/third_party/SDL2"
    gfx_source = deps / "export/third_party/SDL2_gfx"
    sdl = root / "sdl-build"
    paths = {"SDL_LIB": sdl / "libSDL2.so", "SDL_INC": sdl / "include/SDL2",
             "GFX_LIB": root / "gfx-build/libSDL2_gfx.a", "GFX_INC": gfx_source, "NDK_SYSROOT": sysroot}
    root.mkdir(parents=True, exist_ok=True)
    log = root / "build.log"
    if not paths["SDL_LIB"].is_file():
        toolchain = root / "android.toolchain.cmake"
        toolchain.write_text(
            f'set(FCA_API {api})\nset(FCA_SYSROOT "{sysroot}")\nset(FCA_LIBRARIES "{root}")\nset(FCA_PREFIXES "")\n'
            f'set(FCA_ABI {ARM32.name})\nset(FCA_TRIPLE {ARM32.triple})\nset(FCA_CLANG {ARM32.clang})\n'
            f'set(FCA_ARCH {ARM32.arch})\ninclude("{TOOLCHAIN}")\n')
        _run(["cmake", "-S", sdl_source, "-B", sdl, "-G", "Ninja", f"-DCMAKE_TOOLCHAIN_FILE={toolchain}",
              f"-DANDROID_NDK={sysroot.parent}", "-DCMAKE_BUILD_TYPE=Release", "-DSDL_STATIC=OFF", "-DSDL_TEST=OFF"], log)
        _run(["cmake", "--build", sdl, "-j", "3"], log)
    if not paths["GFX_LIB"].is_file():
        objects = []
        (root / "gfx-build").mkdir(exist_ok=True)
        for source in sorted(gfx_source.glob("SDL2_*.c")):
            objects.append(root / "gfx-build" / f"{source.name}.o")
            _run(["clang", ARM32.target(api), f"--sysroot={sysroot}", "-fPIC", "-O2", f"-I{paths['SDL_INC']}",
                  f"-I{sdl / 'include-config-release/SDL2'}", "-c", source, "-o", objects[-1]], log)
        if not objects or not shutil.which("llvm-ar"):
            raise ValueError(f"cannot build SDL2_gfx from {gfx_source}")
        _run(["llvm-ar", "rcs", paths["GFX_LIB"], *objects], log)
    return paths
