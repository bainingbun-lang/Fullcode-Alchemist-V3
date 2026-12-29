"""One command from source code to APK: recognise the project and hand it to the packager that handles it."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from fca.analysis.importer import import_project
from fca.build.gradle import build_gradle
from fca.engine import allegro, depends, jme, profiles, pythonapk, qmake, raylib, rustapk, sdlproject, sfml, swing, terminal
from fca.engine.native import _USES_SDL2, survey
from fca.engine.pipeline import port
from fca.engines import detect_engine, find_android_jar, renpy, rpgmaker

_GRADLE = ("settings.gradle", "settings.gradle.kts", "build.gradle", "build.gradle.kts")
_NATIVE = {".c", ".cc", ".cpp", ".cxx", ".vcxproj"}
_SURVEY = (r"(?i)find_package\s*\(\s*(SDL2|SDL3|Qt6|GLUT|glfw3)\b|"
           r"fetchcontent_declare\s*\(\s*(SDL|glfw)|add_subdirectory\s*\([^)]*(glfw|SDL)|"
           r"pkg_(check_modules|search_module)\s*\([^)]*\b(sdl2|SDL2)\b")


def add_apk(commands) -> None:
    make = commands.add_parser("apk", help="detect the kind of project and build its Android APK")
    make.add_argument("source", help="local directory or public HTTPS GitHub repository URL")
    make.add_argument("--subdir", type=Path, help="project directory relative to the source root")
    make.add_argument("--revision", help="full GitHub commit SHA instead of HEAD")
    make.add_argument("--output", type=Path, help="directory outside the source; new for C/C++ ports")
    make.add_argument("--trust", action="store_true", help="run the project's build scripts")
    make.add_argument("--online", action="store_true", help="Gradle only: allow downloading dependencies")
    make.add_argument("--jobs", type=int, default=2)
    make.add_argument("--define", action="append", default=[], help="SDL3 and Qt only: CMake variable as NAME=VALUE")
    make.add_argument("--touch", type=Path, help="SDL2/SDL3 and Allegro 5 only: JSON with the on-screen buttons")
    make.add_argument("--env", action="append", default=[], help="SDL and Allegro 5 only: NAME=VALUE set before the game starts")
    make.add_argument("--import-data", metavar="FILE",
                      help="SDL and Allegro 5 only: on first start ask for the game's folder, recognised by this file")
    make.add_argument("--data", type=Path, action="append", default=[],
                      help="SDL and Allegro 5 only: folder copied into the folder the game starts in")
    make.add_argument("--arg", action="append", default=[], help="Rust SDL2 only: argument given to the program")
    make.add_argument("--repair-log", type=Path, help="Python only: restore missing asset filename case from logcat")
    make.add_argument("--program", help="C/C++ only: executable to build when the project defines several")
    make.add_argument("--entry", help="Python only: script to start, relative to the source, or '-m package'")
    make.add_argument("--engine-version", help="Ren'Py only: version of the game when it cannot be read, e.g. 8.6.1")


def _contains(source: Path, name: str, pattern: str) -> bool:
    return any(re.search(pattern, path.read_text(errors="replace")) for path in source.rglob(name) if path.is_file())


def choose(source: Path, program: str | None = None) -> str:
    if profiles.find(source):
        return "profile"
    engine = detect_engine(source)
    if engine:
        return engine["engine"]
    if any((source / name).is_file() for name in _GRADLE):
        if (swing.detect(source) and not any(source.rglob("AndroidManifest.xml"))
                and not _contains(source, "*.gradle*", r"com\.android|libs\.plugins\.android")):
            return "swing"
        return "gradle"
    if rustapk.project_root(source):
        return "rust"
    if sfml.matches(source):
        return "sfml"
    if _contains(source, "pom.xml", r"org\.jmonkeyengine"):
        return "jme"
    if raylib.detect(source):
        return "raylib"
    if allegro.detects(source):
        return "allegro"
    if qmake.detects(source):
        return "qmake"
    if _contains(source, "CMakeLists.txt", _SURVEY) or (
            (source / "CMakeLists.txt").is_file() and depends.uses_glfw(source)):
        return "survey"
    if (source / "CMakeLists.txt").is_file() or any(path.suffix.lower() in _NATIVE for path in source.rglob("*")):
        if terminal.matches(source, program):
            return "terminal"
        if sdlproject.describe(source, program):
            return "sdl"
        return "port"
    if swing.detect(source):
        return "swing"
    python = pythonapk.kind(source)
    if python:
        return python
    raise ValueError("no APK route for this project: see 'fca build' to compile it without packaging")


def jme_application(source: Path) -> str:
    found = []
    for path in sorted(source.rglob("*.java")):
        text = path.read_text(errors="replace")
        name = re.search(r"class\s+(\w+)\s+extends\s+SimpleApplication\b", text)
        if name:
            package = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.M)
            found.append(f"{package[1]}.{name[1]}" if package else name[1])
    if len(found) != 1:
        raise ValueError(f"expected one SimpleApplication class, found {found or 'none'}: use 'fca engine jme --app'")
    return found[0]


def make_apk(source: Path, output: Path, *, trust=False, online=False, jobs=2, engine_version=None, defines=(), touch=None,
             env=(), marker=None, data=(), arguments=(), entry=None, repair_log=None, program=None) -> Path:
    source, output = Path(source).resolve(), Path(output).resolve()
    if not source.is_dir():
        raise ValueError(f"not a directory: {source}")
    if output == source or output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError("--output must be outside the source")
    route = choose(source, program)
    print(f"route: {route}")
    if program is not None and route not in ("port", "sdl", "terminal"):
        raise ValueError(f"--program does not apply to the {route} route")
    if repair_log is not None and route not in pythonapk.KINDS:
        raise ValueError("--repair-log requires a Python project")
    if route in ("gradle", "survey", "profile", "sfml", "rust", "qmake") and not trust:
        raise ValueError("this project runs its own build scripts: pass --trust")
    if defines and route != "survey":
        raise ValueError(f"--define only applies to CMake projects with SDL3 or Qt, not to the {route} route")
    if arguments and route != "rust":
        raise ValueError(f"--arg only applies to Rust SDL2 projects, not to the {route} route")
    if route == "rust":
        return rustapk.package(source, output, jobs, data=tuple(Path(folder).resolve() for folder in data),
                               env=tuple(env), touch=touch, marker=marker, arguments=tuple(arguments))
    if route == "terminal":
        return terminal.build(source, output, jobs, data, env, touch, marker, program)
    if route == "sdl":
        return sdlproject.package(source, output, jobs, trust=trust, touch=touch, env=tuple(env), marker=marker,
                                  data=tuple(Path(folder).resolve() for folder in data), program=program)
    if route == "allegro":
        return allegro.build(source, output, jobs=jobs, touch=touch, env=env, marker=marker, data=data)
    if (touch or env or marker or data) and route != "survey":
        raise ValueError(f"--touch, --env, --import-data and --data only apply to SDL projects, not to the {route} route")
    if route == "swing":
        return swing.package(source, output)
    if route == "qmake":
        return qmake.package(source, output, jobs)
    if route == "sfml":
        return sfml.package(source, output, jobs)
    if route == "raylib":
        return raylib.package(source, output, jobs)
    if route == "profile":
        return profiles.build(profiles.find(source), source, output, jobs=jobs)
    if route in pythonapk.KINDS:
        return pythonapk.package(source, output, route, jobs, entry=entry, repair_log=repair_log)
    if route in ("renpy", "rpgmaker"):
        # these two packagers take the APK file, not a folder
        output.mkdir(parents=True, exist_ok=True)
        apk = output / f"{(renpy if route == 'renpy' else rpgmaker).slug(source.name)}.apk"
        if route == "renpy":
            apk = renpy.package(source, None, None, apk, None, None, version=engine_version)
            print(renpy.provision_commands(apk, "org.fca.renpy." + renpy.slug(source.name)))
            return apk
        jar = find_android_jar()
        if jar is None:
            raise ValueError("android.jar not found: set ANDROID_JAR or ANDROID_HOME")
        return rpgmaker.package(source, jar, apk, None, None)
    if route == "gradle":
        # build_gradle edits the project it is given, so it gets a copy
        copy = output / "gradle-project"
        if copy.exists():
            raise ValueError(f"output already used: {copy}")
        sdk = os.environ.get("ANDROID_HOME")
        import_project(source, copy, None)
        try:
            return build_gradle(copy, output=output, online=online, sdk=Path(sdk) if sdk else None)
        except Exception:
            shutil.rmtree(copy, ignore_errors=True)
            raise
    if route == "jme":
        return jme.package(source, output, application=jme_application(source))
    if route == "survey":
        try:
            report = survey(source, output, submodule_source=source, jobs=jobs, apk=True, defines=tuple(defines), touch=touch,
                            env=tuple(env), marker=marker,
                            data=tuple(Path(folder).resolve() for folder in data))
            if report.get("apk"):
                return Path(report["apk"])
            failure = ValueError(f"no APK: CMake did not configure, see {output / 'survey.json'}")
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            failure = error
        # small SDL2 programs written for Windows are what the port route is for
        if defines or not _contains(source, "CMakeLists.txt", _USES_SDL2):
            raise failure
        print(f"{failure}\ntrying the port route")
        output = output / "port"
    report = port(source, output, trust=trust, program=program)
    if not report["apk"]:
        for gap in report["unsolved"][:10]:
            print(f"unsolved {gap['kind']} {gap['file']}:{gap['line']} {gap['message']}")
        raise ValueError(f"no APK: {report['reason']}; see {output / 'report.json'}")
    return Path(report["apk"])


def github_source(url: str, revision: str | None, directory: Path) -> Path:
    match = re.fullmatch(r"https://github\.com/([a-zA-Z0-9][a-zA-Z0-9-]*)/([a-zA-Z0-9_.-]+)/?", url)
    if not match or match[2].removesuffix(".git") in {"", ".", ".."}:
        raise ValueError("expected https://github.com/OWNER/REPOSITORY")
    if revision is not None and not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
        raise ValueError("--revision requires a full 40-digit commit SHA")
    repo = match[2].removesuffix(".git")
    archive = directory / "source.zip"
    link = f"https://codeload.github.com/{match[1]}/{repo}/zip/{revision or 'HEAD'}"
    remaining = 512 * 1024 * 1024
    with urllib.request.urlopen(link, timeout=60) as response, archive.open("xb") as dest:
        while chunk := response.read(1024 * 1024):
            remaining -= len(chunk)
            if remaining < 0:
                raise ValueError("GitHub archive exceeds 512 MiB")
            dest.write(chunk)
    root = import_project(archive, directory / "source", None)
    checkout = directory / "checkout"
    checkout.mkdir()
    return root.rename(checkout / repo)


def project_subdir(source: Path, subdir: Path) -> Path:
    if subdir.is_absolute() or ".." in subdir.parts:
        raise ValueError("--subdir must be a relative directory inside the source")
    root = source.resolve()
    folder = root
    for part in subdir.parts:
        folder /= part
        if folder.is_symlink():
            raise ValueError("--subdir cannot follow symbolic links")
    if not folder.is_dir() or not folder.resolve().is_relative_to(root):
        raise ValueError(f"invalid --subdir: {subdir}")
    return folder


def run_apk(args) -> int:
    with tempfile.TemporaryDirectory(prefix="fca-apk-") as temp:
        if "://" in str(args.source):
            source = github_source(args.source, args.revision, Path(temp))
        elif args.revision is not None:
            raise ValueError("--revision requires a GitHub URL")
        else:
            source = Path(args.source)
        if args.subdir is not None:
            source = project_subdir(source, args.subdir)
        print(make_apk(source, args.output or Path("fca-out"), trust=args.trust, online=args.online, jobs=args.jobs,
                   engine_version=args.engine_version, defines=args.define, touch=args.touch,
                   env=args.env, marker=args.import_data,
                   data=args.data, arguments=args.arg, entry=args.entry, repair_log=args.repair_log,
                   program=args.program))
    return 0
