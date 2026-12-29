"""Build single-program Allegro 5 sources with the SDL2 Android runtime."""
import json
import re
import shutil
from pathlib import Path

from . import native, sdlapk

_PORT = Path(__file__).parent / "ports/allegro"
_UNITS = {".c", ".cpp", ".cc", ".cxx"}
_HEADERS = {".h", ".hpp", ".hh", ".hxx", ".inc", ".inl"}
_SKIP = {"build", "tests", "test", "examples", "cmake-build-debug", "out", "node_modules"}
_ASSETS = set("png jpg jpeg bmp gif webp tga ttf otf wav ogg mp3 txt json csv xml ini cfg dat bin map lvl".split())
_INCLUDE = re.compile(r'^\s*#\s*include\s*[<"]allegro5/allegro(?:_\w+)?\.h[>"]', re.M)


def files(root):
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(p.startswith(".") or p.lower() in _SKIP for p in rel.parts):
            continue
        if not path.is_symlink() and path.is_file():
            yield rel


def detects(root: Path) -> bool:
    return any(_INCLUDE.search((root / p).read_text(errors="replace"))
               for p in files(root) if p.suffix.lower() in _UNITS | _HEADERS)


def prepare(root: Path, project: Path, data: Path) -> None:
    project.mkdir(parents=True)
    data.mkdir(parents=True)
    shutil.copytree(_PORT, project / "runtime")
    units, included, includes = set(), set(), {Path("game")}
    packages = ["SDL2"]
    code = []
    for rel in files(root):
        ext = rel.suffix.lower()
        if ext in _UNITS | _HEADERS:
            if not re.fullmatch(r"[\w ./+-]+", rel.as_posix()):
                raise ValueError(f"unsupported source path: {rel}")
            path = project / "game" / rel
            text = (root / rel).read_text(errors="replace")
            code.append(text)
            if ext in _UNITS:
                units.add(path.resolve())
            else:
                includes.add(Path("game") / rel.parent)
            for name in re.findall(r'^\s*#\s*include\s*"([^"]+)"', text, re.M):
                included.add((path.parent / name).resolve())
        elif ext[1:] in _ASSETS and rel.name.lower() != "cmakelists.txt":
            path = data / rel
        else:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / rel, path)
    sources = sorted(p.relative_to(project.resolve()) for p in units - included)
    if not sources:
        raise ValueError("Allegro 5 needs a C or C++ translation unit")
    text = "\n".join(code)
    if re.search(r'allegro_image\.h|\bal_load_bitmap\b', text):
        packages.append("SDL2_image")
    if re.search(r'allegro_(font|ttf)\.h|\bal_load_ttf_font\b', text):
        packages.append("SDL2_ttf")
    name = "al" + re.sub("[^a-z0-9]", "", root.name.lower())[:48]
    if name.endswith(("test", "tests")):
        name += "game"
    lines = ["cmake_minimum_required(VERSION 3.16)", f"project({name} LANGUAGES C CXX)",
             *(f"find_package({p} CONFIG REQUIRED)" for p in packages),
             f"add_executable({name} runtime/bridge.c", *(f'  "{p}"' for p in sources), ")",
             f"target_include_directories({name} PRIVATE runtime", *(f'  "{p}"' for p in sorted(includes)), ")",
             f"target_compile_definitions({name} PRIVATE SDL_MAIN_HANDLED " +
             " ".join("FCA_" + p.upper() for p in packages[1:]) + ")",
             f"target_compile_options({name} PRIVATE -fPIC -fcommon)",
             f"target_link_libraries({name} PRIVATE " + " ".join(f"{p}::{p}" for p in packages) + " m)"]
    (project / "CMakeLists.txt").write_text("\n".join(lines) + "\n")


def build(source, output, *, jobs, touch=None, env=(), marker=None, data=()):
    project, assets = output / "allegro", output / "resources"
    if output.exists() and any(output.iterdir()):
        raise ValueError(f"Allegro needs an empty output directory: {output}")
    prepare(source, project, assets)
    sysroot = native.ndk_sysroot()
    report = native.survey(project, output, jobs=jobs, sysroot=sysroot)
    if not report["configured"]:
        raise ValueError(f"Allegro configuration failed, see {output / 'survey.json'}")
    if report.get("compiled") != report.get("units"):
        raise ValueError(f"Allegro compilation failed, see {output / 'build.log'}")
    apk = sdlapk.package(output / "build", output, sysroot, (assets, *data), touch, env, marker, internet=False)
    report["apk"] = str(apk)
    (output / "survey.json").write_text(json.dumps(report, indent=2) + "\n")
    return apk
