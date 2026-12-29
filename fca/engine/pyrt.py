"""Python, pygame and SDL2 for Android, built from official releases pinned by SHA256."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

PYTHON_VERSION = "3.14"
API = 24
_PYPI = "https://files.pythonhosted.org/packages/"
_SDL = "https://github.com/libsdl-org/"
ARCHIVES = {
    "pydantic_core": (_PYPI + "71/70/23b021c950c2addd24ec408e9ab05d59b035b39d97cdc1130e1bce647bb6/"
                      "pydantic_core-2.41.5.tar.gz",
                      "08daa51ea16ad373ffd5e7606252cc32f07bc72b28284b6bc9c6df804816476e"),
    "python": ("https://www.python.org/ftp/python/3.14.11/python-3.14.11-aarch64-linux-android.tar.gz",
               "7d4ee7897a964d7045a4f0938d19491583a5e747165d69ad25dfa038189e8ab4"),
    "pygame": ("https://files.pythonhosted.org/packages/source/p/pygame-ce/pygame_ce-2.5.9.tar.gz",
               "3c5fc2def54d7efa57cdbfb8ab00db8f36625d3fc24240aa25798bdaab04b1d0"),
    "sdl2": (_SDL + "SDL/releases/download/release-2.32.10/SDL2-2.32.10.tar.gz",
             "5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165"),
    "sdl2_image": (_SDL + "SDL_image/releases/download/release-2.8.12/SDL2_image-2.8.12.tar.gz",
                   "393f5efb50536ec13ca4f4affb69cc9966d3c3f969e6c5e701faddf9f9785381"),
    "sdl2_mixer": (_SDL + "SDL_mixer/releases/download/release-2.8.2/SDL2_mixer-2.8.2.tar.gz",
                   "938dff531d00ace2296557a6599abe6f34599e2f34f0a4a08a397e2ccac8b8f7"),
    "sdl2_ttf": (_SDL + "SDL_ttf/releases/download/release-2.24.0/SDL2_ttf-2.24.0.tar.gz",
                 "0b2bf1e7b6568adbdbc9bb924643f79d9dedafe061fa1ed687d1d9ac4e453bfd"),
    "freetype": ("https://download.savannah.gnu.org/releases/freetype/freetype-2.14.1.tar.xz",
                 "32427e8c471ac095853212a37aef816c60b42052d4d9e48230bab3bdf2936ccc"),
}
WHEELS = {
    "pydantic": (_PYPI + "5a/87/b70ad306ebb6f9b585f114d0ac2137d792b48be34d732d60e597c2f8465a/"
                 "pydantic-2.12.5-py3-none-any.whl",
                 "e561593fccf61e8a20fc46dfc2dfe075b8be7d0188df33f221ad1f0139180f9d",
                 ("pydantic_core", "annotated_types", "typing_inspection")),
    "typing_inspection": (_PYPI + "dc/9b/47798a6c91d8bdb567fe2698fe81e0c6b7cb7ef4d13da4114b41d239f65d/"
                          "typing_inspection-0.4.2-py3-none-any.whl",
                          "4ed1cacbdc298c220f1bd249ed5287caa16f34d44ef4e9c3d0cbad5b521545e7", ("typing_extensions",)),
    "annotated_types": (_PYPI + "78/b6/6307fbef88d9b5ee7421e68d78a9f162e0da4900bc5f5793f6d3d0e34fb8/"
                        "annotated_types-0.7.0-py3-none-any.whl",
                        "1f02e8b43a8fbbc3f3e0d4f0f4bfc8131bcb4eebe8849b8e5c773f3a1c582a53", ()),
    "freegames": (_PYPI + "b9/22/3da53ac5d408c88ce53c589eb5a7a0e18cccdd6a8b0be40616635db18ca3/"
                  "freegames-2.5.3-py3-none-any.whl",
                  "ab5a34298d36226cd286398c6589577ec19a4709d368006c37d9a2acca1d98c1", ()),
    "loguru": (_PYPI + "0c/29/0348de65b8cc732daa3e33e67806420b2ae89bdce2b04af740289c5c6c8c/loguru-0.7.3-py3-none-any.whl",
               "31a33c10c8e1e10422bfd431aeb5d351c7cf7fa671e3c4df004162264b28220c", ()),
    "numpy": (_PYPI + "58/26/2a334a14fd138a70976ebc993f5c747d54ffa6db5590a4a86aca3bb44b06/"
              "numpy-2.6.0-cp314-cp314-android_24_arm64_v8a.whl",
              "e7ca67e18331d800bae6414d945db97617af1df4f6cc2de65ef550771cad80b8", ()),
    "typing_extensions": (_PYPI + "18/67/36e9267722cc04a6b9f15c7f3441c2363321a3ea07da7ae0c0707beb2a9c/"
                          "typing_extensions-4.15.0-py3-none-any.whl",
                          "f0fa19c6845758ab08074a0cfa8b7aecb71c999ca73d62883bc25cc018c4e548", ()),
}
MODULES = {
    "base": "base.c", "color": "color.c", "constants": "constants.c", "display": "display.c", "event": "event.c",
    "key": "key.c", "mouse": "mouse.c", "rect": "rect.c pgcompat_rect.c", "rwobject": "rwobject.c",
    "surface": "surface.c alphablit.c surface_fill.c simd_blitters_sse2.c simd_blitters_avx2.c "
               "simd_surface_fill_sse2.c simd_surface_fill_avx2.c",
    "surflock": "surflock.c", "time": "time.c", "joystick": "joystick.c", "draw": "draw.c", "image": "image.c",
    "transform": "transform.c simd_transform_sse2.c simd_transform_avx2.c rotozoom.c scale2x.c scale_mmx.c",
    "mask": "mask.c bitmask.c", "bufferproxy": "bufferproxy.c", "pixelarray": "pixelarray.c", "math": "math.c",
    "pixelcopy": "pixelcopy.c", "newbuffer": "newbuffer.c", "system": "system.c", "geometry": "geometry.c",
    "window": "window.c", "_render": "render.c", "gfxdraw": "gfxdraw.c SDL_gfx/SDL_gfxPrimitives.c",
    "imageext": "imageext.c", "font": "font.c", "mixer": "mixer.c", "mixer_music": "music.c",
    "_freetype": "_freetype.c freetype/ft_cache.c freetype/ft_wrap.c freetype/ft_render.c freetype/ft_render_cb.c "
                 "freetype/ft_layout.c freetype/ft_unicode.c",
}
_LINKS = {"imageext": ("-lSDL2_image",), "font": ("-lSDL2_ttf",), "mixer": ("-lSDL2_mixer",),
          "mixer_music": ("-lSDL2_mixer",)}
_SKIP = {"test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "site-packages", "__pycache__",
         "pydoc_data", "docs", "examples", "__pyinstaller", "__briefcase"}


_RELATIVE = "if (*file == '/') {"
_CURRENT = "if (*file == '/' || *mode == 'w' || *mode == 'a' || access(file, F_OK) == 0) {"


def open_from_current_folder(sdl: Path) -> None:
    """Desktop programs name their files relative to their folder; SDL on Android looks in internal storage."""
    path = sdl / "src/file/SDL_rwops.c"
    text = path.read_text()
    if _CURRENT in text:
        return
    if _RELATIVE not in text:
        raise ValueError("unexpected SDL_rwops.c: cannot make relative paths work")
    path.write_text("#include <unistd.h>\n" + text.replace(_RELATIVE, _CURRENT, 1))


@dataclass
class Runtime:
    folder: Path
    sdl_library: Path
    sdl_include: Path
    sdl_java: Path
    python_include: Path


def cache() -> Path:
    return Path(os.environ.get("FCA_DEPS", Path.home() / "fca-deps")) / "python-android"


def fetch(url: str, digest: str, folder: Path) -> Path:
    target = folder / url.rsplit("/", 1)[1]
    if not target.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        urllib.request.urlretrieve(url, partial)
        partial.replace(target)
    if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
        target.unlink()
        raise ValueError(f"SHA256 mismatch for {url}")
    return target


def _unpack(name: str, root: Path) -> Path:
    target = root / "src" / name
    marker = root / "src" / f".{name}"
    if marker.is_file():
        return target
    shutil.rmtree(target, ignore_errors=True)
    with tarfile.open(fetch(*ARCHIVES[name], root / "downloads")) as archive:
        archive.extractall(target, filter="data")
    marker.touch()
    return target


def _source(name: str, root: Path) -> Path:
    folders = [path for path in _unpack(name, root).iterdir() if path.is_dir()]
    if len(folders) != 1:
        raise ValueError(f"unexpected layout in the {name} archive")
    return folders[0]


def build(ndk: Path, jobs: int = 2) -> Runtime:
    root = cache().resolve()
    root.mkdir(parents=True, exist_ok=True)
    toolchain = Path(ndk) / "toolchains/llvm/prebuilt/linux-x86_64/bin"
    prefix, out, done = root / "prefix", root / "runtime", root / "ready-2"
    python = _unpack("python", root) / "prefix"
    sdl = _source("sdl2", root)
    open_from_current_folder(sdl)
    result = Runtime(out, out / "libs" / "libSDL2.so", prefix / "include" / "SDL2",
                     sdl / "android-project/app/src/main/java", python / "include" / f"python{PYTHON_VERSION}")
    if done.is_file():
        return result
    with (root / "build.log").open("w") as log:
        def run(*command) -> None:
            if subprocess.run([str(part) for part in command], stdout=log, stderr=subprocess.STDOUT).returncode:
                raise ValueError(f"cannot build the Python runtime, see {log.name}")

        def cmake(name: str, source: Path, *settings: str) -> None:
            folder = root / "build" / name
            run("cmake", "-S", source, "-B", folder, f"-DCMAKE_TOOLCHAIN_FILE={ndk}/build/cmake/android.toolchain.cmake",
                "-DANDROID_ABI=arm64-v8a", f"-DANDROID_PLATFORM=android-{API}", "-DCMAKE_BUILD_TYPE=Release",
                f"-DCMAKE_INSTALL_PREFIX={prefix}", f"-DCMAKE_FIND_ROOT_PATH={prefix}",
                f"-DCMAKE_PREFIX_PATH={prefix}", "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
                "-DCMAKE_POLICY_VERSION_MINIMUM=3.5", *(f"-D{setting}" for setting in settings))
            run("cmake", "--build", folder, "-j", jobs)
            run("cmake", "--install", folder)

        shared = "BUILD_SHARED_LIBS=ON"
        cmake("sdl2", sdl, shared, "SDL_STATIC=OFF")
        cmake("freetype", _source("freetype", root), "BUILD_SHARED_LIBS=OFF", "FT_DISABLE_HARFBUZZ=ON",
              "FT_DISABLE_BROTLI=ON", "FT_DISABLE_BZIP2=ON", "FT_DISABLE_PNG=ON")
        cmake("sdl2_image", _source("sdl2_image", root), shared, "SDL2IMAGE_VENDORED=OFF", "SDL2IMAGE_SAMPLES=OFF",
              "SDL2IMAGE_AVIF=OFF", "SDL2IMAGE_JXL=OFF", "SDL2IMAGE_TIF=OFF", "SDL2IMAGE_WEBP=OFF")
        cmake("sdl2_mixer", _source("sdl2_mixer", root), shared, "SDL2MIXER_VENDORED=OFF", "SDL2MIXER_SAMPLES=OFF",
              "SDL2MIXER_OPUS=OFF", "SDL2MIXER_MOD=OFF", "SDL2MIXER_MIDI=OFF", "SDL2MIXER_WAVPACK=OFF",
              "SDL2MIXER_GME=OFF", "SDL2MIXER_FLAC_LIBFLAC=OFF", "SDL2MIXER_VORBIS=STB", "SDL2MIXER_MP3_MPG123=OFF")
        cmake("sdl2_ttf", _source("sdl2_ttf", root), shared, "SDL2TTF_VENDORED=OFF", "SDL2TTF_SAMPLES=OFF",
              "SDL2TTF_HARFBUZZ=OFF", "CMAKE_C_STANDARD_LIBRARIES=-lz -lm")

        shutil.rmtree(out, ignore_errors=True)
        libs = out / "libs"
        libs.mkdir(parents=True)
        for library in [*(python / "lib").glob("*.so"),
                        *(prefix / "lib" / f"lib{name}.so" for name in ("SDL2", "SDL2_image", "SDL2_mixer", "SDL2_ttf"))]:
            shutil.copy2(library, libs / library.name)
        shutil.copytree(python / "lib" / f"python{PYTHON_VERSION}", out / "python" / "lib" / f"python{PYTHON_VERSION}",
                        ignore=lambda folder, names: [n for n in names if n in _SKIP or n.startswith(("_test", "_xxtest", "config-"))])
        _pygame(_source("pygame", root), out / "site-packages" / "pygame", prefix, result.python_include,
                libs, toolchain, run)
    done.touch()
    return result


def _pygame(source: Path, target: Path, prefix: Path, python_include: Path, libs: Path, toolchain: Path, run) -> None:
    shutil.copytree(source / "src_py", target, ignore=lambda _d, names: [n for n in names if n in _SKIP or n == "meson.build"])
    version = source.name.rsplit("-", 1)[1].split(".")
    flags = ["-O2", "-fPIC", "-shared", "-DSDL2", "-D_REENTRANT", "-DNDEBUG", f"-DPG_MAJOR_VERSION={version[0]}",
             f"-DPG_MINOR_VERSION={version[1]}", f"-DPG_PATCH_VERSION={version[2]}", '-DPG_VERSION_TAG=""',
             f"-I{python_include}", f"-I{prefix / 'include' / 'SDL2'}", f"-I{prefix / 'include' / 'freetype2'}",
             f"-I{source / 'src_c'}", f"-I{source / 'src_c' / 'include'}"]
    for module, files in MODULES.items():
        links = list(_LINKS.get(module, ()))
        if module == "_freetype":
            links += [str(prefix / "lib" / "libfreetype.a"), "-lz"]
        run(toolchain / f"aarch64-linux-android{API}-clang", *flags, *(source / "src_c" / name for name in files.split()),
            "-o", target / f"{module}.so", f"-L{libs}", *links, "-lSDL2", f"-lpython{PYTHON_VERSION}", "-llog", "-lm",
            "-Wl,--no-undefined")


def _pydantic_core(folder: Path, ndk: Path, jobs: int) -> None:
    from fca.engine import rustapk
    root = cache().resolve()
    source = _source("pydantic_core", root)
    target = root / "build" / source.name
    target.mkdir(parents=True, exist_ok=True)
    config = target / "pyo3.txt"
    settings = (f"implementation=CPython\nversion={PYTHON_VERSION}\nshared=true\n"
                f"lib_name=python{PYTHON_VERSION}\nlib_dir={root / 'runtime/libs'}\npointer_width=64\n")
    if not config.is_file() or config.read_text() != settings:
        config.write_text(settings)
    cargo = rustapk._tool("cargo")
    sysroot = ndk / "toolchains/llvm/prebuilt/linux-x86_64/sysroot"
    env = rustapk._environment(cargo, sysroot, target, api=API)
    env.update(PYO3_CONFIG_FILE=str(config), CARGO_PROFILE_RELEASE_LTO="off", CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16")
    with (target / "build.log").open("w") as log:
        command = [cargo, "build", "--locked", "--release", "--target", rustapk.TARGET, "--lib", "-j", str(jobs)]
        if subprocess.run(command, cwd=source, env=env, stdout=log, stderr=subprocess.STDOUT).returncode:
            raise ValueError(f"cannot build pydantic_core, see {log.name}")
    package = folder / "pydantic_core"
    shutil.copytree(source / "python" / "pydantic_core", package)
    shutil.copy2(target / rustapk.TARGET / "release/lib_pydantic_core.so", package / "_pydantic_core.so")
    shutil.copy2(source / "LICENSE", package / "LICENSE")


def dependencies(names, folder: Path, ndk: Path, jobs: int) -> list[str]:
    installed = []

    def install(name):
        if name in installed:
            return
        installed.append(name)
        if name == "pydantic_core":
            _pydantic_core(folder, ndk, jobs)
            install("typing_extensions")
        else:
            url, digest, needs = WHEELS[name]
            with zipfile.ZipFile(fetch(url, digest, cache() / "downloads")) as archive:
                archive.extractall(folder)
            for need in needs:
                install(need)

    for name in names:
        if name in WHEELS or name == "pydantic_core":
            install(name)
        else:
            print(f"warning: {name} is not available for Android; the app will fail if it needs it")
    return installed
