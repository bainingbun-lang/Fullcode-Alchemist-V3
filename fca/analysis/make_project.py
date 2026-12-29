from __future__ import annotations

import re
import shlex

from fca.analysis.make_objects import resolve_make_objects
from fca.analysis.make_programs import find_make_programs
from fca.analysis.make_variables import expand_make_variables

_FLAG_SUFFIXES = ("CPPFLAGS", "CFLAGS", "CXXFLAGS")
_LIBRARY_SUFFIXES = ("LIBS", "LDLIBS", "LDFLAGS")


def _words(variables: dict[str, str], suffixes: tuple[str, ...]) -> list[str]:
    found = []
    for name, value in variables.items():
        if not name.endswith(suffixes):
            continue
        try:
            found.extend(shlex.split(value))
        except ValueError:
            found.extend(value.split())
    return found


def _unique(items) -> list[str]:
    return list(dict.fromkeys(items))


def _clean_directory(path: str) -> str:
    return path[2:] if path.startswith("./") else path


_CONFIG = re.compile(r"\$\(shell\s+([^()`]+)\)|`([^`\n]+)`")
_SYSTEM_LIBS = {"c", "m", "dl", "pthread", "rt", "stdc++", "sdl2main", "sdlmain", "mingw32"}


def _config_flags(match: re.Match) -> str:
    words = (match[1] or match[2]).split()
    if "--libs" not in words:
        return ""
    tool = words[0]
    if tool in {"sdl-config", "sdl2-config"}:
        return "-l" + tool.removesuffix("-config")
    if tool != "pkg-config":
        return ""
    return " ".join("-l" + word for word in words[1:] if re.fullmatch(r"(?i)sdl[23]?(?:_\w+)?", word))


def _options(words: list[str], option: str) -> list[str]:
    values = []
    for index, word in enumerate(words):
        if word == option and index + 1 < len(words):
            values.append(words[index + 1])
        elif word.startswith(option) and len(word) > len(option):
            values.append(word[len(option):])
    return values


def analyze_make_project(text: str, files: set[str], overrides: dict[str, str] | None = None, *,
                         port: bool = False) -> dict:
    overrides = dict(overrides or {})
    overrides.setdefault("UNAME_S", "Linux")
    if port:
        text = _CONFIG.sub(_config_flags, text)
    variables = expand_make_variables(text, overrides, files)
    flags = _words(variables, _FLAG_SUFFIXES)
    defines = _unique(word[2:] for word in flags if word.startswith("-D") and len(word) > 2)
    include_dirs = _unique(_clean_directory(word[2:]) for word in flags if word.startswith("-I") and len(word) > 2)
    libraries = _unique(
        word[2:] for word in _words(variables, _LIBRARY_SUFFIXES) if word.startswith("-l") and len(word) > 2
    )
    targets = []
    for program in find_make_programs(text, overrides, files, port=port):
        resolved = resolve_make_objects(program["objects"], files)
        targets.append({
            "name": program["name"],
            "type": "executable",
            "sources": resolved["sources"],
            "missing_objects": resolved["missing"],
            "include_dirs": include_dirs,
            "defines": defines,
        })
        if port:
            words = flags + program["flags"]
            linked = _options(program["flags"], "-l")
            targets[-1].update(
                include_dirs=_unique(_clean_directory(path) for path in _options(words, "-I")),
                defines=_unique(_options(words, "-D")),
                make_libraries=_unique(lib.lower() for lib in linked if lib.lower() not in _SYSTEM_LIBS),
            )
    return {"targets": targets, "link_libraries": libraries}
