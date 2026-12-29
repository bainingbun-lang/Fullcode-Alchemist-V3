import hashlib
import json
import re
import shutil
from pathlib import Path

from fca.analysis.detect import _code_only, _MAIN_DEFINITION, analyze_project
from fca.analysis.programs import choice_note, choose_programs
from fca.engine import native, sdlapk

_RUNTIME = Path(__file__).parent / "ports/terminal"
_CURSES = re.compile(r'^\s*#\s*include\s*[<"](?:ncursesw?/)?n?curses\.h[>"]', re.M)
_SYSTEM_PATH = re.compile(rb'(?<=[" ])/(?=(?:var/(?:games|lib|local)|tmp)/)')
_C_TOKEN = re.compile(rb'''//[^\n]*|/\*.*?\*/|'(?:\\.|[^\\'\n])*'|("(?:\\.|[^\\"\n])*")''', re.S)
_LOCAL_PATH = re.compile(rb'(?<=")((?:var/(?:games|lib|local)|tmp)/[\w.+/-]*)"')
_GRAPHICS = re.compile(r'^\s*#\s*include\s*[<"](?:SDL|GL/|GLFW/|raylib\.h)', re.M)


def _files(source):
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if any(part.startswith(".") or part.lower() in {"test", "tests", "examples", "build"} for part in relative.parts):
            continue
        if path.suffix in {".c", ".h", ".inc"} and not path.is_symlink() and path.is_file():
            yield relative


def _mains(source: Path) -> list[Path]:
    return [relative for relative in _files(source) if relative.suffix == ".c"
            and _MAIN_DEFINITION.search(_code_only((source / relative).read_text(errors="replace")))]


def other_programs(source: Path, program: str | None = None) -> set[Path]:
    """Files that only belong to a program other than the one being built."""
    mains = _mains(source)
    if len(mains) < 2:
        return set()
    report = analyze_project(source, port=True)
    executables = [t for t in report["targets"] if t["type"] == "executable" and t["sources"]]
    chosen = choose_programs(source, executables, program)
    listed = {name for t in executables for name in t["sources"]}
    if len(chosen) != 1 or any(path.as_posix() not in listed for path in mains):
        return set()
    kept = set(chosen[0]["sources"])
    others = {Path(name) for name in listed - kept}
    if sum(path.as_posix() in kept for path in mains) != 1:
        return set()
    if not program and (note := choice_note(chosen[0], executables)):
        print(note)
    return others


def matches(source: Path, program: str | None = None) -> bool:
    curses = init = False
    entries = 0
    mains = _mains(source)
    skipped = other_programs(source, program) if len(mains) > 1 else set()
    for relative in _files(source):
        if relative in skipped:
            continue
        code = (source / relative).read_text(errors="replace")
        if not any(token in code for token in ("curses", "initscr", "main", "SDL", "GL", "raylib")):
            continue
        if _GRAPHICS.search(code):
            return False
        curses |= bool(_CURSES.search(code))
        if "main" not in code and "initscr" not in code:
            continue
        code = _code_only(code)
        if relative.suffix == ".c":
            entries += len(_MAIN_DEFINITION.findall(code))
        init |= bool(re.search(r'\binitscr\s*\(', code))
    return curses and init and entries == 1


def prepare(source: Path, target: Path, program: str | None = None):
    shutil.copytree(_RUNTIME, target)
    units = []
    includes = {"game"}
    rows, columns = 30, 80
    cancellation = False
    folders = {"tmp"}
    skipped = other_programs(source, program)
    for relative in _files(source):
        if relative in skipped:
            continue
        if not re.fullmatch(r"[\w ./+()-]+", relative.as_posix()):
            raise ValueError(f"unsupported terminal source path: {relative}")
        dest = target / "game" / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        original = (source / relative).read_bytes()
        content = _C_TOKEN.sub(lambda token: _SYSTEM_PATH.sub(b"", token[1]) if token[1] else token[0], original)
        dest.write_bytes(content)
        if content != original:
            folders.update(path.decode().rsplit("/", 1)[0] for path in _LOCAL_PATH.findall(content))
        code = dest.read_text(errors="replace")
        cancellation |= bool(re.search(r"\bpthread_cancel\s*\(", _code_only(code)))
        for height, width in re.findall(r"\\(?:e|033|x1[bB])\[8;(\d{1,3});(\d{1,3})t", code):
            if 12 <= int(height) <= 100 and 48 <= int(width) <= 240:
                rows, columns = int(height), int(width)
        if relative.suffix == ".c":
            units.append(f'"game/{relative}"')
        else:
            includes.add((Path("game") / relative.parent).as_posix())
    if not units:
        raise ValueError("terminal requires C sources")
    made = {"/".join(parts[:end]) for parts in (folder.split("/") for folder in folders)
            for end in range(1, len(parts) + 1) if ".." not in parts}
    listed = "".join(f'"{folder}",' for folder in sorted(made))
    (target / "include" / "fca_folders.h").write_text(f"static const char *fca_folders[]={{{listed}0}};\n")
    for folder in ("", "ncurses", "ncursesw"):
        for header in ("curses.h", "ncurses.h"):
            path = target / "include" / folder / header
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("#include <fca_terminal.h>\n")
    dirs = " ".join(f'"{path}"' for path in sorted(includes))
    name = "terminal" + hashlib.sha256(source.name.encode()).hexdigest()[:10]
    threads = ""
    if cancellation:
        threads = f"""if(ANDROID)
target_sources({name} PRIVATE cancel.c)
set_source_files_properties({' '.join(units)} PROPERTIES COMPILE_OPTIONS "-include;fca_cancel.h")
endif()
"""
    (target / "CMakeLists.txt").write_text(f"""cmake_minimum_required(VERSION 3.16)
project({name} C)
find_package(SDL2 REQUIRED CONFIG)
add_executable({name} terminal.c {' '.join(units)})
target_include_directories({name} PRIVATE include {dirs})
target_compile_definitions({name} PRIVATE LINES={rows} COLS={columns})
if(ANDROID)
target_link_options({name} PRIVATE -Wl,--wrap=main)
endif()
{threads}target_link_libraries({name} PRIVATE SDL2::SDL2 m)
""")


def build(source: Path, output: Path, jobs: int, data=(), env=(), touch=None, marker=None, program=None):
    output.mkdir(parents=True, exist_ok=False)
    prepare(source, output / "terminal", program)
    sysroot = native.ndk_sysroot()
    report = native.survey(output / "terminal", output, jobs=jobs, sysroot=sysroot)
    if not report["configured"]:
        raise ValueError(f"terminal configuration failed: see {output / 'survey.json'}")
    if report.get("compiled", 0) < report.get("units", 0):
        reason = report["gaps"][0]["key"] if report["gaps"] else "unknown error"
        raise ValueError(f"terminal compilation failed: {reason}; see {output / 'build.log'}")
    apk = sdlapk.package(output / "build", output, sysroot, tuple(Path(p).resolve() for p in data),
                         touch, tuple(env), marker, internet=False)
    report["apk"] = str(apk)
    (output / "survey.json").write_text(json.dumps(report, indent=2) + "\n")
    return apk
