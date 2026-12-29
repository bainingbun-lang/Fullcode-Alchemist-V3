"""APK for a desktop Python program that draws with pygame, tkinter or pyglet."""
from __future__ import annotations

import ast
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from fca.engine import pyrt
from fca.engines import find_android_jar, pygame

SHIMS = Path(__file__).resolve().parents[2] / "runtime" / "engines" / "python"
KINDS = ("pygame", "pyglet", "tkinter")
_PROVIDED = {"pygame", "tkinter", "turtle", "pyglet", "PIL", "fca_touch", "tkmacosx"}
_IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+([A-Za-z_]\w*)[\w.]*[ \t]+import|import[ \t]+([\w. \t,]+))", re.M)


def kind(source: Path) -> str | None:
    for name in KINDS:
        if pygame.imports(source, name):
            return name
    return "tkinter" if pygame.imports(source, "turtle") else None


def imported(source: Path) -> set[str]:
    names = set()
    for path in pygame._python_files(source):
        for match in _IMPORT.finditer(path.read_text(errors="ignore")):
            for item in (match[1] or match[2] or "").split(","):
                words = item.strip().split()
                if words:
                    names.add(words[0].split(".")[0])
    return names


def _ctypes_loaders(tree: ast.Module) -> set[str]:
    loaders = {"CDLL", "WinDLL", "PyDLL", "OleDLL", "cdll.LoadLibrary", "windll.LoadLibrary",
               "pydll.LoadLibrary", "oledll.LoadLibrary"}
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                if item.name == "ctypes":
                    names.update(f"{item.asname or item.name}.{loader}" for loader in loaders)
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module == "ctypes":
            for item in node.names:
                for loader in loaders:
                    root, dot, tail = loader.partition(".")
                    if item.name == root:
                        names.add((item.asname or root) + dot + tail)
    return names


def desktop_libraries(source: Path) -> list[str]:
    names = set()
    for path in pygame._python_files(source):
        text = path.read_text(errors="ignore")
        if "ctypes" not in text:
            continue
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError):
            continue
        loaders = _ctypes_loaders(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            func = node.func
            attrs = []
            while isinstance(func, ast.Attribute):
                attrs.append(func.attr)
                func = func.value
            if not isinstance(func, ast.Name) or ".".join([func.id, *reversed(attrs)]) not in loaders:
                continue
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                name = arg.value.replace("\\", "/").split("/")[-1]
                if re.fullmatch(r"[a-zA-Z0-9_.+-]{1,120}\.(?:dll|dylib|so(?:\.[0-9]+)+)", name, re.I):
                    names.add(name)
    return sorted(names)


def third_party(source: Path) -> list[str]:
    local = {path.stem for path in Path(source).rglob("*.py")} | {path.name for path in Path(source).rglob("*") if path.is_dir()}
    return sorted(imported(source) - local - _PROVIDED - set(sys.stdlib_module_names) - set(sys.builtin_module_names))


def entry_module(source: Path, route: str) -> str:
    if route == "tkinter" and not pygame.imports(source, "tkinter"):
        return "turtle"
    return route


def script_module(script: Path, fallback: str) -> str:
    """What the chosen script draws with, when a repository holds programs of several kinds."""
    if script.is_file():
        text = script.read_text(errors="ignore")
        for name in (*KINDS, "turtle"):
            if re.search(rf"^\s*(?:import\s+(?:[\w.]+\s*,\s*)*{name}\b|from\s+{name}\b)", text, re.M):
                return name
    return fallback


def choose_entry(source: Path, route: str) -> str:
    found = pygame.candidates(source, entry_module(source, route))
    if len(found) == 1:
        return found[0]
    if found:
        raise ValueError(f"several programs could start the app, choose one with --entry: {', '.join(found)}")
    raise ValueError("no runnable script found: name it with --entry")


def module_entry(source: Path, entry: str) -> str:
    """A package's __init__.py with relative imports only runs as a module, not as a loose script."""
    path = Path(entry)
    if (path.name != "__init__.py" or len(path.parts) < 2 or not all(part.isidentifier() for part in path.parts[:-1])
            or not re.search(r"^[ \t]*from[ \t]+\.", (source / path).read_text(errors="ignore"), re.M)):
        return entry
    return "-m " + ".".join(path.with_suffix("").parts)


def unpack_data(game: Path) -> None:
    """Folders a program reads but the repository only ships zipped, as folder.zip."""
    code = "\n".join(path.read_text(errors="ignore") for path in game.rglob("*.py"))
    for archive in list(game.rglob("*.zip")):
        folder = archive.with_suffix("")
        if folder.exists() or not re.search(rf"['\"/\\]{re.escape(folder.name)}[/\\]", code):
            continue
        with zipfile.ZipFile(archive) as package:
            names = [name for name in package.namelist() if not name.startswith("__MACOSX/")]
            inside = all(name.startswith(folder.name + "/") for name in names)
            package.extractall(archive.parent if inside else folder, names)


def package(source: Path, output: Path, route: str, jobs: int = 2, entry: str | None = None,
            repair_log: Path | None = None) -> Path:
    source, output = Path(source), Path(output)
    jar = find_android_jar()
    ndk = os.environ.get("ANDROID_NDK_HOME")
    if not jar or not ndk:
        raise ValueError("Python apps require ANDROID_JAR and ANDROID_NDK_HOME")
    chosen = entry is not None
    entry = entry or choose_entry(source, route)
    script = source / (entry[3:].replace(".", "/") if entry.startswith("-m ") else entry)
    if (not script.is_relative_to(source) or ".." in script.relative_to(source).parts
            or not script.exists() or not script.resolve().is_relative_to(source.resolve())):
        raise ValueError(f"--entry is not inside the source: {entry}")
    output.mkdir(parents=True, exist_ok=True)
    name = source.resolve().name
    apk = output / f"{pygame.package_id(name).rsplit('.', 1)[1]}.apk"
    with tempfile.TemporaryDirectory(prefix="fca-python-") as temporary:
        game = Path(temporary) / "game"
        shutil.copytree(source, game, ignore=pygame.excluded_game_files)
        if not (game / script.relative_to(source)).exists():
            raise ValueError(f"--entry is excluded from the APK: {entry}")
        if not entry.startswith("-m "):
            entry = module_entry(game, entry)
        for library in desktop_libraries(game):
            print(f"warning: ctypes references {library}. If used on Android, it needs a compatible Android library.")
        runtime = pyrt.build(Path(ndk).resolve(), jobs)
        unpack_data(game)
        extra = Path(temporary) / "site"
        shutil.copytree(SHIMS, extra, ignore=shutil.ignore_patterns("__pycache__"))
        for module in pyrt.dependencies(third_party(game), extra, Path(ndk).resolve(), jobs):
            print(f"adding {module}")
        if repair_log is not None:
            from fca.analysis.logcat import repair_assets
            cwd = game if entry.startswith("-m ") else (game / script.relative_to(source)).parent
            for asset in repair_assets(cwd, repair_log):
                print(f"restored asset spelling: {asset}")
        sysroot = Path(ndk).resolve() / "toolchains/llvm/prebuilt/linux-x86_64/sysroot"
        return pygame.package(game, runtime.folder, runtime.sdl_library, runtime.sdl_include, runtime.sdl_java, sysroot,
                              jar, apk, name=name, entry=entry, python_include=runtime.python_include,
                              module=script_module(script, entry_module(source, route)) if chosen
                              else entry_module(source, route), extra=(extra,))
