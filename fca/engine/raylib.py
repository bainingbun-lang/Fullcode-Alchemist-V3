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
           ".iqm", ".vox", ".bin", ".hdr", ".pkm", ".vs", ".fs", ".glsl", ".tmx", ".tsx", ".json", ".csv", ".txt", ".rgs"}
_INCLUDE = re.compile(r'^\s*#\s*include\s*[<"](?:[^">\n]*/)?(?:raylib\.(?:h|hpp)|raylib-cpp\.hpp)[">]', re.M)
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
        code = _uncomment(path.read_text(errors="replace"))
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


_SHIM = Path(__file__).parent / "ports/raylib/assets.c"
_KEYS = _SHIM.with_name("keys.c")
_SCREEN = _SHIM.with_name("screen.c")
_TEST_UNIT = re.compile(r'^tests?$|^test[_-]|[_-]tests?$', re.I)


def _uncomment(text: str) -> str:
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)


def _program(units: list[Path]) -> list[Path]:
    mains = [p for p in units if _MAIN.search(_uncomment(p.read_text(errors="replace")))]
    if len(mains) > 1:
        kept = [p for p in mains if not _TEST_UNIT.search(p.stem)]
        if len(kept) > 1:
            kept = [p for p in kept if p.stem.lower() == "main"]
        if len(kept) != 1:
            raise ValueError("raylib needs a single program, found main in " + ", ".join(sorted(p.name for p in mains)))
        units = [p for p in units if p == kept[0] or p not in mains]
    return units


def _wrapper(files: list[Path], deps: Path) -> list[Path]:
    wanted = any(p.suffix.lower() in _CODE and re.search(r'raylib-cpp\.hpp[">]', p.read_text(errors="replace"))
                 for p in files)
    if not wanted or any(p.name == "raylib-cpp.hpp" for p in files):
        return []
    folder = deps / "raylib-cpp/include"
    if not (folder / "raylib-cpp.hpp").is_file():
        raise ValueError(f"missing raylib-cpp headers: put them in {folder}")
    return [folder]


def _depth(files: list[Path], root: Path) -> int:
    depth = 0
    for path in files:
        if path.suffix.lower() in _CODE:
            for up, rest in re.findall(r'"((?:\.\./)+)([\w ./-]+)"', _uncomment(path.read_text(errors="replace"))):
                if ".." not in rest.split("/") and (root / rest).exists():
                    depth = max(depth, len(up) // 3)
    return depth


_DIRECTIONS = (("LEFT", "A", "<"), ("RIGHT", "D", ">"), ("DOWN", "S", "v"), ("UP", "W", "^"))
_CODES = {"SPACE": 32, "ENTER": 257, "LEFT": 263, "RIGHT": 262, "DOWN": 264, "UP": 265,
          **{c: ord(c) for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"}}


def _buttons(files: list[Path]) -> list[tuple[int, str, int]]:
    used, polled = [], False
    for path in files:
        if path.suffix.lower() not in _CODE:
            continue
        code = _uncomment(path.read_text(errors="replace"))
        polled |= bool(re.search(r"\bIsKey(?:Down|Pressed|Released|Up)\b", code))
        used += [name for name in re.findall(r"\bKEY_(\w+)", code) if name in _CODES and name not in used]
    if not polled:
        return []
    found, covered = [], set()
    for cell, (arrow, letter, label) in enumerate(_DIRECTIONS):
        name = arrow if arrow in used else letter if letter in used and {"A", "D"} & set(used) else None
        if name:
            found.append((_CODES[name], label, cell))
            covered |= {arrow, letter}
    actions = sorted((name for name in dict.fromkeys(used) if name not in covered),
                     key=lambda name: (name != "SPACE", name != "ENTER", name))[:6]
    return found + [(_CODES[name], name, 4 + slot) for slot, name in enumerate(actions)]


def _fit_screen(library: Path) -> bool:
    backend = library / "platforms/rcore_android.c"
    if not backend.is_file() or backend.is_symlink():
        return False
    code = _uncomment(backend.read_text(errors="replace"))
    return all(token in code for token in (
        "SetupFramebuffer(CORE.Window.display.width, CORE.Window.display.height)",
        "ANativeWindow_setBuffersGeometry(platform.app->window, CORE.Window.render.width, CORE.Window.render.height,",
        "CORE.Window.render.width = CORE.Window.screen.width;",
        "CORE.Window.render.height = CORE.Window.screen.height;",
    ))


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
    units = _program([p for p in files if p.suffix.lower() in CXX_SUFFIXES | {".c"}])
    wrapper = _wrapper(files, deps)
    depth = _depth(files, root)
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
    fit_screen = _fit_screen(library)
    if fit_screen:
        runtime[0] = _SCREEN
    extracting = (sysroot / "usr/include/android/asset_manager.h").is_file()
    if extracting:
        runtime.append(_SHIM)

    buttons = _buttons(files)
    keypad = []
    if buttons and "PlayAutomationEvent" in (library / "raylib.h").read_text(errors="replace"):
        runtime.append(_KEYS)
        codes, labels, cells = zip(*buttons)
        keypad = [f"-DFCA_KEYS={','.join(map(str, codes))}", "-DFCA_LABELS=" + ",".join(f'"{x}"' for x in labels),
                  f"-DFCA_CELLS={','.join(map(str, cells))}"]

    def run(*args):
        try:
            subprocess.run(args, check=True, cwd=work)
        except subprocess.CalledProcessError as error:
            raise ValueError(f"{Path(str(args[0])).name} failed building the raylib program") from error

    def compile_unit(item):
        index, source = item
        obj = work / f"{index}.o"
        cpp = source.suffix.lower() in CXX_SUFFIXES
        headers = [library, glue]
        if index >= len(runtime):
            headers.extend([aliases, *includes, *wrapper])
        run("clang++" if cpp else "clang", *flags, "-std=gnu++17" if cpp else "-std=gnu11", *(["-fno-strict-return"] if cpp else []),
            "-fPIC", "-O2", f"-DFCA_DEPTH={depth}", *(keypad if source == _KEYS else []), "-DPLATFORM_ANDROID", "-DGRAPHICS_API_OPENGL_ES2",
            *(f"-I{folder}" for folder in headers), "-c", source, "-o", obj)
        return obj

    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        objects = list(pool.map(compile_unit, enumerate(runtime + units)))
    run("clang++", *flags, "-shared", "-static-libstdc++", "-Wl,--no-undefined", "-Wl,-z,max-page-size=16384",
        *(["-Wl,--wrap=ANativeWindow_setBuffersGeometry"] if fit_screen else []),
        *(["-Wl,--wrap=main"] if extracting else []), *(["-Wl,--wrap=EndDrawing"] if keypad else []), *objects, "-landroid", "-llog", "-lEGL", "-lGLESv2", "-lOpenSLES", "-ldl", "-lm", "-latomic",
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
    names = sorted(path.relative_to(assets).as_posix() for path in assets.rglob("*") if path.is_file())
    if extracting:
        (assets / "fca-files.txt").write_text("".join(f"{name}\n" for name in names))
    apk = output / "raylib.apk"
    jar = Path(os.environ.get("ANDROID_JAR", deps / "android.jar")).resolve()
    qtapk.assemble(run, work, apk, manifest, jar, work / "dex", native, assets)
    return apk
