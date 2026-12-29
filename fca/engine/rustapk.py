from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

from fca.build.android import _manifest_xml, _stdio_log_source
from fca.engine import native, qtapk, recipes, sdlapk

TARGET = "aarch64-linux-android"
_ENGINES = {"macroquad": "miniquad", "miniquad": "miniquad", "sdl2": "sdl2-sys"}
_SATELLITES = ("image", "mixer", "ttf")
_DESKTOP = (b"\x7fELF", b"MZ", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
_BUILD_FILES = {"cargo.toml", "cargo.lock", "cross.toml", "rustfmt.toml", "clippy.toml", "rust-toolchain",
                "rust-toolchain.toml"}
_NETWORK = re.compile(r"\b(?:std::net\b|TcpStream|TcpListener|UdpSocket)")
_NETWORK_CRATES = {"reqwest", "ureq", "hyper", "tungstenite", "renet", "laminar", "quad-net", "minreq", "attohttpc"}
_OTHER_ROOTS = ("CMakeLists.txt", "pom.xml")
_MAKEFILES = ("Makefile", "makefile", "GNUmakefile")

_RESIZE = "QuadNative.surfaceOnSurfaceChanged(surface, width, height);"

_QUAD_ENTRY = """int main(int, char **);
__attribute__((visibility("default"))) void quad_main(void)
{
    static char name[] = "main";
    static char *argv[] = {name, 0};
    main(1, argv);
}
"""

_ASSET_PATHS = """#include <android/asset_manager.h>
AAsset *__real_AAssetManager_open(AAssetManager *, const char *, int);
AAsset *__wrap_AAssetManager_open(AAssetManager *manager, const char *name, int mode)
{
    while (name[0] == '.' && name[1] == '/') name += 2;
    return __real_AAssetManager_open(manager, name, mode);
}
"""


def _manifests(source: Path):
    for folder, dirs, names in os.walk(source):
        dirs[:] = sorted(name for name in dirs if not name.startswith(".") and name not in ("target", "vendor"))
        path = Path(folder) / "Cargo.toml"
        if "Cargo.toml" in names and not path.is_symlink():
            yield path


def _dependencies(manifest: dict) -> set[str]:
    tables = [manifest, manifest.get("workspace", {}), *manifest.get("target", {}).values()]
    return {value.get("package", name) if isinstance(value, dict) else name
            for table in tables for name, value in table.get("dependencies", {}).items()}


def _other_project(source: Path) -> bool:
    if (source / "Cargo.toml").is_file():
        return False
    if any((source / name).is_file() for name in _OTHER_ROOTS):
        return True
    return (any((source / name).is_file() for name in _MAKEFILES)
            and any(path.suffix.lower() in (".c", ".cc", ".cpp", ".cxx") for path in source.rglob("*")))


def project_root(source: Path) -> Path | None:
    if _other_project(source):
        return None
    found = []
    for path in _manifests(source):
        try:
            manifest = tomllib.loads(path.read_text(errors="replace"))
        except (tomllib.TOMLDecodeError, OSError):
            continue
        if _dependencies(manifest) & set(_ENGINES):
            found.append(path.parent)
    if not found:
        return None
    if (source / "Cargo.toml").is_file():
        return source
    return min(found, key=lambda folder: (len(folder.parts), folder.as_posix()))


def _closure(metadata: dict, package: str) -> set[str]:
    nodes = {node["id"]: node for node in metadata["resolve"]["nodes"]}
    seen, pending = set(), [package]
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        pending += [dependency["pkg"] for dependency in nodes[current]["deps"]
                    if any(kind["kind"] is None for kind in dependency.get("dep_kinds", [{"kind": None}]))]
    return seen


def select(metadata: dict) -> tuple[dict, str, str]:
    packages = {package["id"]: package for package in metadata["packages"]}
    root = Path(metadata["workspace_root"])
    found = []
    for member in metadata["workspace_members"]:
        package = packages[member]
        names = {packages[item]["name"] for item in _closure(metadata, member)}
        engine = "miniquad" if "miniquad" in names else "sdl2-sys" if "sdl2-sys" in names else None
        for target in package["targets"]:
            if engine and "bin" in target["kind"] and not target.get("required-features"):
                rank = (target["name"] != package.get("default_run"),
                        Path(package["manifest_path"]).parent != root,
                        target["name"] != package["name"])
                found.append((rank, package, target["name"], engine))
    if not found:
        raise ValueError("no Cargo program using macroquad, miniquad or sdl2 was found")
    best = min(rank for rank, *_ in found)
    chosen = [item[1:] for item in found if item[0] == best]
    if len(chosen) != 1:
        raise ValueError("expected one Cargo program, found " + ", ".join(sorted(name for _, name, _ in chosen)))
    return chosen[0]


def _tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        fallback = Path.home() / ".cargo/bin" / name
        if not fallback.is_file():
            raise ValueError(f"{name} not found: install Rust with rustup and 'rustup target add {TARGET}'")
        found = str(fallback)
    return found


def _environment(cargo: str, sysroot: Path, target: Path, api: int = 28) -> dict[str, str]:
    tools = sysroot.parent / "bin"
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join((str(Path(cargo).parent), env.get("PATH", "")))
    env.setdefault("RUSTUP_TOOLCHAIN", "stable")
    clang, clangxx = tools / f"{TARGET}{api}-clang", tools / f"{TARGET}{api}-clang++"
    if not clang.is_file():
        raise ValueError(f"NDK compiler not found: {clang}")
    variable = TARGET.replace("-", "_")
    env.update({f"CARGO_TARGET_{variable.upper()}_LINKER": str(clang), f"CC_{variable}": str(clang),
                f"CXX_{variable}": str(clangxx), f"AR_{variable}": str(tools / "llvm-ar"),
                "CARGO_TARGET_DIR": str(target)})
    return env


def _files(folder: Path):
    for base, dirs, names in os.walk(folder):
        dirs[:] = sorted(name for name in dirs if not name.startswith(".") and name != "target"
                         and not (Path(base) / name).is_symlink())
        for name in sorted(names):
            path = Path(base) / name
            if (name.startswith(".") or name.lower() in _BUILD_FILES or path.suffix.lower() == ".rs"
                    or path.is_symlink() or not path.is_file()):
                continue
            with path.open("rb") as stream:
                if not stream.read(4).startswith(_DESKTOP):
                    yield path


def copy_assets(folder: Path, destination: Path) -> None:
    for path in _files(folder):
        copy = destination / path.relative_to(folder)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, copy)


def _sources(folders: list[Path]) -> str:
    return "\n".join(path.read_text(errors="replace") for folder in folders for path in sorted(folder.rglob("*.rs"))
                     if path.is_file() and "target" not in path.relative_to(folder).parts)


def needs_network(metadata: dict, package: str) -> bool:
    used = _closure(metadata, package)
    packages = [item for item in metadata["packages"] if item["id"] in used]
    local = [Path(item["manifest_path"]).parent for item in packages if not item.get("source")]
    return bool({item["name"] for item in packages} & _NETWORK_CRATES or _NETWORK.search(_sources(local)))


def _identifier(name: str) -> str:
    return "org.fca.rust.g" + re.sub(r"[^a-z0-9]", "", name.lower())


def signed_char_patch(metadata: dict, folder: Path) -> list[str]:
    for package in metadata["packages"]:
        crate = Path(package["manifest_path"]).parent
        affected = crate / "src/sdl2/gfx/primitives.rs"
        if package["name"] != "sdl2" or not affected.is_file() or "as *mut i8" not in affected.read_text():
            continue
        shutil.copytree(crate, folder)
        patched = folder / "src/sdl2/gfx/primitives.rs"
        patched.write_text(patched.read_text().replace("as *mut i8", "as *mut _"))
        manifest = folder / "Cargo.toml"
        manifest.write_text(re.sub(r'(?m)^path\s*=\s*"sdl2-sys"\s*\n|path\s*=\s*"sdl2-sys"\s*,?\s*', "",
                                   manifest.read_text()))
        return ["--config", f"patch.crates-io.sdl2.path={json.dumps(str(folder))}"]
    return []


def _quad_java(metadata: dict, package: str, folder: Path) -> list[Path]:
    miniquad = next(Path(item["manifest_path"]).parent for item in metadata["packages"] if item["name"] == "miniquad")
    written = []
    for name, target in (("MainActivity.java", folder / "MainActivity.java"),
                         ("QuadNative.java", folder / "quad_native/QuadNative.java")):
        original = miniquad / "java" / name
        if not original.is_file():
            raise ValueError(f"this miniquad version has no {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        text = original.read_text().replace("TARGET_PACKAGE_NAME", package).replace("LIBRARY_NAME", "main")
        target.write_text(text.replace(_RESIZE, _RESIZE + "\n        " + _RESIZE))
        written.append(target)
    return written


def _quad_manifest(package: str, label: str, permissions: str) -> str:
    return (_manifest_xml(package, label, permissions, "sensorLandscape", False)
            .replace(f"{package}.FcaSDLActivity", f"{package}.MainActivity")
            .replace('      <meta-data android:name="android.app.lib_name" android:value="main" />', "")
            .replace("Theme.Material.NoActionBar", "Theme.Material.NoActionBar.Fullscreen"))


def package(source: Path, output: Path, jobs: int, *, data=(), env=(), touch: Path | None = None,
            marker: str | None = None, arguments=()) -> Path:
    root = project_root(source)
    deps = Path(os.environ.get("FCA_DEPS", Path.home() / "fca-deps")).resolve()
    sysroot = Path(os.environ.get("NDK_SYSROOT", deps / "ndk/sysroot")).resolve()
    platform_jar = Path(os.environ.get("ANDROID_JAR", deps / "android.jar")).resolve()
    cargo = _tool("cargo")
    work = output / "rust"
    if work.exists():
        raise ValueError(f"output already used: {work}")
    project, native_dir, assets = work / "android", work / "android/libs", work / "android/assets"
    for folder in (native_dir, assets, project / "classes", project / "dex", project / "objects"):
        folder.mkdir(parents=True)
    copy = work / "source"
    shutil.copytree(source, copy, symlinks=True, ignore=shutil.ignore_patterns(".git", "target"))
    root = copy / root.relative_to(source)
    environment = _environment(cargo, sysroot, work / "target")

    with (work / "package.log").open("w") as log:
        def run(*command, cwd=None, env=None) -> None:
            if subprocess.run([str(part) for part in command], cwd=cwd, env=env, stdout=log,
                              stderr=subprocess.STDOUT).returncode:
                raise ValueError(f"{Path(command[0]).name} failed, see {work / 'package.log'}")

        described = subprocess.run([cargo, "metadata", "--format-version", "1", "--filter-platform", TARGET],
                                   cwd=root, env=environment, stdout=subprocess.PIPE, stderr=log, text=True)
        if described.returncode:
            raise ValueError(f"cargo metadata failed, see {work / 'package.log'}")
        metadata = json.loads(described.stdout)
        crate, program, engine = select(metadata)
        crate_dir = Path(crate["manifest_path"]).parent
        if engine == "miniquad" and (data or env or touch or marker or arguments):
            raise ValueError("--data, --env, --touch, --import-data and --arg do not apply to macroquad projects")

        def compile_c(name: str, text: str) -> Path:
            unit = project / "objects" / f"{name}.c"
            unit.write_text(text)
            run("clang", f"--target={TARGET}28", f"--sysroot={sysroot}", "-fPIC", "-O2", "-c", unit, "-o",
                unit.with_suffix(".o"))
            return unit.with_suffix(".o")

        objects = [compile_c("fca_log", _stdio_log_source())]
        search, flags = [], ["-shared", "-Wl,-z,defs", "-Wl,-z,max-page-size=16384"]
        if engine == "miniquad":
            objects += [compile_c("fca_entry", _QUAD_ENTRY), compile_c("fca_assets", _ASSET_PATHS)]
            flags += ["-Wl,--wrap=AAssetManager_open", "-landroid"]
        else:
            node = next(node for node in metadata["resolve"]["nodes"]
                        if node["id"] == next(item["id"] for item in metadata["packages"] if item["name"] == "sdl2"))
            features = set(node["features"])
            sdl = recipes.build("sdl2", sysroot, native.Configuration)
            prefixes = [sdl] + [recipes.build(f"sdl2_{name}", sysroot, native.Configuration)
                                for name in _SATELLITES if name in features]
            search = [prefix / "lib" for prefix in prefixes]
            libraries = [f"-lSDL2_{name}" for name in _SATELLITES if name in features]
            if "gfx" in features:
                libraries.append("-lSDL2_gfx")
                gfx = Path(os.environ.get("GFX_LIB", deps / "build/native/gfx-build/libSDL2_gfx.a"))
                if not gfx.is_file():
                    raise ValueError(f"SDL2_gfx not found: set GFX_LIB ({gfx})")
                shutil.copy2(gfx, project / "objects/libSDL2_gfx.a")
                search.append(project / "objects")
            objects += [compile_c("fca_entry", sdlapk.entry_source(tuple(env))),
                        compile_c("fca_screen", "#define FCA_ORIENT 1\n" + sdlapk._SCREEN)]
            flags += [*sdlapk._SCREEN_WRAPS, "-Wl,-u,SDL_main"]
        flags += [*map(str, objects), "-llog"]
        if engine != "miniquad":
            flags += [*libraries, "-lSDL2", "-lm"]

        patch = signed_char_patch(metadata, work / "sdl2")
        link = [part for flag in flags for part in ("-C", f"link-arg={flag}")]
        link += [part for folder in search for part in ("-L", f"native={folder}")]
        run(cargo, "rustc", "--release", "--target", TARGET, "-p", crate["name"], "--bin", program, "-j", jobs,
            *patch, "--", *link, cwd=root, env=environment)
        built = work / "target" / TARGET / "release" / program
        library = native_dir / "libmain.so"
        shutil.copy2(built, library)
        for folder in search:
            qtapk.bundle_needed(native_dir, folder)
        needed = subprocess.run(["llvm-readelf", "-d", str(library)], check=True, text=True,
                                capture_output=True).stdout
        if "libc++_shared.so" in needed or len(list(native_dir.glob("*.so"))) > 1:
            shutil.copy2(sysroot / f"usr/lib/{TARGET}/libc++_shared.so", native_dir)

        identifier = _identifier(program)
        java = project / "java" / identifier.replace(".", "/")
        java.mkdir(parents=True)
        permissions = ('  <uses-permission android:name="android.permission.INTERNET" />\n'
                       if needs_network(metadata, crate["id"]) else "")
        data_root = assets if engine == "miniquad" else assets / "fca-data"
        copy_assets(root, data_root)
        if crate_dir != root:
            copy_assets(crate_dir, data_root)
        for extra in data:
            shutil.copytree(extra, data_root, dirs_exist_ok=True)
        if engine == "miniquad":
            for name in re.findall(r'set_pc_assets_folder\s*\(\s*"([^"]+)"', _sources([crate_dir])):
                folder = (crate_dir / name).resolve()
                if folder.is_dir() and folder.is_relative_to(root.resolve()):
                    copy_assets(folder, assets)
            sources = _quad_java(metadata, identifier, java)
            manifest_text = _quad_manifest(identifier, program, permissions)
        else:
            shutil.copy2(sdl / "lib/libSDL2.so", native_dir)
            overrides = ""
            if arguments:
                values = ", ".join(json.dumps(value) for value in arguments)
                overrides += f"\n    @Override protected String[] getArguments() {{ return new String[] {{{values}}}; }}\n"
            pad_line = ("        if (mSurface != null) addContentView(new FcaTouchPad(this, mSurface),\n"
                        "                new android.view.ViewGroup.LayoutParams(-1, -1));\n") if touch else ""
            overrides += ("\n    @Override protected void onCreate(android.os.Bundle state) {\n"
                          "        super.onCreate(state);\n" + sdlapk._IMMERSIVE + pad_line + "    }\n")
            if touch:
                pad = (Path(__file__).parent / "jmert/org/fca/jme/FcaTouchPad.java").read_text()
                pad = pad.replace("key = code == KeyEvent.KEYCODE_ESCAPE ? KeyEvent.KEYCODE_BACK : code;",
                                  "key = code;")
                (java / "FcaTouchPad.java").write_text(pad.replace("package org.fca.jme;", f"package {identifier};"))
                shutil.copy2(touch, assets / "fca-touch.json")
            (java / "FcaSDLActivity.java").write_text(
                f"package {identifier};\npublic class FcaSDLActivity extends org.libsdl.app.SDLActivity {{{overrides}}}\n")
            (java / "FcaLauncherActivity.java").write_text(sdlapk.launcher_source(identifier, marker))
            sources = [*sorted((sdl.parent / "src/android-project/app/src/main/java").rglob("*.java")),
                       *sorted(java.glob("*.java"))]
            manifest_text = (_manifest_xml(identifier, program, permissions, "sensorLandscape", True)
                             .replace("Theme.Material.NoActionBar", "Theme.Material.NoActionBar.Fullscreen"))

        for shared in native_dir.glob("*.so"):
            run("llvm-strip", "--strip-unneeded", shared)
        manifest = project / "AndroidManifest.xml"
        manifest.write_text(manifest_text.replace('minSdkVersion="24"', 'minSdkVersion="28"')
                            .replace("<application ", '<application android:extractNativeLibs="true" '))
        run("javac", "--release", "11", "-classpath", platform_jar, "-d", project / "classes", *sources)
        run("d8", "--min-api", "28", "--lib", platform_jar, "--output", project / "dex",
            *sorted((project / "classes").rglob("*.class")))
        apk = output / f"{program}.apk"
        qtapk.assemble(run, project, apk, manifest, platform_jar, project / "dex", native_dir, assets)
    print(f"package: {identifier}")
    return apk
