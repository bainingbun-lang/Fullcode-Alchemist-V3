from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.sax.saxutils import quoteattr

from fca.engine import qtapk
from fca.engine.abi import ARM64
from fca.engine.toolchain import CXX_SUFFIXES

_MODULES = ("rcore", "rshapes", "rtextures", "rtext", "rmodels", "raudio", "utils")
_SKIP = {"build", "cmake-build-debug", "cmake-build-release", "examples", "tests", "test", "docs", "node_modules"}
_CODE = CXX_SUFFIXES | {".c", ".h", ".hpp", ".hh", ".hxx"}
_ASSETS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tga", ".dds", ".ktx", ".qoi", ".wav", ".ogg",
           ".mp3", ".flac", ".xm", ".mod", ".ttf", ".otf", ".fnt", ".obj", ".mtl", ".gltf", ".glb",
           ".iqm", ".vox", ".vs", ".fs", ".glsl", ".tmx", ".tsx", ".json", ".csv", ".txt", ".rgs"}
_INCLUDE = re.compile(r'^\s*#\s*include\s*[<"](?:[^">\n]*/)?raylib\.(?:h|hpp)[">]', re.M)
_MAIN = re.compile(r'\b(?:int|signed|auto)\s+main\s*\([^;{}]*\)\s*(?:->\s*int\s*)?\{')


def _files(root: Path):
    for folder, dirs, names in os.walk(root):
        base = Path(folder)
        if {"rcore.c", "raylib.h"}.issubset(names):
            dirs.clear()
            continue
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d.lower() not in _SKIP
                         and not d.startswith("cmake-build-") and not (base / d / "src/rcore.c").is_file())
        for name in sorted(names):
            path = base / name
            if not name.startswith(".") and not path.is_symlink() and path.is_file():
                yield path


def detect(root: Path) -> bool:
    main = included = False
    for path in _files(root):
        if path.suffix.lower() not in _CODE:
            continue
        code = re.sub(r'/\*.*?\*/|//[^\n]*', '', path.read_text(errors="replace"), flags=re.S)
        included |= bool(_INCLUDE.search(code))
        if path.suffix.lower() in CXX_SUFFIXES | {".c"}:
            main |= bool(_MAIN.search(code))
        if main and included:
            return True
    return False


def _library(root: Path, deps: Path) -> Path:
    override = os.getenv("FCA_RAYLIB_SRC")
    candidates = [Path(override).resolve()] if override else [
        root / "raylib/src", root / "external/raylib/src", root / "vendor/raylib/src",
        root / "third_party/raylib/src", root / "lib/raylib/src", deps / "raylib/src"]
    for folder in candidates:
        if not override and folder.is_relative_to(root) and not folder.resolve().is_relative_to(root):
            continue
        if all((folder / name).is_file() and not (folder / name).is_symlink() for name in ["raylib.h", *(m + ".c" for m in _MODULES)]):
            return folder
    raise ValueError("missing raylib sources: set FCA_RAYLIB_SRC to the raylib src directory")


def _manifest(name: str) -> str:
    package = "org.fca.raylib.g" + hashlib.sha256(name.encode()).hexdigest()[:16]
    return f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{package}"
    android:versionCode="1" android:versionName="1.0">
    <uses-feature android:glEsVersion="0x00020000" android:required="true"/>
    <application android:label={quoteattr(name)} android:hasCode="false" android:extractNativeLibs="true"
        android:theme="@android:style/Theme.NoTitleBar.Fullscreen">
        <activity android:name="android.app.NativeActivity" android:exported="true"
            android:screenOrientation="sensorLandscape" android:configChanges="orientation|screenSize|keyboardHidden">
            <meta-data android:name="android.app.lib_name" android:value="main"/>
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>
</manifest>'''


def package(root: Path, output: Path, jobs: int) -> Path:
    deps = Path(os.environ.get("FCA_DEPS", Path.home() / "fca-deps")).resolve()
    library = _library(root, deps)
    sysroot = Path(os.environ.get("NDK_SYSROOT", deps / "ndk/sysroot")).resolve()
    ndk = Path(os.environ.get("ANDROID_NDK_HOME", sysroot.parents[4] if len(sysroot.parents) > 4 else deps))
    glue = ndk / "sources/android/native_app_glue"
    if not (glue / "android_native_app_glue.c").is_file() or not sysroot.is_dir():
        raise ValueError("raylib requires ANDROID_NDK_HOME with native_app_glue and NDK_SYSROOT")
    files = list(_files(root))
    units = [p for p in files if p.suffix.lower() in CXX_SUFFIXES | {".c"}]
    includes = sorted({p.parent for p in files if p.suffix.lower() in _CODE} | {root})
    work = output / "raylib"
    output.mkdir(parents=True)
    work.mkdir()
    aliases = work / "include"
    aliases.mkdir()
    (aliases / "raylib").symlink_to(library, target_is_directory=True)
    native = work / "lib"
    native.mkdir()
    flags = [ARM64.target(28), f"--sysroot={sysroot}"]
    runtime = [library / f"{module}.c" for module in _MODULES] + [glue / "android_native_app_glue.c"]

    def run(*args):
        subprocess.run(args, check=True, cwd=work)

    def compile_unit(item):
        index, source = item
        obj = work / f"{index}.o"
        cpp = source.suffix.lower() in CXX_SUFFIXES
        headers = [library, glue]
        if index >= len(runtime):
            headers.extend([aliases, *includes])
        run("clang++" if cpp else "clang", *flags, "-std=gnu++17" if cpp else "-std=gnu11",
            "-fPIC", "-O2", "-DPLATFORM_ANDROID", "-DGRAPHICS_API_OPENGL_ES2",
            *(f"-I{folder}" for folder in headers), "-c", source, "-o", obj)
        return obj

    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        objects = list(pool.map(compile_unit, enumerate(runtime + units)))
    run("clang++", *flags, "-shared", "-static-libstdc++", "-Wl,--no-undefined", "-Wl,-z,max-page-size=16384",
        *objects, "-landroid", "-llog", "-lEGL", "-lGLESv2", "-lOpenSLES", "-ldl", "-lm", "-latomic",
        "-o", native / "libmain.so")
    manifest = work / "AndroidManifest.xml"
    manifest.write_text(_manifest(root.name))
    assets = work / "assets"
    assets.mkdir()
    for path in files:
        relative = path.relative_to(root)
        if path.suffix.lower() not in _ASSETS:
            continue
        if path.suffix.lower() in {".txt", ".json", ".csv"} and not any(
                part.lower() in {"assets", "data", "resources", "res", "levels", "maps"} for part in relative.parts[:-1]):
            continue
        dest = assets / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    apk = output / "raylib.apk"
    jar = Path(os.environ.get("ANDROID_JAR", deps / "android.jar")).resolve()
    qtapk.assemble(run, work, apk, manifest, jar, work / "dex", native, assets)
    return apk
