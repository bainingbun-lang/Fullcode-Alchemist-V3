"""Direct3D 9 and 11 on Android: DXVK built from source, translating them to the Vulkan driver of the phone."""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

from fca.engine import ndk

# 2.7 requires VK_KHR_maintenance5, which mobile drivers such as Xclipse 940 lack
VERSION = "v2.6.2"
URL = "https://github.com/doitsujin/dxvk.git"
API = 28
LIBRARIES = ("libdxvk_dxgi.so", "libdxvk_d3d11.so", "libdxvk_d3d9.so")
SMOKE = Path(__file__).with_name("compat") / "d3d" / "smoke.cpp"
# (file, original, replacement): Android names SDL differently, apps have no environment, many mobile GPUs no BC textures
PATCHES = (
    ("src/wsi/sdl2/wsi_platform_sdl2.cpp", '#else\n        "libSDL2-2.0.so.0"',
     '#elif defined(__ANDROID__)\n        "libSDL2.so"\n#else\n        "libSDL2-2.0.so.0"'),
    ("src/dxvk/dxvk_adapter.cpp", "        && CHECK_FEATURE_NEED(core.features.textureCompressionBC)\n", ""),
    ("src/d3d11/d3d11_device.cpp", "textureCompressionBC                    = VK_TRUE;",
     "textureCompressionBC                    = supported.core.features.textureCompressionBC;"),
    ("src/d3d9/d3d9_device.cpp", "textureCompressionBC = VK_TRUE;",
     "textureCompressionBC = supported.core.features.textureCompressionBC;"),
    # an app has no environment to set this in, and SDL2 is the only window system built
    ("src/wsi/wsi_platform.cpp", '#if defined(DXVK_WSI_WIN32)\n        hint = "Win32";',
     '#if defined(__ANDROID__)\n        hint = "SDL2";\n#elif defined(DXVK_WSI_WIN32)\n        hint = "Win32";'),
)


def patch(source: Path) -> None:
    for name, old, new in PATCHES:
        path = source / name
        text = path.read_text()
        if new and new in text:
            continue
        if old in text:
            path.write_text(text.replace(old, new, 1))
        elif new:
            raise ValueError(f"DXVK {VERSION} changed: cannot patch {name}")


def cross_file(sysroot: Path, pkgconfig: Path, unwind: Path) -> str:
    target = f"'--target=aarch64-linux-android{API}', '--sysroot={sysroot}'"
    link = f"['--unwindlib=none', '{unwind}', '-L{pkgconfig / 'lib'}']"
    return (f"[binaries]\nc = ['clang', {target}]\ncpp = ['clang++', {target}]\nar = 'llvm-ar'\n"
            "strip = 'llvm-strip'\npkg-config = 'pkg-config'\n"
            f"[properties]\npkg_config_libdir = '{pkgconfig}'\n"
            f"[built-in options]\nc_link_args = {link}\ncpp_link_args = {link}\n"
            "[host_machine]\nsystem = 'android'\ncpu_family = 'aarch64'\ncpu = 'armv8'\nendian = 'little'\n")


def build(deps: Path | None = None, jobs: int = 2) -> Path:
    """Builds DXVK once and returns the prefix with its libraries and Windows headers."""
    deps = Path(deps or os.environ.get("FCA_DEPS", Path.home() / "fca-deps"))
    root = deps / "source-deps"
    source, work, prefix = root / f"dxvk-{VERSION}", root / "dxvk-build", root / "dxvk-prefix"
    # the patches are part of what was installed
    done = prefix / f"installed-{len(PATCHES)}"
    if done.is_file():
        return prefix
    missing = [tool for tool in ("git", "meson", "ninja", "glslang", "clang", "pkg-config") if not shutil.which(tool)]
    sdl_include = deps / "build/native/sdl-build/include/SDL2"
    if missing or not sdl_include.is_dir():
        raise ValueError(f"DXVK needs {', '.join(missing) or f'the SDL2 headers in {sdl_include}'}")
    sysroot = Path(os.environ.get("NDK_SYSROOT", deps / "ndk/sysroot"))
    ndk.ensure_platform(sysroot, API)
    unwind = sorted(sysroot.parent.glob("lib/clang/*/lib/linux/aarch64/libunwind.a"))
    if not unwind:
        raise ValueError(f"libunwind.a not found next to {sysroot}")
    root.mkdir(parents=True, exist_ok=True)
    log = root / "dxvk-build.log"

    def run(*command) -> None:
        with log.open("a") as stream:
            if subprocess.run([str(part) for part in command], stdout=stream, stderr=subprocess.STDOUT).returncode:
                raise ValueError(f"{command[0]} failed, see {log}")

    if not (source / "meson.build").is_file():
        run("git", "-c", "advice.detachedHead=false", "clone", "-q", "--depth", "1", "--recurse-submodules",
            "--shallow-submodules", "--branch", VERSION, URL, source)
    patch(source)
    # Termux has no /usr/bin/env, so the generator scripts name the interpreter directly
    for script in source.glob("subprojects/*/tool/*.py"):
        lines = script.read_text().splitlines(keepends=True)
        if lines and lines[0].startswith("#!/usr/bin/env"):
            script.write_text(f"#!{sys.executable}\n" + "".join(lines[1:]))
    pkgconfig = root / "dxvk-pc"
    (pkgconfig / "lib").mkdir(parents=True, exist_ok=True)
    (pkgconfig / "sdl2.pc").write_text(
        "Name: sdl2\nDescription: headers only, DXVK loads SDL at run time\nVersion: 2.30.0\n"
        f"Cflags: -I{sdl_include} -I{sdl_include.parent.parent / 'include-config-release/SDL2'}\n")
    # Termux clang answers -static-libstdc++ with a static c++_shared, which only exists as this
    (pkgconfig / "lib/libc++_shared.a").write_text("INPUT(-lc++_static -lc++abi)\n")
    cross = root / "dxvk-android.cross"
    cross.write_text(cross_file(sysroot, pkgconfig, unwind[-1]))
    if not (work / "build.ninja").is_file():
        run("meson", "setup", work, source, "--cross-file", cross, "--buildtype", "release", "--prefix", prefix,
            "-Dnative_sdl2=enabled", "-Dnative_sdl3=disabled", "-Dnative_glfw=disabled",
            "-Denable_d3d8=false", "-Denable_d3d10=false")
    run("ninja", "-C", work, "-j", jobs)
    run("meson", "install", "-C", work)
    done.touch()
    return prefix


def compile_dxbc(source: Path, output: Path, *, entry: str, profile: str, name: str, defines=()) -> Path:
    """HLSL to Direct3D bytecode in a C header, for projects that run fxc while they build."""
    source, output = Path(source).resolve(), Path(output).resolve()
    mingw = Path(os.environ.get("PREFIX", "/usr")) / "opt/llvm-mingw-w64/bin/aarch64-w64-mingw32-clang"
    wine = Path(os.environ.get("PREFIX", "/usr")) / "opt/hangover-wine/bin/wine"
    if not mingw.is_file() or not wine.is_file():
        raise ValueError("compiling Direct3D shaders needs llvm-mingw and hangover-wine")
    tool = Path(os.environ.get("FCA_CACHE", Path.home() / ".cache/fca")) / "fxc.exe"
    if not tool.is_file():
        tool.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([str(mingw), "-municode", str(SMOKE.with_name("fxc.c")), "-o", str(tool), "-ld3dcompiler_47"],
                       check=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.unlink(missing_ok=True)
    # wineserver outlives the command and would keep a pipe open for ever, so the messages go to a file
    log = output.with_suffix(".log")
    with log.open("w") as stream:
        result = subprocess.run([str(wine), str(tool), source.name, entry, profile, str(output), name, *defines],
                                cwd=source.parent, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT, timeout=600,
                                env={**os.environ, "WINEDEBUG": "-all"})
    if result.returncode or not output.is_file():
        raise ValueError(f"cannot compile {source.name} ({profile}):\n{log.read_text(errors='replace')[-2000:]}")
    log.unlink()
    return output


def run_app(apk: Path, package: str, evidence: Path, seconds: int = 12) -> tuple[str, bool]:
    """Installs the check, runs it on its own virtual display, and returns its result file and whether it survived."""
    from fca.engine.device import VirtualDisplay, _foreground, _su, _text

    if _text(f"pm path {package}").strip():
        raise ValueError(f"{package} is already installed; it was left untouched")
    evidence.mkdir(parents=True, exist_ok=True)
    staged = f"/data/local/tmp/{package}.apk"
    installed = _su(f"cp {shlex.quote(str(apk))} {staged} && chmod 644 {staged} && pm install {staged}", 180)
    _su(f"rm -f {staged}")
    if installed.returncode:
        raise ValueError("installation failed: " + (installed.stdout + installed.stderr).decode("utf-8", "replace")[-300:])
    try:
        with VirtualDisplay(evidence / "display.log") as display:
            activity = _text(f"cmd package resolve-activity --brief {package}").strip().splitlines()[-1]
            _su(f"am start --display {display.id} -n '{activity}'")
            time.sleep(seconds)
            display.screenshot(evidence / "screen.png")
            alive = bool(_text(f"pidof {package}").strip()) and _foreground(package, display.id)
            return _text(f"cat /sdcard/Android/data/{package}/files/d3d.txt"), alive
    finally:
        _su(f"am force-stop {package}")
        _su(f"pm uninstall {package}")


def check(prefix: Path, output: Path) -> str:
    """Packages the smoke program with DXVK, runs it on this phone and returns what it reported."""
    from fca.build.android import build_android
    from fca.engine.device import unavailable
    from fca.engine.toolchain import load_toolchain

    output = Path(output).resolve()
    if reason := unavailable():
        raise ValueError(f"cannot run the Direct3D check: {reason}")
    toolchain = load_toolchain()
    source = output / "source"
    source.mkdir(parents=True)
    shutil.copy2(SMOKE, source / "smoke.cpp")
    headers = prefix / "include/dxvk"
    apk = build_android(source, output=output / "build", sources=("smoke.cpp",), program="d3dcheck",
                        orientation="sensorLandscape", extra_includes=(headers, headers / "windows", headers / "directx"),
                        extra_lib_dirs=(prefix / "lib",), extra_libs=("-ldxvk_d3d11", "-ldxvk_d3d9"),
                        bundle=tuple(prefix / "lib" / name for name in LIBRARIES), **toolchain.build_inputs)
    package = json.loads((output / "build/logs/build.json").read_text())["package"]
    printed, alive = run_app(apk, package, output / "evidence")
    (output / "d3d-smoke.log").write_text(printed)
    report = printed + ("the app stayed on screen\n" if alive else "the app left the screen or crashed\n")
    if not alive or "FAIL" in printed or printed.count("OK ") < 3:
        raise ValueError(f"Direct3D check failed, see {output}:\n{report}")
    return report
