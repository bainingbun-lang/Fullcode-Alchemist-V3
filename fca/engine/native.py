from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from fca.engine import depends, desktopgl, ndk, qt, qtapk, recipes, sdlapk
from fca.engine.abi import ARM64
from fca.engine.toolchain import parse_diagnostics, parse_link

# Qt 6.12 does not run below Android 9
API = 28
COMPAT = Path(__file__).with_name("compat")
TOOLCHAIN = COMPAT / "fca_android.toolchain.cmake"
_TESTS_ON = re.compile(r"^((?:\w+_)?(?:UNIT_TESTS|BUILD_TESTS|BUILD_TESTING)|\w*(?:ASAN|UBSAN|TSAN|SANITIZERS?)|"
                       r"\w*(?:WERROR|WARNINGS_AS_ERRORS)):BOOL=ON$", re.M)
_HOST_INCLUDE = re.compile(rb'^([ \t]*#[ \t]*include[ \t]*)"/usr/include/([^"]+)"', re.M)
_C_FAMILY = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp"}
_QT_COMPONENT = re.compile(r'Failed to find required Qt component\s+"(\w+)"')
_NOT_STATIC = re.compile(r"\[([\w.+-]+)\] resolved lib missing")
_NESTED_FAILURE = re.compile(r"Command failed.*?/_deps/([\w.+-]+)/work/", re.S)
# what FCA knows about libraries whose Android build the project does not describe
KNOWN = {
    "wxwidgets": {
        # base only, with the system zlib; wx's Android overrides assume 32 bits and no locale
        "settings": {"wxUSE_GUI": "OFF", "wxUSE_ZLIB": "sys"},
        "patches": (
            ("include/wx/android/config_android.h", "#if !defined(__WXQT__)",
             "#if !defined(__WXQT__) && !defined(__LP64__)"),
            ("include/wx/android/chkconf.h", "#ifndef __WXQT__",
             "#if !defined(__WXQT__) && !defined(__LP64__)"),
        ),
    },
}


def bionic_libraries(directory: Path, sysroot: Path) -> Path:
    # names projects written for Linux link: bionic keeps pthread and rt in libc, the NDK hides the other two, X11 has only inline stubs
    directory.mkdir(parents=True, exist_ok=True)
    # Termux clang answers -static-libstdc++ with a static c++_shared, which only exists as this
    (directory / "libc++_shared.a").write_text("INPUT(-lc++_static -lc++abi)\n")
    for name in ("pthread", "rt", "X11"):
        archive = directory / f"lib{name}.a"
        if not archive.is_file():
            subprocess.run(["llvm-ar", "rc", str(archive)], check=True)
    for found in (sysroot / "usr/lib/aarch64-linux-android/libc++_shared.so",
                  *sorted(sysroot.parent.glob("lib/clang/*/lib/linux/aarch64/libatomic.a"))[-1:]):
        link = directory / found.name
        if found.is_file() and not link.exists():
            link.symlink_to(found)
    return directory


def stub_qt_component(root: Path, component: str, version: str) -> Path:
    name = f"Qt6{component}"
    directory = root / "stubs" / name
    directory.mkdir(parents=True, exist_ok=True)
    headers = COMPAT / "qt_absent" / component
    usage = (f"  set_target_properties(Qt6::{component} PROPERTIES INTERFACE_INCLUDE_DIRECTORIES \"{headers}\")\n"
             if headers.is_dir() else "")
    (directory / f"{name}Config.cmake").write_text(
        f"set({name}_FOUND TRUE)\n"
        f"if(NOT TARGET Qt6::{component})\n"
        f"  add_library(Qt6::{component} INTERFACE IMPORTED GLOBAL)\n"
        f"{usage}"
        f"  add_library(Qt::{component} ALIAS Qt6::{component})\n"
        "endif()\n")
    (directory / f"{name}ConfigVersion.cmake").write_text(
        f"set(PACKAGE_VERSION {version})\nset(PACKAGE_VERSION_COMPATIBLE TRUE)\n")
    return directory


def prepare_source(source: Path, output: Path) -> tuple[Path, list[str]]:
    target = output / "source"
    if not target.exists():
        partial = output / "source.partial"
        shutil.rmtree(partial, ignore_errors=True)
        shutil.copytree(source, partial, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        partial.rename(target)
    # a project kept in a subfolder of its repository reaches its neighbours as ../name
    recipe = source / "CMakeLists.txt"
    for name in set(re.findall(r"\.\./([\w-][\w.-]*)", recipe.read_text(errors="replace") if recipe.is_file() else "")):
        neighbour, copy = source.parent / name, output / name
        if neighbour.is_dir() and not copy.exists() and not output.resolve().is_relative_to(neighbour.resolve()):
            shutil.copytree(neighbour, copy, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    changed = []
    for path in sorted(target.rglob("*")):
        if path.suffix.lower() in _C_FAMILY and path.is_file() and not path.is_symlink():
            data = path.read_bytes()
            fixed = _HOST_INCLUDE.sub(rb"\1<\2>", data)
            if fixed != data:
                path.write_bytes(fixed)
                changed.append(f"host-include:{path.relative_to(target).as_posix()}")
    # bionic's <stdlib.h> takes malloc from <malloc.h>, which a project's stand-in of that name would hide
    for path in sorted(target.rglob("malloc.h")):
        if path.is_symlink() or not path.is_file():
            continue
        data = path.read_bytes()
        if b"<stdlib.h>" in data and b"include_next" not in data:
            path.write_bytes(b"#ifdef __ANDROID__\n#include_next <malloc.h>\n#endif\n" + data)
            changed.append(f"malloc-shim:{path.relative_to(target).as_posix()}")
    return target, changed


class Configuration:
    def __init__(self, source: Path, build: Path, sysroot: Path, defines: tuple[str, ...] = ()):
        self.source, self.build, self.sysroot = Path(source), Path(build), sysroot
        self.defines = list(defines)
        self.prefixes: list[Path] = []
        self.stubs: dict[str, Path] = {}
        self.applied: list[str] = []
        self.static: list[str] = []
        self.known: list[str] = []
        self.tools: list[str] = []
        self.log = ""
        # for the project itself: its dependencies are built as their recipes say
        self.follow_unfound = False
        self.app_flags = ""

    @staticmethod
    def dependency_block(name: str) -> str:
        entry = KNOWN[name]
        lines = [f'  set({key} {value} CACHE {"BOOL" if value in ("ON", "OFF") else "STRING"} "" FORCE)'
                 for key, value in entry.get("settings", {}).items()]
        # applied by the toolchain because the project's scripts extract the source again on every attempt
        for file, old, new in entry.get("patches", ()):
            path = f"${{CMAKE_SOURCE_DIR}}/{file}"
            lines += [f'  if(EXISTS "{path}")', f'    file(READ "{path}" _fca_text)',
                      f'    string(FIND "${{_fca_text}}" [==[{new}]==] _fca_done)',
                      "    if(_fca_done EQUAL -1)",
                      f'      string(REPLACE [==[{old}]==] [==[{new}]==] _fca_text "${{_fca_text}}")',
                      f'      file(WRITE "{path}" "${{_fca_text}}")', "    endif()", "  endif()"]
        body = "\n".join(lines)
        return f'if(CMAKE_BINARY_DIR MATCHES "/_deps/{re.escape(name)}/")\n{body}\nendif()\n'

    def command(self) -> list[str]:
        prefixes = ";".join(map(str, self.prefixes))
        host = qt.host_path() if any((path / "lib/cmake/Qt6").is_dir() for path in self.prefixes) else None
        toolchain = self.build.parent / "android.toolchain.cmake"
        toolchain.write_text(
            f'set(FCA_API {API})\n'
            f'set(FCA_APP_FLAGS "{self.app_flags}")\n'
            f'set(FCA_SYSROOT "{self.sysroot}")\n'
            f'set(FCA_LIBRARIES "{bionic_libraries(self.build.parent / "bionic", self.sysroot)}")\n'
            f'set(FCA_PREFIXES "{prefixes}")\n'
            f'set(CMAKE_MAKE_PROGRAM "{shutil.which("ninja")}" CACHE FILEPATH "")\n'
            f'set(FCA_STATIC_DEPS "{"|".join(map(re.escape, self.static))}")\n'
            + "".join(map(self.dependency_block, self.known))
            + f'include("{TOOLCHAIN}")\n')
        command = ["cmake", "-S", str(self.source), "-B", str(self.build), "-G", "Ninja",
                   f"-DCMAKE_TOOLCHAIN_FILE={toolchain}", f"-DCMAKE_PREFIX_PATH={prefixes}",
                   "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
                   # today's package files read ON and OFF wrong under the rules of a project asking for CMake 2.6
                   "-DCMAKE_POLICY_DEFAULT_CMP0012=NEW"]
        if host:
            command += [f"-DQT_HOST_PATH={host}", f"-DQT_HOST_PATH_CMAKE_DIR={host}/lib/cmake"]
        command += [f"-DQt6{name}_DIR={path}" for name, path in self.stubs.items()]
        if self.tools:
            # tools the project only needs to exist, because FCA does their job itself
            include = self.build.parent / "project.cmake"
            include.write_text("".join(
                f"if(NOT TARGET {tool})\n  add_executable({tool} IMPORTED GLOBAL)\n"
                f'  set_target_properties({tool} PROPERTIES IMPORTED_LOCATION "{shutil.which("true")}")\nendif()\n'
                for tool in self.tools))
            command.append(f"-DCMAKE_PROJECT_INCLUDE={include}")
        return command + [f"-D{item}" for item in self.defines]

    def from_source(self, name: str) -> str:
        # the project also has to find what that library needs
        self.prefixes += [recipes.build(item, self.sysroot, Configuration) for item in (*recipes.RECIPES[name]["needs"], name)]
        return f"built-from-source:{name}"

    def provide_unfound(self, cache: str) -> bool:
        for name in recipes.unfound(cache):
            if f"built-from-source:{name}" not in self.applied:
                try:
                    self.applied.append(self.from_source(name))
                except ValueError:
                    continue  # it was optional: the configuration without it stays valid
                return True
        return False

    def provide(self, output: str) -> bool:
        if found := _QT_COMPONENT.search(output):
            component = found[1]
            module = qt.module_of(component)
            if module:
                qt.fetch(module)
                action = f"qt-module:{module}"
            else:
                self.stubs[component] = stub_qt_component(self.build.parent, component, qt.host_version())
                action = f"qt-absent-on-android:{component}"
        elif re.search(r'provided by\s+"Qt6"|Could NOT find Qt6\b', output):
            prefix = qt.fetch("qtbase")
            self.prefixes.append(prefix)
            action = "qt-module:qtbase"
        elif "Could not locate Android SDK build tools" in output:
            # FCA packages the APK itself, so Qt only needs a revision to write down
            self.defines.append("QT_ANDROID_SDK_BUILD_TOOLS_REVISION=34.0.0")
            action = "qt-packaging-by-fca"
        elif "Unable to detect androiddeployqt" in output:
            self.tools.append("Qt6::androiddeployqt")
            action = "qt-deploy-tool-replaced"
        elif needed := [name for name in recipes.missing(output) if f"built-from-source:{name}" not in self.applied]:
            action = self.from_source(needed[0])
        elif found := _NOT_STATIC.search(output):
            self.static.append(found[1])
            shutil.rmtree(self.build / "_deps" / found[1], ignore_errors=True)
            action = f"static-dependency:{found[1]}"
        elif (found := _NESTED_FAILURE.search(output)) and found[1] in KNOWN and found[1] not in self.known:
            self.known.append(found[1])
            shutil.rmtree(self.build / "_deps" / found[1], ignore_errors=True)
            action = f"android-recipe:{found[1]}"
        else:
            return False
        if action in self.applied:
            return False
        self.applied.append(action)
        return True

    def skip_tests(self, options: list[str]) -> bool:
        action = f"tests-off:{','.join(options)}"
        if not options or action in self.applied:
            return False
        self.defines += [f"{name}=OFF" for name in options]
        self.applied.append(action)
        return True

    def reset(self) -> None:
        # dependencies the project builds live in the build tree, so only the configuration is discarded
        (self.build / "CMakeCache.txt").unlink(missing_ok=True)
        shutil.rmtree(self.build / "CMakeFiles", ignore_errors=True)

    def run(self, attempts: int = 30) -> bool:
        ndk.ensure_platform(self.sysroot, API)
        for _ in range(attempts):
            self.reset()
            query = self.build / ".cmake/api/v1/query"
            query.mkdir(parents=True, exist_ok=True)
            (query / "codemodel-v2").touch()
            result = subprocess.run(self.command(), text=True, capture_output=True)
            self.log = result.stdout + result.stderr
            (self.build.parent / "configure.log").write_text(self.log)
            if not result.returncode:
                # test programs are not part of the app and cost a large share of the build
                cache = (self.build / "CMakeCache.txt").read_text(errors="replace")
                if self.skip_tests(_TESTS_ON.findall(cache)) or (self.follow_unfound and self.provide_unfound(cache)):
                    continue
                return True
            if not self.provide(self.log):
                return False
        return False


def compile_units(build: Path, source: Path) -> list[tuple[str, bool]]:
    units = []
    for entry in json.loads((build / "compile_commands.json").read_text()):
        path = Path(entry["file"])
        root = next((root for root in (source, build) if root in path.parents), source.parent)
        name = path.relative_to(root).as_posix()
        units.append((name, (Path(entry["directory"]) / entry["output"]).is_file()))
    return units


def area(name: str) -> str:
    parts = name.split("/")
    if parts[0] in ("src", "au3", "muse") and len(parts) > 2:
        return "/".join(parts[:2])
    return "generated" if "autogen" in name else parts[0]


def measure(build: Path, source: Path, log: str) -> dict:
    areas: dict[str, list[int]] = {}
    for name, done in compile_units(build, source):
        counts = areas.setdefault(area(name), [0, 0])
        counts[0] += done
        counts[1] += 1
    gaps: dict[tuple[str, str], set[str]] = {}
    for gap in [*parse_diagnostics(log, source), *parse_link(log)]:
        gaps.setdefault((gap.kind, gap.key), set()).add(gap.file)
    return {
        "compiled": sum(done for done, _ in areas.values()),
        "units": sum(total for _, total in areas.values()),
        "areas": {name: f"{done}/{total}" for name, (done, total) in sorted(areas.items())},
        "gaps": [{"kind": kind, "key": key, "files": len(files), "example": min(files)}
                 for (kind, key), files in sorted(gaps.items(), key=lambda item: -len(item[1]))],
    }


_NOT_FOUND = re.compile(r"sh: \d+: ([\w.+-]+): not found")


_FAILED_CHECK = re.compile(r"^FAILED: [^\n]*check\S*\.stamp[^\n]*\n[^\n]*\bbash (\S*check\S*\.sh)", re.M)


def compile_all(build: Path, jobs: int) -> str:
    path = os.environ.get("PATH", "")
    # an NDK build expects its libc++ on the device; Termux has one
    libraries = {"LD_LIBRARY_PATH": f"{os.environ['PREFIX']}/lib"} if "PREFIX" in os.environ else {}
    ran: set[str] = set()
    while True:
        with (build.parent / "build.log").open("w") as log:
            subprocess.run(["cmake", "--build", str(build), "-j", str(jobs), "--", "-k", "0"],
                           stdout=log, stderr=subprocess.STDOUT, env={**os.environ, **libraries, "PATH": path})
        text = (build.parent / "build.log").read_text(errors="replace")
        # a project's own style check is no build step, yet it holds back every file of the program
        checks = [script for found in _FAILED_CHECK.findall(text)
                  if (script := Path(found)).is_relative_to(build.parent) and script.read_text() != "exit 0\n"]
        for script in checks:
            script.write_text("exit 0\n")  # the copy under the output folder, never the project itself
            print(f"skipped the project's failed check: {script.name}")
        if checks:
            continue
        # the project runs programs it builds itself; the phone is the target, so they run here
        tools = sorted(set(_NOT_FOUND.findall(text)) - ran)
        ran.update(tools)
        built = [tool for tool in tools
                 if not subprocess.run(["cmake", "--build", str(build), "--target", tool], capture_output=True).returncode]
        found = [str(file.parent) for tool in built for file in build.rglob(tool) if file.is_file()]
        if not found:
            return text
        path = os.pathsep.join([*found, path])


def ndk_sysroot() -> Path:
    deps = Path(os.environ.get("FCA_DEPS", Path.home() / "fca-deps"))
    path = Path(os.environ.get("NDK_SYSROOT", deps / "ndk/sysroot"))
    if not path.is_dir():
        raise ValueError(f"missing NDK sysroot (NDK_SYSROOT): {path}")
    return ndk.modern(path, deps / "ndk-r28")


_USES_SDL2 = re.compile(r"(?i)find_package\s*\(\s*SDL2\b|pkg_(?:check_modules|search_module)\s*\([^)]*\bsdl2\b")
_GLUT = re.compile(r"\bfind_package\s*\(\s*GLUT\b[^)]*\bREQUIRED\b", re.I)


def _links(scripts: str, library: str) -> bool:
    return bool(re.search(r'\btarget_link_libraries\s*\([^)]*?[\s"](?:-l)?' + library + r'(?=[\s")])', scripts, re.I))


def prepare_graphics(configuration: Configuration, immediate: bool = False) -> None:
    source = configuration.source
    everything = depends.scripts(source)
    sdl = _USES_SDL2.search(everything)
    top = re.sub(r"#[^\n]*", "", (source / "CMakeLists.txt").read_text(errors="replace"))
    if sdl:
        configuration.app_flags = "-DSDL_MAIN_HANDLED"
    glfw = depends.uses_glfw(source)
    links_gl = _links(everything, r"(?:(?:OpenGL::)?GL|GLEW::GLEW|GLEW|\$\{OPENGL_LIBRAR(?:Y|IES)\}|\$\{OPENGL_gl_LIBRARY\})")
    included = depends.includes(source)
    uses_sdl = sdl or any(re.fullmatch(r"(?:SDL2/)?SDL\.h", name) for name in included)
    if _GLUT.search(top) or _links(top, r"(?:(?:free)?glut(?:::glut)?|\$\{GLUT_LIBRAR(?:Y|IES)\})"):
        deps = [recipes.build(name, configuration.sysroot, Configuration) for name in ("sdl2", "opengl", "glu")]
        prefix = desktopgl.build_glut(configuration.sysroot, configuration.build.parent / "glut", *deps)
        configuration.prefixes.extend([prefix, *deps])
        shared = f"-Wl,--wrap=glReadPixels -Wl,-Bdynamic {deps[0]}/lib/libSDL2.so -llog -lz -ldl -lm"
        configuration.defines += [f"CMAKE_{language}_STANDARD_LIBRARIES={shared}" for language in ("C", "CXX")]
        configuration.applied.extend(["built-from-source:sdl2", "built-from-source:opengl",
                                      "built-from-source:glu", "glut-sdl2"])
    elif glfw or uses_sdl and (links_gl or depends.uses_gl(source)):
        if not immediate and depends.modern_gl(source):
            configuration.applied.append(configuration.from_source("fca-gles"))
            if "GL/glu.h" in included or _links(everything, r"(?:OpenGL::GLU|\$\{OPENGL_glu_LIBRARY\})"):
                configuration.applied.append(configuration.from_source("glu"))
        else:
            configuration.applied.append(configuration.from_source("opengl"))
            if "GL/glew.h" in included or re.search(r"(?i)find_package\s*\(\s*GLEW\b", everything):
                configuration.applied.append(configuration.from_source("glew"))
            if "GL/glu.h" in included:
                configuration.applied.append(configuration.from_source("glu"))
        if glfw:
            configuration.applied.append(configuration.from_source("glfw3"))
            headers = configuration.prefixes[-1] / "include"
            configuration.defines += depends.shim_glfw(source, configuration.build.parent / "glfw-shim", headers)


def provide_declared(configuration: Configuration) -> None:
    for name in dict.fromkeys((*depends.declared(configuration.source), *depends.included(configuration.source))):
        if name in ("sdl2", "sdl3", "glew", "glfw3") or name not in recipes.RECIPES:
            continue
        if f"built-from-source:{name}" in configuration.applied:
            continue
        try:
            configuration.applied.append(configuration.from_source(name))
        except (ValueError, OSError) as error:
            print(f"could not provide {name}: {error}")


def needs_immediate_gl(report: dict) -> bool:
    return ("built-from-source:fca-gles" in report.get("applied", [])
            and any(gap["key"] == "glBegin" for gap in report.get("gaps", [])))


def survey(source: Path, output: Path, *, sysroot: Path | None = None, defines: tuple[str, ...] = (), jobs: int = 2,
           resume: bool = False, apk: bool = False, data: tuple[Path, ...] = (), touch: Path | None = None,
           env: tuple[str, ...] = (), marker: str | None = None, submodule_source: Path | None = None) -> dict:
    source, output = Path(source).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    source, transforms = prepare_source(source, output)
    if submodule_source is not None:
        transforms += depends.submodules(source, submodule_source)
    sysroot = sysroot or ndk_sysroot()
    # one cache for every build directory, keyed by relative paths
    os.environ.setdefault("CCACHE_BASEDIR", str(output))
    os.environ.setdefault("CCACHE_NOHASHDIR", "1")
    saved = output / "survey.json"
    report = json.loads(saved.read_text()) if resume and saved.is_file() else {}

    def configure(immediate: bool = False) -> dict:
        configuration = Configuration(source, output / "build", sysroot, defines)
        configuration.follow_unfound = True
        prepare_graphics(configuration, immediate)
        provide_declared(configuration)
        configured = configuration.run()
        if configured and configuration.app_flags and sdlapk.android_library(output / "build"):
            configuration.app_flags = ""  # a project that knows Android wants SDL to rename it
            configured = configuration.run()
        return {"target": ARM64.clang + str(API), "configured": configured,
                "applied": configuration.applied, "transforms": transforms,
                "error": "" if configured else configuration.log[-3000:]}

    if report.get("configured") and (output / "build/build.ninja").is_file():
        # ninja reconfigures by itself when the project's scripts change
        bionic_libraries(output / "bionic", sysroot)
    else:
        report = configure()
    if report["configured"]:
        report.update(measure(output / "build", source, compile_all(output / "build", jobs)))
    if needs_immediate_gl(report):
        shutil.rmtree(output / "build", ignore_errors=True)
        report = configure(immediate=True)
        if report["configured"]:
            report.update(measure(output / "build", source, compile_all(output / "build", jobs)))
    saved.write_text(json.dumps(report, indent=2) + "\n")
    if apk and report["configured"]:
        cache = (output / "build/CMakeCache.txt").read_text(errors="replace")
        qt_app = re.search(r"^Qt6Core_DIR:", cache, re.M)
        extra = () if qt_app else (data, touch, env, marker)
        report["apk"] = str((qtapk if qt_app else sdlapk).package(output / "build", output, sysroot, *extra))
        saved.write_text(json.dumps(report, indent=2) + "\n")
    return report
