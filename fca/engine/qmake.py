from __future__ import annotations

import posixpath
import re
import shutil
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from fca.engine.native import survey

_COMPONENTS = {
    "core": "Core", "gui": "Gui", "widgets": "Widgets", "network": "Network", "xml": "Xml", "sql": "Sql",
    "printsupport": "PrintSupport", "concurrent": "Concurrent", "opengl": "OpenGL OpenGLWidgets",
    "openglwidgets": "OpenGLWidgets", "svg": "Svg", "svgwidgets": "SvgWidgets", "multimedia": "Multimedia",
    "multimediawidgets": "MultimediaWidgets", "qml": "Qml", "quick": "Quick", "quickwidgets": "QuickWidgets",
    "quickcontrols2": "QuickControls2", "websockets": "WebSockets", "uitools": "UiTools",
}
_TRUE_SCOPES = {"android", "unix", "!win32", "!macx", "!mac", "greaterThan(QT_MAJOR_VERSION, 4)",
                "greaterThan(QT_MAJOR_VERSION, 5)"}
_STATEMENT = re.compile(r"^([A-Za-z_][\w.]*)\s*(\+=|-=|\*=|=)\s*(.*)$")
_SCOPE = re.compile(r"^((?:[!\w]+(?:\([^()]*\))?\s*[:|]\s*)*[!\w]+(?:\([^()]*\))?)\s*(:(?!:)|\{)\s*(.*)$")


def parse(text: str) -> dict[str, list[str]]:
    text = re.sub(r"\\[ \t]*\n", " ", re.sub(r"#[^\n]*", "", text.replace("\r\n", "\n")))
    values: dict[str, list[str]] = {"QT": ["core", "gui"]}
    blocks: list[bool] = []
    pending = [line.strip() for line in text.split("\n")]
    while pending:
        line = pending.pop(0)
        if line.startswith("}"):
            if blocks:
                blocks.pop()
            if rest := line[1:].strip():
                pending.insert(0, rest)
            continue
        if line.startswith("else"):
            if line.endswith("{"):
                blocks.append(False)
            continue
        active = all(blocks)
        if not _STATEMENT.match(line) and (scope := _SCOPE.match(line)):
            conditions = [item.strip() for item in re.split(r":(?![^()]*\))", scope[1])]
            holds = all(item in _TRUE_SCOPES for item in conditions)
            if scope[2] == "{":
                blocks.append(holds)
                if scope[3]:
                    pending.insert(0, scope[3])
                continue
            if scope[3].endswith("{"):
                pending.insert(0, f"{conditions[-1]} {{")
                blocks.append(holds)
                continue
            if not holds:
                continue
            line = scope[3]
        closing = line.endswith("}") and "{" not in line
        statement = _STATEMENT.match(line[:-1].strip() if closing else line)
        if closing:
            pending.insert(0, "}")
        if not statement or not active:
            continue
        name, operator, rest = statement.groups()
        words = [quoted or plain for quoted, plain in re.findall(r'"([^"]*)"|(\S+)', rest)]
        if operator == "=":
            values[name] = words
        elif operator == "-=":
            values[name] = [word for word in values.get(name, []) if word not in words]
        else:
            values.setdefault(name, []).extend(words)
    return values


def projects(source: Path) -> list[Path]:
    found = []
    for path in sorted(source.rglob("*.pro")):
        relative = path.relative_to(source)
        if (path.is_symlink() or not path.is_file()
                or any(part.startswith(".") or part.lower() in ("test", "tests", "examples") for part in relative.parts[:-1])):
            continue
        values = parse(path.read_text(errors="replace"))
        if values.get("SOURCES") and values.get("TEMPLATE", ["app"]) == ["app"] and "testlib" not in values["QT"]:
            found.append(path)
    return found


def detects(source: Path) -> bool:
    return not (source / "CMakeLists.txt").is_file() and len(projects(source)) == 1


def _paths(source: Path, directory: str, words: list[str]) -> list[str]:
    result = []
    for word in words:
        word = re.sub(r"\$\$(?:PWD|_PRO_FILE_PWD_|\{PWD\}|\{_PRO_FILE_PWD_\})", ".", word).replace("\\", "/")
        path = posixpath.normpath(posixpath.join(directory, word))
        if "$" in path or path.startswith(("/", "..")):
            continue
        matches = [item.relative_to(source).as_posix() for item in sorted(source.glob(path))] if "*" in path else [path]
        result += [item for item in matches if (source / item).exists() and _own(source, item)]
    return list(dict.fromkeys(result))


def _own(source: Path, name: str) -> bool:
    root = source.resolve()
    return (root / name).resolve() == root / posixpath.normpath(name)


def _check_resources(source: Path, name: str) -> None:
    try:
        tree = ElementTree.parse(source / name)
    except ElementTree.ParseError as error:
        raise ValueError(f"invalid resource file {name}: {error}") from error
    root = source.resolve()
    for element in tree.iter():
        if element.tag.rsplit("}", 1)[-1] != "file":
            continue
        entry = element.text or ""
        for written in (entry, entry.strip()):
            target = root / posixpath.dirname(name) / written
            if not target.resolve().is_relative_to(root):
                raise ValueError(f"{name} takes a file from outside the project: {written}")


def _quoted(path: str) -> str:
    if re.search(r'[";$\\\n]', path):
        raise ValueError(f"unsupported file name: {path}")
    return f'"${{CMAKE_CURRENT_SOURCE_DIR}}/{path}"'


def cmake_lists(source: Path, project: Path) -> str:
    values = parse(project.read_text(errors="replace"))
    directory = project.parent.relative_to(source).as_posix()
    unknown = sorted(set(values["QT"]) - set(_COMPONENTS))
    if unknown:
        raise ValueError(f"unsupported Qt modules in {project.name}: {', '.join(unknown)}")
    components = list(dict.fromkeys(name for word in values["QT"] for name in _COMPONENTS[word].split()))
    sources = _paths(source, directory, values["SOURCES"])
    if not sources:
        raise ValueError(f"no sources of {project.name} exist")
    extra = _paths(source, directory, [*values.get("HEADERS", []), *values.get("FORMS", []), *values.get("RESOURCES", [])])
    for resource in extra:
        if resource.lower().endswith(".qrc"):
            _check_resources(source, resource)
    includes = list(dict.fromkeys([directory, *_paths(source, directory, values.get("INCLUDEPATH", []))]))
    forms = list(dict.fromkeys(posixpath.dirname(name) or "." for name in extra if name.endswith(".ui")))
    name = next(iter(values.get("TARGET", [])), project.stem)
    name = re.sub(r"[^A-Za-z0-9_-]", "_", project.stem if "$" in name else name)
    name = name if name[:1].isalpha() else f"app_{name}"
    standard = 20 if "c++20" in values.get("CONFIG", []) or "c++2a" in values.get("CONFIG", []) else 17
    defines = [item for item in values.get("DEFINES", []) if re.fullmatch(r"[A-Za-z_]\w*(=[\w.]*)?", item)]
    lines = ["cmake_minimum_required(VERSION 3.16)", "project(fcaqmake CXX C)",
             f"set(CMAKE_CXX_STANDARD {standard})",
             "set(CMAKE_AUTOMOC ON)", "set(CMAKE_AUTOUIC ON)", "set(CMAKE_AUTORCC ON)",
             f"find_package(Qt6 REQUIRED COMPONENTS {' '.join(components)})"]
    if forms:
        lines.append(f"set(CMAKE_AUTOUIC_SEARCH_PATHS {' '.join(map(_quoted, forms))})")
    lines.append(f"add_executable({name} {' '.join(map(_quoted, [*sources, *extra]))})")
    lines.append(f"target_include_directories({name} PRIVATE {' '.join(map(_quoted, includes))})")
    if defines:
        lines.append(f"target_compile_definitions({name} PRIVATE {' '.join(defines)})")
    lines.append(f"target_link_libraries({name} PRIVATE {' '.join(f'Qt6::{item}' for item in components)})")
    return "\n".join(lines) + "\n"


def package(source: Path, output: Path, jobs: int) -> Path:
    found = projects(source)
    if len(found) != 1:
        raise ValueError(f"expected one qmake application, found {len(found)}")
    text = cmake_lists(source, found[0])
    staged = output / "qmake-project"
    if staged.exists():
        raise ValueError(f"output already used: {staged}")
    shutil.copytree(source, staged, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    for path in staged.rglob("*"):
        if path.is_symlink():
            path.unlink()
    (staged / "CMakeLists.txt").write_text(text)
    report = survey(staged, output, jobs=jobs, apk=True)
    if not report.get("apk"):
        raise ValueError(f"no APK: CMake did not configure, see {output / 'survey.json'}")
    return Path(report["apk"])
