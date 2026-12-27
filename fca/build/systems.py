from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

from fca.languages.native import _static, android_clang, compiler_wrappers, zig_target
from fca.languages.registry import Adapter, Context, Plan, Unavailable, Unit, Unsupported, language_of, register, step
from fca.platform.binaries import identify

_NATIVE = ("C", "C++", "Objective-C", "Objective-C++", "Fortran", "Assembly")
_REPOSITORY = Path(__file__).resolve().parents[2]
_MAGIC = (b"\x7fELF", b"MZ", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\0asm", b"!<arch>\n")
_SKIP = {"CMakeFiles", "meson-private", "meson-logs", "ModuleCache", "checkouts", "repositories", ".objs", ".deps", ".git",
         "node_modules"}


def collect(source: Path, out: Path, flat: bool = False) -> int:
    given = set()
    for folder in (source, *source.parents):
        manifest = folder.with_name(folder.name + ".files.json") if folder.name else None
        if manifest and manifest.is_file():
            given = {folder / name for name in json.loads(manifest.read_text())}
            break
    for name in ("bin", "lib"):
        shutil.rmtree(out / name, ignore_errors=True)
    count = 0
    for base, dirs, names in os.walk(source):
        dirs[:] = [] if flat else sorted(name for name in dirs if name not in _SKIP and not name.endswith((".runfiles", ".dSYM")))
        for name in sorted(names):
            path = Path(base) / name
            if path in given or path.is_symlink() or path.suffix in (".o", ".obj") or language_of(name) or not path.is_file():
                continue
            with path.open("rb") as stream:
                if not stream.read(8).startswith(_MAGIC):
                    continue
            kind = identify(path)["kind"]
            if kind not in ("executable", "shared", "static"):
                continue
            library = kind == "static" or ".so" in name or path.suffix in (".dll", ".dylib")
            target = out / ("lib" if library else "bin") / name
            if target.exists():
                target = target.with_name(path.relative_to(source).as_posix().replace("/", "_"))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            count += 1
    if not count:
        print("error: the build produced no programs or libraries")
    return 0 if count else 1


def _collected(name: str, context: Context, *steps, source: Path | None = None, flat: bool = False) -> Plan:
    gather = step(sys.executable, "-P", "-m", "fca.build.systems", source or context.work, context.out, *(["flat"] if flat else []),
                  env={"PYTHONPATH": _REPOSITORY})
    return Plan(name, (*steps, gather), (f"{context.out}/bin/*", f"{context.out}/lib/*"), ("{artifact}",))


def _script(path: Path, shell: str, *command: str) -> None:
    path.write_text(f"#!{shell}\nexec {' '.join(command)} \"$@\"\n")
    path.chmod(0o755)


def cross_wrappers(context: Context) -> Path:
    if context.target.is_host:
        raise Unsupported("the host plan covers this target")
    if context.target.os != "android":
        return compiler_wrappers(context)
    compiler, *flags = android_clang(context)
    folder = context.out / "wrappers"
    folder.mkdir(parents=True, exist_ok=True)
    shell = context.tool("sh")
    _script(folder / "cc", shell, compiler, *flags)
    _script(folder / "c++", shell, compiler + "++", *flags, "-static-libstdc++")
    _script(folder / "ar", shell, context.tool("llvm-ar"))
    _script(folder / "ranlib", shell, context.tool("llvm-ranlib"))
    return folder


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


_CMAKE_SYSTEM = {"linux": "Linux", "android": "Linux", "windows": "Windows", "macos": "Darwin", "freebsd": "FreeBSD",
                 "netbsd": "NetBSD", "openbsd": "OpenBSD", "dragonfly": "DragonFly"}


# also reaches the CMake runs a project starts by itself, which never see the command line
_OLD_CMAKE = {"CMAKE_POLICY_VERSION_MINIMUM": "3.5"}


def _cmake(name: str, context: Context, *options, makefiles: bool = False) -> Plan:
    build = context.out / ("build-make" if makefiles else "build")
    try:
        if makefiles:
            raise Unavailable
        generator = ["-G", "Ninja", f"-DCMAKE_MAKE_PROGRAM={context.tool('ninja')}"]
    except Unavailable:
        generator = ["-G", "Unix Makefiles", f"-DCMAKE_MAKE_PROGRAM={context.tool('make')}"]
    network = "OFF" if context.online else "ON"
    cmake = context.tool("cmake")
    return _collected(name, context,
                      step(cmake, "-S", ".", "-B", build, *generator, "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
                           f"-DFETCHCONTENT_FULLY_DISCONNECTED={network}", *options, env=_OLD_CMAKE),
                      step(cmake, "--build", build, "--parallel", context.jobs, env=_OLD_CMAKE), source=build)


def cmake_host(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _cmake("cmake", context)


def cmake_host_makefiles(context: Context, unit: Unit) -> Plan:
    # old ExternalProject scripts name no outputs, which Ninja refuses and Make accepts
    context.host_only()
    return _cmake("cmake-makefiles", context, makefiles=True)


def cmake_cross_dynamic(context: Context, unit: Unit) -> Plan:
    if not _static(context):
        raise Unsupported("the static plan already links dynamically here")
    return cmake_cross(context, unit, static=False)


def cmake_cross(context: Context, unit: Unit, static: bool = True) -> Plan:
    wrappers = cross_wrappers(context)
    target = context.target
    lines = [f"set(CMAKE_SYSTEM_NAME {_CMAKE_SYSTEM.get(target.os, 'Generic')})", f"set(CMAKE_SYSTEM_PROCESSOR {target.arch})",
             f'set(CMAKE_C_COMPILER "{wrappers}/cc")', f'set(CMAKE_CXX_COMPILER "{wrappers}/c++")',
             f'set(CMAKE_AR "{wrappers}/ar" CACHE FILEPATH "")', f'set(CMAKE_RANLIB "{wrappers}/ranlib" CACHE FILEPATH "")',
             f'set(CMAKE_FIND_ROOT_PATH "{context.out}/sysroot")', "set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)",
             "set(CMAKE_LINK_DEPENDS_USE_LINKER FALSE)",
             *(f"set(CMAKE_FIND_ROOT_PATH_MODE_{name} ONLY)" for name in ("LIBRARY", "INCLUDE", "PACKAGE"))]
    if static and _static(context):
        lines.append('set(CMAKE_EXE_LINKER_FLAGS_INIT "-static")')
    if target.os == "windows":
        lines.append(f'set(CMAKE_RC_COMPILER "{context.tool("x86_64-w64-mingw32-windres", "llvm-windres")}")')
    if target.os == "macos":
        lines += [f'set(CMAKE_INSTALL_NAME_TOOL "{context.tool("llvm-install-name-tool")}" CACHE FILEPATH "")',
                  'set(CMAKE_OSX_SYSROOT "" CACHE PATH "")']
    toolchain = _write(context.out / "toolchain.cmake", "\n".join(lines) + "\n")
    return _cmake("cmake-cross" if static else "cmake-cross-dynamic", context, f"-DCMAKE_TOOLCHAIN_FILE={toolchain}")


def make_host(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _collected("make", context, step(context.tool("make"), f"-j{context.jobs}", "-f", unit.marker))


def make_host_android(context: Context, unit: Unit) -> Plan:
    """The same build with the functions desktop C libraries have and Android's lacks."""
    context.host_only()
    if context.target.os != "android":
        raise Unsupported("only Android lacks these functions")
    header = Path(__file__).resolve().parents[1] / "engine/compat/fca_libc.h"
    compiler = context.tool("clang", "cc")
    return _collected("make-android", context, step(context.tool("make"), f"-j{context.jobs}", "-B", "-f", unit.marker,
                                                    f"CC={compiler} -include {header}"))


def _cross_variables(wrappers: Path) -> list[str]:
    return [f"CC={wrappers}/cc", f"CXX={wrappers}/c++", f"AR={wrappers}/ar", f"RANLIB={wrappers}/ranlib"]


def make_cross(context: Context, unit: Unit) -> Plan:
    wrappers = cross_wrappers(context)
    return _collected("make-cross", context,
                      step(context.tool("make"), f"-j{context.jobs}", "-f", unit.marker, *_cross_variables(wrappers),
                           env={"LDFLAGS": " ".join(_static(context))}))


def ninja(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _collected("ninja", context, step(context.tool("ninja"), "-j", context.jobs))


def _meson(name: str, context: Context, *options) -> Plan:
    build = context.out / "build"
    meson = context.tool("meson")
    return _collected(name, context,
                      step(meson, "setup", build, "--buildtype", "release", *options,
                           *([] if context.online else ["--wrap-mode", "nodownload"])),
                      step(meson, "compile", "-C", build, "-j", context.jobs), source=build)


def meson_host(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _meson("meson", context)


def meson_cross(context: Context, unit: Unit) -> Plan:
    wrappers = cross_wrappers(context)
    target = context.target
    family = {"mipsel": "mips", "mips64el": "mips64", "powerpc": "ppc", "powerpc64": "ppc64", "powerpc64le": "ppc64"}.get(
        target.arch, target.arch)
    endian = "big" if target.arch in ("mips", "mips64", "powerpc", "powerpc64", "s390x", "sparc64") else "little"
    system = {"macos": "darwin"}.get(target.os, target.os)
    link = "['-static']" if _static(context) else "[]"
    cross = _write(context.out / "cross.ini", f"""[binaries]
c = '{wrappers}/cc'
cpp = '{wrappers}/c++'
ar = '{wrappers}/ar'
ranlib = '{wrappers}/ranlib'

[built-in options]
c_link_args = {link}
cpp_link_args = {link}

[properties]
needs_exe_wrapper = true

[host_machine]
system = '{system}'
cpu_family = '{family}'
cpu = '{target.arch}'
endian = '{endian}'
""")
    return _meson("meson-cross", context, "--cross-file", cross)


_SCONS_SITE = """import os
import SCons.Platform.posix as posix

_generate = posix.generate


def generate(env):
    _generate(env)
    env['ENV']['PATH'] = os.environ['PATH']


posix.generate = generate
"""


def scons(context: Context, unit: Unit) -> Plan:
    context.host_only()
    site = []
    if not (context.work / "site_scons").is_dir():
        site = [f"--site-dir={_write(context.out / 'site/site_init.py', _SCONS_SITE).parent}"]
    return _collected("scons", context, step(context.tool("scons"), f"-j{context.jobs}", "-f", unit.marker, *site))


def _autotools(name: str, context: Context, unit: Unit, *options, env: dict | None = None) -> Plan:
    shell = context.tool("bash", "sh")
    prepare = [] if unit.marker == "configure" else [step(context.tool("autoreconf"), "-fi")]
    return _collected(name, context, *prepare,
                      step(shell, "./configure", *options, env={"CONFIG_SHELL": shell, **(env or {})}),
                      step(context.tool("make"), f"-j{context.jobs}"))


def autotools_host(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _autotools("autotools", context, unit)


def autotools_cross(context: Context, unit: Unit) -> Plan:
    wrappers = cross_wrappers(context)
    host = f"{context.target.arch}-apple-darwin" if context.target.os == "macos" else context.target.llvm
    return _autotools("autotools-cross", context, unit, f"--host={host}", *_cross_variables(wrappers),
                      env={"LDFLAGS": " ".join(_static(context))})


def _xmake(name: str, context: Context, *options) -> Plan:
    build = context.out / "build"
    env = {"XMAKE_ROOT": "y", "XMAKE_GLOBALDIR": context.out / "global", "XMAKE_CONFIGDIR": context.out / "config",
           "XMAKE_COLORTERM": "nocolor"}
    tool = context.tool("xmake")
    network = [] if context.online else ["--policies=network.mode:private"]
    return _collected(name, context, step(tool, "config", "-y", "-m", "release", "-o", build, *network, *options, env=env),
                      step(tool, "build", "-y", f"-j{context.jobs}", env=env), source=build)


def xmake_host(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _xmake("xmake", context)


def xmake_cross(context: Context, unit: Unit) -> Plan:
    if context.target.os != "linux":
        raise Unsupported("the xmake cross plan only covers Linux targets")
    wrappers = cross_wrappers(context)
    return _xmake("xmake-cross", context, "-p", "linux", "-a", context.target.arch, f"--cc=clang@{wrappers}/cc",
                  f"--cxx=clangxx@{wrappers}/c++", f"--ld=clangxx@{wrappers}/c++", f"--sh=clangxx@{wrappers}/c++",
                  f"--ar=ar@{wrappers}/ar", *(f"--ldflags={flag}" for flag in _static(context)))


def bazel(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _collected("bazel", context,
                      step(context.tool("bazel"), f"--output_user_root={context.out / 'bazel'}", "--batch", "build", "//...",
                           f"--jobs={context.jobs}", "-c", "opt", *([] if context.online else ["--fetch=false"])),
                      source=context.work / "bazel-bin")


def buck2(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _collected("buck2", context, step(context.tool("buck2"), "build", "//...", "-j", context.jobs),
                      source=context.work / "buck-out")


def just(context: Context, unit: Unit) -> Plan:
    context.host_only()
    recipe = ["build"] if re.search(r"^@?build\b[^=\n]*:(?!=)", context.read(unit.marker), re.M) else []
    return _collected("just", context, step(context.tool("just"), "--justfile", unit.marker, *recipe))


def cargo(context: Context, unit: Unit) -> Plan:
    target = context.target
    build = context.out / "build"
    env, options, folder = {}, [], build / "release"
    if not target.is_host:
        if not (Path(context.tool("rustc")).resolve().parent.parent / "lib/rustlib" / target.rust).is_dir():
            raise Unavailable(f"rust-std for {target.rust}")
        linker = context.tool("wasm-ld") if target.arch == "wasm32" else cross_wrappers(context) / "cc"
        slug = target.rust.replace("-", "_")
        env = {f"CARGO_TARGET_{slug.upper()}_LINKER": linker}
        if target.arch != "wasm32":
            env |= {f"CC_{slug}": linker, f"CXX_{slug}": linker.with_name("c++"), f"AR_{slug}": linker.with_name("ar")}
        options, folder = ["--target", target.rust], build / target.rust / "release"
    return _collected("cargo", context,
                      step(context.tool("cargo"), "build", "--release", "--target-dir", build, "-j", context.jobs, *options,
                           *([] if context.online else ["--offline"]), env=env), source=folder, flat=True)


def go_module(context: Context, unit: Unit) -> Plan:
    if context.target.go is None:
        raise Unsupported(f"Go has no port for {context.target}")
    mode = "vendor" if (context.work / "vendor/modules.txt").is_file() else "mod"
    env = {**context.target.go, "GOTOOLCHAIN": "local", "GOFLAGS": f"-mod={mode}", **({} if context.online else {"GOPROXY": "off"})}
    return Plan("go-module", (step(context.tool("go"), "build", "-trimpath", "-p", context.jobs, "-o", f"{context.out}/bin/", "./...",
                                   env=env),), (f"{context.out}/bin/*",), ("{artifact}",))


def _zig_build(name: str, context: Context, *options) -> Plan:
    if not context.online and re.search(r"\.url\s*=", context.read("build.zig.zon")):
        raise Unsupported("build.zig.zon downloads packages: pass --online")
    prefix = context.out / "prefix"
    return _collected(name, context, step(context.tool("zig"), "build", "--prefix", prefix, "--cache-dir", context.out / "cache",
                                          f"-j{context.jobs}", *options), source=prefix)


def zig_build(context: Context, unit: Unit) -> Plan:
    triple = f"{context.target.arch}-linux-musl" if context.target.is_host else zig_target(context)
    return _zig_build("zig-build", context, f"-Dtarget={triple}")


def zig_build_plain(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _zig_build("zig-build-plain", context)


def _java_run(text: str, *patterns: str) -> tuple[str, ...]:
    found = next((match[1] for pattern in patterns if (match := re.search(pattern, text))), "")
    return ("java", "-cp", "{artifact}", found) if found else ()


def gradle(context: Context, unit: Unit) -> Plan:
    text = "\n".join(path.read_text(errors="replace") for path in sorted(context.work.glob("**/build.gradle*")) if path.is_file())
    if re.search(r"com\.android\.(?:application|library)|libs\.plugins\.android", text):
        raise Unsupported("Android Gradle project: use 'fca gradle'")
    if context.online and (context.work / "gradlew").is_file():
        command = [context.tool("sh"), "./gradlew"]
    else:
        command = [context.tool("gradle")]
    return Plan("gradle", (step(*command, "assemble", "--no-daemon", "--console=plain", f"--max-workers={context.jobs}",
                                "-Dorg.gradle.jvmargs=-Xmx512m", *([] if context.online else ["--offline"]),
                                env={"GRADLE_OPTS": "-Xmx512m"}),),
                ("build/libs/*.jar", "**/build/libs/*.jar"),
                _java_run(text, r"mainClass(?:\.set\(|\s*=\s*)\s*[\"']([\w.$]+)", r"[\"']?Main-Class[\"']?\s*(?::|to|=)\s*[\"']([\w.$]+)"),
                portable=True)


def maven(context: Context, unit: Unit) -> Plan:
    command = [context.tool("mvn")]
    if context.online and (context.work / "mvnw").is_file():
        command = [context.tool("sh"), "./mvnw"]
    return Plan("maven", (step(*command, "-B", "-DskipTests", "package", *([] if context.online else ["-o"]),
                               env={"MAVEN_OPTS": "-Xmx512m"}),),
                ("target/*.jar", "**/target/*.jar"), _java_run(context.read("pom.xml"), r"<mainClass>\s*([\w.$]+)\s*</mainClass>"),
                portable=True)


_DOTNET_ENV = {"DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "MSBUILDDISABLENODEREUSE": "1"}


def _dotnet(context: Context, unit: Unit) -> tuple[list[str], str]:
    text = context.read(unit.marker)
    solution = unit.marker.endswith((".sln", ".slnx"))
    if not solution and "Sdk=" not in text and "<Sdk " not in text:
        raise Unsupported("old .NET Framework project: it needs MSBuild on Windows")
    options = ["-c", "Release", f"-m:{context.jobs}", "-p:UseSharedCompilation=false"]
    if not context.online:
        empty = context.out / "no-packages"
        empty.mkdir(parents=True, exist_ok=True)
        options.append(f"-p:RestoreSources={empty}")
    name = re.search(r"<AssemblyName>([^<$]+)</AssemblyName>", text)
    return options, name[1].strip() if name else Path(unit.marker).stem


def dotnet_apphost(context: Context, unit: Unit) -> Plan:
    options, name = _dotnet(context, unit)
    if context.target.is_host or not context.online or not context.target.dotnet or unit.marker.endswith((".sln", ".slnx")):
        raise Unsupported("a native launcher needs a single project, another target and --online")
    out = context.out / "bin"
    return Plan("dotnet-apphost", (step(context.tool("dotnet"), "publish", unit.marker, *options, "-r", context.target.dotnet,
                                        "--self-contained", "false", "-o", out, env=_DOTNET_ENV),),
                (str(out / (name + context.target.executable_suffix)), str(out / f"{name}.dll")))


def dotnet_publish(context: Context, unit: Unit) -> Plan:
    options, name = _dotnet(context, unit)
    dotnet = context.tool("dotnet")
    if unit.marker.endswith((".sln", ".slnx")):
        return Plan("dotnet-solution", (step(dotnet, "build", unit.marker, *options, env=_DOTNET_ENV),),
                    ("**/bin/Release/**/*.dll",), portable=True)
    out = context.out / "bin"
    run = ("dotnet", "{artifact}") if re.search(r"<OutputType>\s*(?:Win)?Exe", context.read(unit.marker)) else ()
    return Plan("dotnet-publish", (step(dotnet, "publish", unit.marker, *options, "-p:UseAppHost=false", "-o", out, env=_DOTNET_ENV),),
                (str(out / f"{name}.dll"),), run, portable=True)


def swiftpm(context: Context, unit: Unit) -> Plan:
    context.host_only()
    build = context.out / "build"
    return _collected("swiftpm", context,
                      step(context.tool("swift"), "build", "-c", "release", "--disable-sandbox", "--scratch-path", build,
                           "-j", context.jobs, *([] if context.online else ["--skip-update"])), source=build)


def dub(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _collected("dub", context, step(context.tool("dub"), "build", "--build=release", f"--compiler={context.tool('ldc2')}",
                                           "--non-interactive", *([] if context.online else ["--skip-registry=all"])))


def nimble(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _collected("nimble", context, step(context.tool("nimble"), "-y", *([] if context.online else ["--offline"]), "build",
                                              "-d:release"))


def shards(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _collected("shards", context, step(context.tool("shards"), "build", "--release", "--no-debug",
                                              *([] if context.online else ["--local"]),
                                              env={"CRYSTAL_CACHE_DIR": context.out / "cache"}))


def _system(name: str, languages: tuple[str, ...], markers: tuple[str, ...], priority: int, *plans, accepts=None) -> None:
    register(Adapter(name, "build-system", languages, plans, markers=markers, priority=priority, runs_project_code=True,
                     accepts=accepts))


def _has_swift_sources(tree, manifest: str) -> bool:
    # C libraries ship a Package.swift so Swift programs can use them; it is no program of their own
    return any(name.endswith(".swift") and not name.endswith("Package.swift") for name in tree.files)


_system("cargo", ("Rust",), ("Cargo.toml",), 90, cargo)
_system("go-module", ("Go",), ("go.mod",), 90, go_module)
_system("zig-build", ("Zig", "C", "C++"), ("build.zig",), 90, zig_build, zig_build_plain)
_system("swiftpm", ("Swift",), ("Package.swift",), 90, swiftpm, accepts=_has_swift_sources)
_system("dub", ("D",), ("dub.json", "dub.sdl"), 90, dub)
_system("nimble", ("Nim",), ("*.nimble",), 90, nimble)
_system("shards", ("Crystal",), ("shard.yml",), 90, shards)
_system("dotnet", ("C#", "F#", "Visual Basic"), ("*.sln", "*.slnx", "*.csproj", "*.fsproj", "*.vbproj"), 90,
        dotnet_apphost, dotnet_publish)
_system("gradle", ("Java", "Kotlin", "Groovy", "Scala"), ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"),
        90, gradle)
_system("maven", ("Java", "Kotlin", "Groovy", "Scala"), ("pom.xml",), 85, maven)
_system("cmake", _NATIVE, ("CMakeLists.txt",), 80, cmake_host, cmake_cross, cmake_cross_dynamic, cmake_host_makefiles)
_system("meson", (*_NATIVE, "Rust", "D"), ("meson.build",), 75, meson_host, meson_cross)
_system("autotools", _NATIVE, ("configure", "configure.ac", "configure.in"), 70, autotools_host, autotools_cross)
_system("bazel", (*_NATIVE, "Java", "Go", "Rust"), ("MODULE.bazel", "WORKSPACE", "WORKSPACE.bazel"), 60, bazel)
_system("buck2", (*_NATIVE, "Java", "Go", "Rust"), (".buckconfig",), 55, buck2)
_system("xmake", _NATIVE, ("xmake.lua",), 50, xmake_host, xmake_cross)
_system("scons", _NATIVE, ("SConstruct", "Sconstruct", "sconstruct"), 45, scons)
_system("make", _NATIVE, ("GNUmakefile", "makefile", "Makefile"), 40, make_host, make_cross, make_host_android)
_system("ninja", _NATIVE, ("build.ninja",), 35, ninja)
_system("just", (*_NATIVE, "Rust", "Go", "Zig"), ("justfile", "Justfile", ".justfile"), 20, just)


if __name__ == "__main__":
    raise SystemExit(collect(Path(sys.argv[1]), Path(sys.argv[2]), "flat" in sys.argv[3:]))
