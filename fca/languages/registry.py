from __future__ import annotations

import fnmatch
import importlib.util
import os
import re
from dataclasses import dataclass, field
from importlib import import_module
from importlib.metadata import entry_points
from pathlib import Path, PurePosixPath
from typing import Callable

from fca.platform.targets import Target
from fca.platform.tools import find

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", ".gradle", ".idea", ".vs",
             ".dart_tool", ".zig-cache", "zig-cache", "zig-out", ".build", "bazel-bin", "bazel-out", ".mypy_cache"}
LANGUAGES = {
    "C": (".c",), "C++": (".cc", ".cpp", ".cxx", ".c++"), "Objective-C": (".m",), "Objective-C++": (".mm",),
    "Rust": (".rs",), "Zig": (".zig",), "Go": (".go",), "Swift": (".swift",), "D": (".d",), "Nim": (".nim",),
    "Crystal": (".cr",), "Fortran": (".f", ".f90", ".f95", ".f03", ".f08", ".for"), "Ada": (".adb", ".ads"),
    "Assembly": (".s", ".asm", ".nasm"), "WebAssembly": (".wat",),
    "Java": (".java",), "Kotlin": (".kt", ".kts"), "Scala": (".scala", ".sc"), "Groovy": (".groovy",),
    "C#": (".cs",), "F#": (".fs", ".fsx"), "Visual Basic": (".vb",), "Dart": (".dart",),
    "Erlang": (".erl",), "Elixir": (".ex", ".exs"), "Python": (".py",),
    "JavaScript": (".js", ".mjs", ".cjs", ".jsx"), "TypeScript": (".ts", ".mts", ".cts", ".tsx"),
    "Lua": (".lua",), "Luau": (".luau",), "Ruby": (".rb",), "PHP": (".php",), "Perl": (".pl", ".pm"),
    "Shell": (".sh", ".bash"), "PowerShell": (".ps1",), "Tcl": (".tcl",),
    "COBOL": (".cob", ".cbl"), "Common Lisp": (".lisp", ".lsp"), "Scheme": (".scm",), "Janet": (".janet",),
}
LANGUAGE_OF = {suffix: name for name, suffixes in LANGUAGES.items() for suffix in suffixes}
_BUILTIN = ("fca.languages.native", "fca.languages.managed", "fca.languages.scripting", "fca.languages.classic", "fca.languages.extra",
            "fca.build.systems", "fca.deps.managers")


class Unavailable(Exception):
    """The plan cannot run here: a tool is missing."""


class Unsupported(Exception):
    """The adapter has no route to this target or project."""


@dataclass(frozen=True)
class Unit:
    adapter: str
    root: str
    marker: str
    entry: str = ""
    files: tuple[str, ...] = ()
    languages: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        stem = PurePosixPath(self.entry).stem if self.entry else PurePosixPath(self.root).name
        return re.sub(r"[^A-Za-z0-9_]+", "_", stem).strip("_") or "app"

    @property
    def ident(self) -> str:
        return "/".join(part for part in (self.adapter, self.root if self.root != "." else "", self.entry) if part)


@dataclass(frozen=True)
class Step:
    argv: tuple[str, ...]
    env: dict = field(default_factory=dict)
    cwd: str = "."


@dataclass(frozen=True)
class Plan:
    name: str
    steps: tuple[Step, ...]
    artifacts: tuple[str, ...]
    run: tuple[str, ...] = ()
    portable: bool = False


@dataclass
class Context:
    target: Target
    work: Path
    out: Path
    online: bool = False
    jobs: int = 2
    release: bool = True

    def tool(self, *names: str) -> str:
        for name in names:
            if found := find(name):
                return found.path
        raise Unavailable(names[0])

    def version(self, name: str) -> tuple[int, ...]:
        found = find(name)
        return found.number if found else ()

    def host_only(self) -> None:
        if not self.target.is_host:
            raise Unsupported(f"no cross route to {self.target}")

    def read(self, name: str) -> str:
        path = self.work / name
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def step(*argv, env: dict | None = None, cwd: str = ".") -> Step:
    return Step(tuple(str(item) for item in argv), env or {}, cwd)


@dataclass(frozen=True)
class Adapter:
    name: str
    kind: str
    languages: tuple[str, ...]
    plans: tuple[Callable[[Context, Unit], Plan], ...]
    markers: tuple[str, ...] = ()
    main: str = ""
    priority: int = 50
    runs_project_code: bool = False
    accepts: Callable[["Tree", str], bool] | None = None


ADAPTERS: dict[str, Adapter] = {}


def register(adapter: Adapter) -> Adapter:
    if adapter.kind not in ("build-system", "language"):
        raise ValueError(f"adapter {adapter.name!r}: unknown kind {adapter.kind!r}")
    ADAPTERS[adapter.name] = adapter
    return adapter


def load_adapters(plugin_dirs=()) -> dict[str, Adapter]:
    for name in _BUILTIN:
        if importlib.util.find_spec(name):
            import_module(name)
    for item in entry_points(group="fca.adapters"):
        item.load()
    extra = [Path(item) for item in os.environ.get("FCA_PLUGINS", "").split(os.pathsep) if item]
    for directory in [*extra, *map(Path, plugin_dirs)]:
        for path in sorted(directory.glob("*.py")):
            spec = importlib.util.spec_from_file_location(f"fca_plugin_{path.stem}", path)
            spec.loader.exec_module(importlib.util.module_from_spec(spec))
    return ADAPTERS


class Tree:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.files: list[str] = []
        self.skipped: list[str] = []
        inside = self.root.resolve()
        for base, dirs, names in os.walk(self.root):
            relative = Path(base).relative_to(self.root).as_posix()
            self.skipped += [name if relative == "." else f"{relative}/{name}" for name in sorted(dirs)
                             if name not in SKIP_DIRS and os.path.islink(os.path.join(base, name))]
            dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS and not os.path.islink(os.path.join(base, name)))
            for name in sorted(names):
                path = Path(base, name)
                known = name if relative == "." else f"{relative}/{name}"
                escapes = path.is_symlink() and not path.resolve().is_relative_to(inside)
                (self.skipped if escapes else self.files).append(known)

    def text(self, name: str, limit: int = 1 << 20) -> str:
        path = self.root / name
        if not path.is_file():
            return ""
        with path.open("rb") as stream:
            return stream.read(limit).decode("utf-8", "replace")

    def under(self, root: str) -> list[str]:
        return self.files if root == "." else [name for name in self.files if name.startswith(root + "/")]


def language_of(name: str) -> str | None:
    return LANGUAGE_OF.get(PurePosixPath(name).suffix.lower())


def _relative(name: str, root: str) -> str:
    return name if root == "." else name[len(root) + 1:]


_NATIVE_BUILD = {"C", "C++"}
_HELPER_FOLDERS = {"test", "tests", "script", "scripts", "contrib", "doc", "docs", "ci", ".ci", "build", "iwyu"}


def _build_units(tree: Tree) -> list[Unit]:
    units = []
    for adapter in (item for item in ADAPTERS.values() if item.kind == "build-system"):
        roots = {}
        for name in tree.files:
            path = PurePosixPath(name)
            if any(fnmatch.fnmatchcase(path.name, marker) for marker in adapter.markers):
                if adapter.accepts is None or adapter.accepts(tree, name):
                    roots.setdefault(path.parent.as_posix(), path.name)
        for root in sorted(roots, key=lambda item: (item != ".", item.count("/"), item)):
            if any(unit.adapter == adapter.name and (unit.root == "." or root.startswith(unit.root + "/"))
                   for unit in units):
                continue
            present = {language_of(name) for name in tree.under(root)} & set(adapter.languages)
            units.append(Unit(adapter.name, root, roots[root], languages=tuple(sorted(present))))
    return units


def _language_units(tree: Tree, covered: list[Unit]) -> list[Unit]:
    units = []
    for adapter in (item for item in ADAPTERS.values() if item.kind == "language"):
        suffixes = {suffix for language in adapter.languages for suffix in LANGUAGES.get(language, ())}
        files = []
        for name in tree.files:
            if PurePosixPath(name).suffix.lower() not in suffixes or PurePosixPath(name).name == "Package.swift":
                continue
            language = language_of(name)
            if any(language in unit.languages and (unit.root == "." or name.startswith(unit.root + "/"))
                   for unit in covered):
                continue
            files.append(name)
        if not files:
            continue
        entries = [name for name in files if adapter.main and re.search(adapter.main, tree.text(name), re.M)]
        if not entries:
            entries = [name for name in files if PurePosixPath(name).stem.lower() in ("main", "index", "app", "program")]
        if not entries:
            entries = files[:1] if len(files) == 1 else []
        if not entries:
            units.append(Unit(adapter.name, ".", files[0], "", tuple(files), (language_of(files[0]),)))
        for entry in entries:
            root = PurePosixPath(entry).parent.as_posix()
            inside = [name for name in files if root == "." or name.startswith(root + "/")]
            units.append(Unit(adapter.name, root, _relative(entry, root), _relative(entry, root),
                              tuple(_relative(name, root) for name in inside if name not in entries),
                              tuple(sorted({language_of(name) for name in inside}))))
    return units


def detect(root: Path) -> list[list[Unit]]:
    load_adapters()
    tree = Tree(root)
    build = _build_units(tree)
    groups: list[list[Unit]] = []
    order = sorted(build, key=lambda unit: (unit.root != ".", unit.root, -ADAPTERS[unit.adapter].priority))
    for unit in order:
        group = next((group for group in groups if group[0].root == unit.root
                      and (set(group[0].languages) & set(unit.languages) or not unit.languages)), None)
        nested = any(set(unit.languages) <= set(group[0].languages) and group[0].root != unit.root
                     and (group[0].root == "." or unit.root.startswith(group[0].root + "/")) for group in groups)
        if group:
            group.append(unit)
        elif not nested:
            groups.append([unit])
    found = _language_units(tree, [unit for group in groups for unit in group])
    if any(group[0].root == "." and _NATIVE_BUILD & set(group[0].languages) for group in groups):
        # beside a C or C++ build, what lives in these folders serves the build (tests, generators); it is not a program
        found = [unit for unit in found if not _HELPER_FOLDERS & set(PurePosixPath(unit.root).parts)]
    groups += [[unit] for unit in found]
    return groups
