from __future__ import annotations

import json
import os
import posixpath
import re
import shutil
from pathlib import Path

from fca.analysis.detect import analyze_project
from fca.analysis.programs import choice_note, choose_programs
from fca.engine import depends

_UNITS = {".c", ".cc", ".cpp", ".cxx"}
_HEADERS = {".h", ".hh", ".hpp", ".hxx", ".inl"}
_SATELLITES = ("image", "mixer", "ttf")
_INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*([<"])([^>"\n]+)[>"]', re.M)
_SDL2 = re.compile(r"(?:SDL2/)?SDL(?:_(?:image|mixer|ttf))?\.h")
_SDL1_ONLY = re.compile(r"\bSDL_(?:SetVideoMode|Flip|WM_SetCaption|UpdateRects?)\b")
_GLUT = re.compile(r"(?i)(?:GL|GLUT)/(?:free)?glut\.h")
_LITERAL = re.compile(r'"((?:[^"\\\n]|\\\\|\\.)+)"')
_GENERIC_NAMES = {"main", "game", "app", "program", "a", "output", "out"}
_SKIPPED_SUFFIXES = _UNITS | _HEADERS | {
    ".dll", ".exe", ".o", ".obj", ".lib", ".a", ".so", ".dylib", ".pdb", ".ilk", ".aps", ".rc", ".res", ".sln",
    ".vcxproj", ".filters", ".user", ".suo", ".mk", ".cmake", ".md",
}
_SKIPPED_NAMES = {"makefile", "gnumakefile", "meson.build", "cmakelists.txt", "readme.md", "license"}
_MAX_DATA = 512 * 1024 * 1024
_OWNED = ("project", "project-include", "data", "source")
_MARKER = ".fca-sdl"
_CXX20 = re.compile(r"#\s*include\s*<(?:ranges|span|format|concepts|numbers|bit)>|\bstd::(?:ranges|span|format|numbers)\b")
_CXX17 = re.compile(r"#\s*include\s*<(?:optional|variant|any|filesystem|string_view|charconv)>|\bif\s+constexpr\b"
                    r"|\bstd::(?:optional|variant|any|filesystem|string_view|byte|clamp|gcd|lcm)\b"
                    r"|\bauto\s*&{0,2}\s*\[\s*\w+\s*,|\[\[(?:nodiscard|maybe_unused|fallthrough)\]\]")


def _code_files(source: Path):
    for path in sorted(source.rglob("*")):
        if (path.suffix.lower() in _UNITS | _HEADERS and path.is_file() and not path.is_symlink()
                and ".git" not in path.relative_to(source).parts):
            yield path


def _unguarded_windows(text: str) -> bool:
    depth = 0
    for line in text.splitlines():
        line = line.strip()
        if re.match(r"#\s*if", line):
            depth += 1
        elif re.match(r"#\s*endif", line):
            depth = max(0, depth - 1)
        elif not depth and re.match(r'#\s*include\s*[<"](?:windows|windowsx|conio)\.h', line, re.I):
            return True
    return False


def cxx_standard(texts) -> int:
    texts = list(texts)
    if any(_CXX20.search(text) for text in texts):
        return 20
    return 17 if any(_CXX17.search(text) for text in texts) else 14


def describe(source: Path, program: str | None = None) -> dict | None:
    source = Path(source)
    if (source / "CMakeLists.txt").is_file():
        return None
    report = analyze_project(source, port=True)
    executables = [t for t in report["targets"] if t["type"] == "executable" and t["sources"]]
    targets = choose_programs(source, executables, program)
    if len(targets) != 1:
        return None
    texts = {path: path.read_text(errors="replace") for path in _code_files(source)}
    included = {name for text in texts.values() for _, name in _INCLUDE.findall(text)}
    glut = any(_GLUT.fullmatch(name) for name in included)
    sdl = any(_SDL2.fullmatch(name) for name in included)
    glfw = "GLFW/glfw3.h" in included
    if not sdl and not glut and not glfw:
        return None
    if any(_unguarded_windows(text) or _SDL1_ONLY.search(text) for text in texts.values()):
        return None
    target = targets[0]
    name = Path(target["name"]).name
    if name.lower() in _GENERIC_NAMES:
        name = source.name
    name = re.sub(r"[^A-Za-z0-9_-]", "_", name)
    return {
        "note": None if program else choice_note(target, executables),
        "name": name if name[:1].isalpha() else f"app_{name}",
        "sources": target["sources"],
        "include_dirs": target.get("include_dirs", []),
        "defines": target.get("defines", []),
        "satellites": [item for item in _SATELLITES
                       if any(posixpath.basename(header) == f"SDL_{item}.h" for header in included)],
        "sdl": sdl,
        "glut": glut,
        "glfw": glfw,
        "gl": glut or glfw or depends.uses_gl(source),
        "glu": "GL/glu.h" in included,
        "libraries": [name for recipe in depends.included(source) for name in depends.LINKS.get(recipe, ())],
        "keys": used_keys(texts.values()),
        "standard": cxx_standard(texts.values()),
    }


def _case_aliases(project: Path, include_dirs: list[str], generated: Path) -> None:
    files: dict[str, list[Path]] = {}
    for path in _code_files(project):
        files.setdefault(path.name.lower(), []).append(path)
    for path in list(_code_files(project)):
        text = path.read_text(errors="replace")
        for quote, written in _INCLUDE.findall(text):
            if quote != '"':
                continue
            normalized = written.replace("\\", "/")
            if any((base / written).is_file() for base in (path.parent, *(project / item for item in include_dirs))):
                continue
            tail = [part.lower() for part in Path(normalized).parts if part != ".."]
            if not tail:
                continue
            matches = [found for found in files.get(tail[-1], [])
                       if [part.lower() for part in found.relative_to(project).parts][-len(tail):] == tail]
            if len(matches) != 1:
                continue
            alias = (generated / written).resolve()
            if not alias.is_relative_to(generated.resolve()):
                continue
            alias.parent.mkdir(parents=True, exist_ok=True)
            alias.write_text(f'#include "{matches[0].resolve().as_posix()}"\n')


def data_root(source: Path, sources: list[str]) -> Path | None:
    literals = set()
    for path in _code_files(source):
        for literal in _LITERAL.findall(path.read_text(errors="replace")):
            relative = literal.replace("\\\\", "/")
            if 2 < len(relative) < 200 and "." in relative and "\\" not in relative and not relative.startswith("/"):
                literals.add(relative)
    bases = list(dict.fromkeys([source, *((source / name).parent for name in sources)]))

    def hits(base: Path) -> int:
        found = 0
        for literal in literals:
            path = base / literal
            try:
                found += (path.is_file() and path.suffix.lower() not in _UNITS | _HEADERS
                          and path.resolve().is_relative_to(source.resolve()))
            except OSError:
                continue
        return found

    best = max(bases, key=hits)
    return best if hits(best) else None


def stage_data(source: Path, destination: Path) -> None:
    units = [path.relative_to(source).as_posix() for path in _code_files(source) if path.suffix.lower() in _UNITS]
    if root := data_root(source, units):
        copy_data(root, destination)


def copy_data(root: Path, destination: Path) -> int:
    total = 0
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if (not path.is_file() or path.is_symlink() or any(part.startswith(".") for part in relative.parts)
                or path.suffix.lower() in _SKIPPED_SUFFIXES or path.name.lower() in _SKIPPED_NAMES):
            continue
        with path.open("rb") as stream:
            if stream.read(4) in (b"\x7fELF", b"MZ\x90\x00"):
                continue
        total += path.stat().st_size
        if total > _MAX_DATA:
            raise ValueError("the data next to the program is too large to package")
        (destination / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination / relative)
    return total


def touch_layout(keys: list[str]) -> dict | None:
    used = {"RETURN" if key.upper() == "ENTER" else key.upper() for key in keys}
    arrows = bool(used & {"UP", "DOWN", "LEFT", "RIGHT"})
    buttons = [{"key": android, "label": label} for name, android, label in
               (("SPACE", "SPACE", "SPACE"), ("RETURN", "ENTER", "ENTER")) if name in used]
    letters = sorted(key for key in used if len(key) == 1 and key.isascii() and key.isalpha())
    buttons += [{"key": key, "label": key} for key in letters][:6 - len(buttons)]
    top = [{"key": "ESCAPE", "label": "ESC"}] if "ESCAPE" in used else []
    if not arrows and not buttons and not top:
        return None
    return {"buttons": buttons, "top": top, "stick": arrows}


def used_keys(texts) -> list[str]:
    return sorted({key for text in texts for key in re.findall(r"\b(?:SDL(?:K|_SCANCODE)|GLFW_KEY)_(\w+)\b", text)})


def arrow_layout(source: Path) -> dict | None:
    layout = touch_layout(used_keys(path.read_text(errors="replace") for path in _code_files(source)))
    return layout if layout and layout["stick"] else None


def _quoted(path: str) -> str:
    if re.search(r'[";$\\\n]', path):
        raise ValueError(f"unsupported file name: {path}")
    return f'"{path}"'


def cmake_lists(info: dict, project: Path, generated: Path) -> str:
    cxx = any(Path(name).suffix.lower() != ".c" for name in info["sources"])
    lines = ["cmake_minimum_required(VERSION 3.16)", f"project(fcaapp {'C CXX' if cxx else 'C'})",
             f"set(CMAKE_CXX_STANDARD {info['standard']})",
             "add_compile_options(-w $<$<COMPILE_LANGUAGE:CXX>:-fno-strict-return> "
             "$<$<COMPILE_LANGUAGE:CXX>:-Wno-c++11-narrowing> $<$<COMPILE_LANGUAGE:CXX>:-Wno-register>\n"
             "    $<$<COMPILE_LANGUAGE:C>:-Wno-implicit-function-declaration> $<$<COMPILE_LANGUAGE:C>:-Wno-int-conversion>)"]
    libraries = []
    if info["sdl"]:
        lines.append("find_package(SDL2 REQUIRED)")
        libraries.append("SDL2::SDL2")
    for name in info["satellites"]:
        lines.append(f"find_package(SDL2_{name} REQUIRED)")
        libraries.append(f"SDL2_{name}::SDL2_{name}")
    if info.get("glfw"):
        lines.append("find_package(glfw3 REQUIRED)")
        libraries.append("glfw")
    libraries += info.get("libraries", [])
    if info.get("glu") and not info["glut"]:
        libraries += ["GLU", "GL", "m"]
    if info["glut"]:
        lines.append("find_package(GLUT REQUIRED)")
        libraries.append("glut")
    elif info["gl"]:
        libraries.append("GL")
    directories = [generated, project, *(project / item for item in info["include_dirs"])]
    lines.append(f"add_executable({info['name']} "
                 + " ".join(_quoted((project / name).as_posix()) for name in info["sources"]) + ")")
    lines.append(f"target_include_directories({info['name']} PRIVATE "
                 + " ".join(_quoted(path.as_posix()) for path in directories) + ")")
    defines = [item for item in info["defines"] if re.fullmatch(r"[A-Za-z_]\w*(=[\w.]*)?", item)
               and item.split("=")[0] not in ("_WIN32", "WIN32")]
    if defines:
        lines.append(f"target_compile_definitions({info['name']} PRIVATE {' '.join(defines)})")
    if libraries:
        lines.append(f"target_link_libraries({info['name']} {' '.join(libraries)})")
    return "\n".join(lines) + "\n"


def package(source: Path, output: Path, jobs: int, *, trust: bool = False, touch: Path | None = None, env: tuple[str, ...] = (),
            marker: str | None = None, data: tuple[Path, ...] = (), program: str | None = None) -> Path:
    from fca.engine.native import survey

    info = describe(source, program)
    if info is None:
        raise ValueError("not a plain SDL2 or GLUT program")
    if info["note"]:
        print(info["note"])
    output.mkdir(parents=True, exist_ok=True)
    if not (output / _MARKER).is_file():
        taken = [name for name in _OWNED if (output / name).exists() or (output / name).is_symlink()]
        if taken:
            raise ValueError(f"output already has {', '.join(taken)}: choose an empty --output folder")
        (output / _MARKER).touch()
    project, generated, assets = output / "project", output / "project-include", output / "data"
    for folder in (project, generated, assets):
        shutil.rmtree(folder, ignore_errors=True)
    generated.mkdir()
    shutil.copytree(source, project, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    for path in project.rglob("*"):
        if path.is_symlink():
            path.unlink()
    _case_aliases(project, info["include_dirs"], generated)
    copy_data(data_root(source, info["sources"]) or source, assets)
    final = output / "source"
    (project / "CMakeLists.txt").write_text(cmake_lists(info, final, generated))
    for alias in generated.rglob("*"):
        if alias.is_file():
            alias.write_text(alias.read_text().replace(project.resolve().as_posix() + "/", final.as_posix() + "/"))
    shutil.rmtree(final, ignore_errors=True)
    if touch is None and (layout := touch_layout(info["keys"])):
        touch = output / "touch.json"
        touch.write_text(json.dumps(layout, indent=2) + "\n")
    report = survey(project, output, jobs=jobs, apk=True, touch=touch, env=env, marker=marker,
                    data=(assets, *data), submodule_source=source if trust else None)
    if not report.get("apk"):
        raise ValueError(f"no APK: CMake did not configure, see {output / 'survey.json'}")
    return Path(report["apk"])
