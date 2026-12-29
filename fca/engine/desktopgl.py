"""Desktop OpenGL for Qt programs: gl4es as one shared library, plus the GLEW and GLUT stand-ins."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).with_name("compat") / "desktopgl"
# imports of Qt libraries that must reach libctxhook instead of the system
REDIRECTS = {"libplugins_platforms_qtforandroid": ("eglMakeCurrent", "eglDestroyContext"),
             "libQt5Gui": ("glBindFramebuffer", "glGenFramebuffers", "glDeleteFramebuffers")}


def build(sysroot: Path, prefix: Path) -> None:
    """Link libgl4es.so and libctxhook.so in prefix/lib, where the gl4es-shared recipe left libGL.a."""
    target = f"--target=aarch64-linux-android28", f"--sysroot={sysroot}"
    libraries, objects = prefix / "lib", prefix / "desktopgl"
    objects.mkdir(exist_ok=True)
    shutil.copytree(HERE / "include", prefix / "include", dirs_exist_ok=True)
    for name in ("GLEW", "glut"):
        object_file = objects / f"{name}.o"
        subprocess.run(["clang", *target, "-O2", "-fPIC", f"-I{prefix / 'include'}", "-c", str(HERE / f"{name}.c"),
                        "-o", str(object_file)], check=True)
        subprocess.run(["llvm-ar", "rcs", str(libraries / f"lib{name}.a"), str(object_file)], check=True)
    unwind = sorted(sysroot.parent.glob("lib/clang/*/lib/linux/aarch64/libunwind.a"))[-1]
    subprocess.run(["clang++", *target, "-shared", "-Wl,-Bsymbolic", "-Wl,-soname,libgl4es.so",
                    "-o", str(libraries / "libgl4es.so"), "-Wl,--whole-archive", str(libraries / "libGL.a"),
                    str(libraries / "libGLEW.a"), "-Wl,--no-whole-archive", "--unwindlib=none", str(unwind),
                    "-lGLESv2", "-lEGL", "-llog", "-ldl", "-lm"], check=True)
    subprocess.run(["clang", *target, "-O2", "-fPIC", "-shared", str(HERE / "ctxhook.c"),
                    "-o", str(libraries / "libctxhook.so"), "-Wl,-soname,libctxhook.so", "--unwindlib=none",
                    str(unwind), f"-L{libraries}", "-lgl4es", "-lEGL", "-ldl"], check=True)


def redirect(library: Path, names: tuple[str, ...]) -> None:
    """Rename imports of a library (first letter to t) so that libctxhook answers them."""
    headers = subprocess.run(["llvm-readelf", "-S", "-W", str(library)], check=True, text=True,
                             capture_output=True).stdout.splitlines()
    fields = next(line for line in headers if " .dynstr " in line).split("]")[1].split()
    start, size = int(fields[3], 16), int(fields[4], 16)
    code = bytearray(library.read_bytes())
    for name in names:
        old = b"\0" + name.encode() + b"\0"
        if code[start - 1:start + size].count(old) != 1:
            raise ValueError(f"cannot redirect {name} in {library.name}")
        code[code.index(old, start - 1) + 1] = ord("t")
    library.write_bytes(code)
    subprocess.run(["patchelf", "--add-needed", "libctxhook.so", str(library)], check=True)


def font_table(source: Path) -> str:
    found = re.search(r"SDLTest_FontData\[\]\s*=\s*\{(.*?)\n\};", source.read_text(), re.S)
    if not found:
        raise ValueError(f"no bitmap font in {source}")
    values = re.findall(r"0x[0-9a-fA-F]{2}", re.sub(r"/\*.*?\*/", "", found[1], flags=re.S))
    return "static const unsigned char SDLTest_FontData[] = {" + ",".join(values) + "};\n"


def build_glut(sysroot: Path, prefix: Path, sdl: Path, gl: Path, glu: Path) -> Path:
    source = HERE / "sdl"
    libraries = prefix / "lib"
    libraries.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source / "GL", prefix / "include/GL", dirs_exist_ok=True)
    (prefix / "include/fca_font.h").write_text(font_table(sdl.parent / "src/src/test/SDL_test_font.c"))
    obj = prefix / "glut.o"
    subprocess.run(["clang", "--target=aarch64-linux-android28", f"--sysroot={sysroot}", "-O2", "-fPIC",
                    f"-I{prefix}/include", f"-I{sdl}/include/SDL2", f"-I{gl}/include", f"-I{glu}/include",
                    "-c", str(source / "glut.c"), "-o", str(obj)], check=True)
    subprocess.run(["llvm-ar", "rcs", str(libraries / "libfcaglut.a"), str(obj)], check=True)
    system = sysroot / "usr/lib/aarch64-linux-android/28"
    shared = " ".join(f'"{system / f"lib{name}.so"}"' for name in ("dl", "log", "m", "z"))
    for name in ("glut", "freeglut"):
        (libraries / f"lib{name}.a").write_text(f'INPUT(-lfcaglut -lGLU -lGL "{sdl}/lib/libSDL2.so" {shared})\n')
    return prefix
