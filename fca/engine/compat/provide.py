import glob
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def compile_library(compiler, prefix, name, units, flags=()):
    objects = []
    for unit in units:
        target = Path.cwd() / f"fca-{Path(unit).stem}.o"
        subprocess.run([*compiler.split(), "-O2", "-fPIC", *flags, "-c", str(unit), "-o", str(target)], check=True)
        objects.append(str(target))
    (prefix / "lib").mkdir(parents=True, exist_ok=True)
    subprocess.run(["llvm-ar", "rcs", str(prefix / "lib" / f"lib{name}.a"), *objects], check=True)


def pkg_config(prefix, name, libraries, version):
    folder = prefix / "lib/pkgconfig"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.pc").write_text(f"Name: {name}\nDescription: {name}\nVersion: {version}\n"
                                       f"Cflags: -I{prefix}/include\nLibs: -L{prefix}/lib {libraries}\n")


def headers(prefix, patterns, *folders):
    for folder in folders:
        destination = prefix / "include" / folder
        destination.mkdir(parents=True, exist_ok=True)
        for pattern in patterns:
            for header in glob.glob(pattern):
                shutil.copy2(header, destination)


def stb(prefix, compiler):
    headers(prefix, ("*.h", "stb_vorbis.c"), ".", "stb")


def sqlite3(prefix, compiler):
    compile_library(compiler, prefix, "sqlite3", ["sqlite3.c"])
    headers(prefix, ("sqlite3*.h",), ".")
    pkg_config(prefix, "sqlite3", "-lsqlite3", "3.50.4")


def sdl2_gfx(prefix, compiler):
    sdl = next(Path.cwd().parents[1].glob("sdl2-release-*/prefix"))
    compile_library(compiler, prefix, "SDL2_gfx", sorted(Path.cwd().glob("*.c")),
                    (f"-I{sdl}/include/SDL2", "-I."))
    headers(prefix, ("SDL2_*.h",), ".", "SDL2")
    pkg_config(prefix, "SDL2_gfx", "-lSDL2_gfx", "1.0.4")


def glfw(prefix, compiler):
    sdl = next(Path.cwd().parents[1].glob("sdl2-release-*/prefix"))
    shutil.copytree("include/GLFW", prefix / "include/GLFW", dirs_exist_ok=True)
    compile_library(compiler, prefix, "glfw3", [HERE / "glfw/glfw.c"],
                    (f"-I{prefix}/include", f"-I{sdl}/include/SDL2"))
    shutil.copy2(prefix / "lib/libglfw3.a", prefix / "lib/libglfw.a")
    config = prefix / "lib/cmake/glfw3"
    config.mkdir(parents=True, exist_ok=True)
    (config / "glfw3Config.cmake").write_text(
        "if(NOT TARGET glfw)\n"
        "  add_library(glfw INTERFACE IMPORTED GLOBAL)\n"
        "  set_target_properties(glfw PROPERTIES\n"
        f'    INTERFACE_INCLUDE_DIRECTORIES "{prefix}/include"\n'
        f'    INTERFACE_LINK_LIBRARIES "{prefix}/lib/libglfw3.a;{sdl}/lib/libSDL2.so;GL;log"\n'
        '    INTERFACE_LINK_OPTIONS "-Wl,--wrap=glViewport")\n'
        "endif()\n"
        "set(GLFW3_LIBRARY glfw)\nset(GLFW_LIBRARIES glfw)\n"
        f'set(GLFW3_INCLUDE_DIR "{prefix}/include")\nset(GLFW_INCLUDE_DIRS "{prefix}/include")\n')
    (config / "glfw3ConfigVersion.cmake").write_text(
        "set(PACKAGE_VERSION 3.4)\nset(PACKAGE_VERSION_COMPATIBLE TRUE)\n")
    pkg_config(prefix, "glfw3", f"-lglfw3 -L{sdl}/lib -lSDL2 -lGL -llog -Wl,--wrap=glViewport", "3.4")


def gles(prefix, compiler):
    shutil.copytree(HERE / "gles/include", prefix / "include", dirs_exist_ok=True)
    flags = (f"-I{prefix}/include",)
    compile_library(compiler, prefix, "fcagles", [HERE / "gles/gles.c"], flags)
    compile_library(compiler, prefix, "fcaglew", [HERE / "gles/glew.c"], flags)
    for name in ("GL", "OpenGL", "opengl32"):
        (prefix / "lib" / f"lib{name}.a").write_text("INPUT(-lfcagles -lGLESv3 -lEGL)\n")
    for name in ("GLEW", "glew32"):
        (prefix / "lib" / f"lib{name}.a").write_text("INPUT(-lfcaglew -lfcagles -lGLESv3)\n")
    pkg_config(prefix, "gl", "-lGL", "3.3")
    pkg_config(prefix, "glew", "-lGLEW", "2.2.0")


def glew(prefix, compiler):
    gl4es = next(Path.cwd().parents[1].glob("opengl-*/prefix"))
    (prefix / "include/GL").mkdir(parents=True, exist_ok=True)
    (prefix / "include/GL/glew.h").write_text(
        "#pragma once\n#ifndef GL_GLEXT_PROTOTYPES\n#define GL_GLEXT_PROTOTYPES\n#endif\n#include <GL/gl.h>\n"
        "#include <GL/glext.h>\n#define GLEW_OK 0\n"
        + "#define GLEW_VERSION 1\n"
        + "".join(f"#define GLEW_VERSION_{name} {int(name <= '2_1')}\n"
                  for name in ("1_1", "1_2", "1_3", "1_4", "1_5", "2_0", "2_1", "3_0", "3_1", "3_2", "3_3"))
        + "#ifdef __cplusplus\nextern \"C\" {\n#endif\n"
        "extern unsigned char glewExperimental;\nunsigned int glewInit(void);\n"
        "const unsigned char *glewGetErrorString(unsigned int);\nconst unsigned char *glewGetString(unsigned int);\n"
        "#ifdef __cplusplus\n}\n#endif\n")
    compile_library(compiler, prefix, "GLEW", [HERE / "gles/glew.c"], (f"-I{prefix}/include", f"-I{gl4es}/include"))
    shutil.copy2(prefix / "lib/libGLEW.a", prefix / "lib/libglew32.a")
    pkg_config(prefix, "glew", "-lGLEW -lGL", "2.2.0")


if __name__ == "__main__":
    kind, destination, cc = sys.argv[1:]
    {"stb": stb, "sqlite3": sqlite3, "sdl2_gfx": sdl2_gfx, "glfw": glfw, "gles": gles, "glew": glew}[kind](
        Path(destination), cc)
