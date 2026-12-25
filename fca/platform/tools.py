from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from functools import lru_cache


@dataclass(frozen=True)
class Tool:
    name: str
    commands: tuple[str, ...]
    version_args: tuple[str, ...] = ("--version",)
    capabilities: tuple[str, ...] = ()
    install: dict = field(default_factory=dict, hash=False, compare=False)


@dataclass(frozen=True)
class Found:
    tool: Tool
    path: str
    version: str

    @property
    def number(self) -> tuple[int, ...]:
        return tuple(int(part) for part in self.version.split(".")) if self.version else ()


TOOLS: dict[str, Tool] = {}


def add_tool(name: str, *commands: str, version=("--version",), can: str = "", termux: str = "", pip: str = "", npm: str = "") -> Tool:
    install = {key: value for key, value in (("pkg install", termux), ("pip install", pip), ("npm install -g", npm)) if value}
    tool = Tool(name, commands or (name,), tuple(version), tuple(can.split()), install)
    TOOLS[name] = tool
    return tool


add_tool("cc", os.environ.get("CC") or "clang", "gcc", "cc", can="c asm link", termux="clang")
add_tool("cxx", os.environ.get("CXX") or "clang++", "g++", "c++", can="c++ link", termux="clang")
add_tool("clang", can="c objc asm cross", termux="clang")
add_tool("clang++", can="c++ objc++ cross", termux="clang")
add_tool("gcc", can="c", termux="clang")
add_tool("msvc", "cl", version=(), can="c c++")
add_tool("mingw", "x86_64-w64-mingw32-clang", "x86_64-w64-mingw32-gcc", can="c c++ cross-windows", termux="llvm-mingw-w64")
add_tool("tcc", version=("-v",), can="c", termux="tcc")
add_tool("zig", version=("version",), can="zig c c++ cross", termux="zig")
add_tool("rustc", can="rust cross", termux="rust")
add_tool("cargo", can="rust", termux="rust")
add_tool("go", version=("version",), can="go cross", termux="golang")
add_tool("swiftc", can="swift", termux="swift")
add_tool("swift", can="swift", termux="swift")
add_tool("nim", can="nim", termux="nim")
add_tool("crystal", can="crystal", termux="crystal")
add_tool("ldc2", can="d", termux="ldc")
add_tool("fortran", "flang", "flang-new", "gfortran", "lfortran", can="fortran", termux="flang")
add_tool("gnat", "gnatmake", can="ada")
add_tool("nasm", version=("-v",), can="asm-x86", termux="nasm")
add_tool("yasm", can="asm-x86", termux="yasm")
add_tool("emcc", "emcc", os.path.join(os.environ.get("PREFIX", "/usr"), "opt/emscripten/emcc"), can="c c++ wasm", termux="emscripten")
add_tool("wat2wasm", can="wat", termux="wabt")
add_tool("java", version=("-version",), can="jvm", termux="openjdk-21")
add_tool("javac", version=("-version",), can="java", termux="openjdk-21")
add_tool("kotlinc", version=("-version",), can="kotlin", termux="kotlin")
add_tool("scalac", version=("-version",), can="scala", termux="scala")
add_tool("scala", version=("-version",), can="scala", termux="scala")
add_tool("groovyc", can="groovy", termux="groovy")
add_tool("groovy", can="groovy", termux="groovy")
add_tool("jar", can="jvm", termux="openjdk-21")
add_tool("dotnet", can="csharp fsharp", termux="dotnet-sdk-9.0")
add_tool("mcs", can="csharp", termux="mono")
add_tool("dart", can="dart", termux="dart")
add_tool("python", "python3", "python", can="python", termux="python")
add_tool("node", can="javascript wasi", termux="nodejs")
add_tool("deno", can="javascript typescript", termux="deno")
add_tool("bun", can="javascript typescript", termux="bun")
add_tool("tsc", can="typescript", npm="typescript")
add_tool("lua", "lua5.4", "lua54", "lua", "lua5.3", version=("-v",), can="lua", termux="lua54")
add_tool("luac", "luac5.4", "luac54", "luac", "luac5.3", version=("-v",), can="lua", termux="lua54")
add_tool("luajit", version=("-v",), can="lua", termux="luajit")
add_tool("luau", version=("--help",), can="luau", termux="luau")
add_tool("ruby", can="ruby", termux="ruby")
add_tool("php", can="php", termux="php")
add_tool("perl", can="perl", termux="perl")
add_tool("bash", can="shell", termux="bash")
add_tool("sh", "dash", "sh", version=(), can="shell", termux="dash")
add_tool("pwsh", can="powershell", termux="powershell")
add_tool("tclsh", "tclsh", "tclsh9.1", "tclsh9.0", "tclsh8.6", version=(), can="tcl", termux="tcl")
add_tool("erl", version=(), can="erlang", termux="erlang")
add_tool("elixirc", can="elixir", termux="elixir")
add_tool("cobc", can="cobol", termux="gnucobol")
add_tool("sbcl", can="common-lisp", termux="sbcl")
add_tool("guile", can="scheme", termux="guile")
add_tool("guild", version=(), can="scheme", termux="guile")
add_tool("janet", version=("-v",), can="janet", termux="janet")
add_tool("cmake", can="build", termux="cmake")
add_tool("make", "make", "gmake", can="build", termux="make")
add_tool("ninja", "ninja", "samu", can="build", termux="ninja")
add_tool("meson", can="build", pip="meson")
add_tool("scons", can="build", pip="scons")
add_tool("bazel", "bazel", "bazelisk", can="build", termux="bazel")
add_tool("buck2", can="build")
add_tool("autoreconf", can="build", termux="autoconf automake libtool")
add_tool("xmake", can="build", termux="xmake")
add_tool("just", can="build", termux="just")
add_tool("gradle", can="build jvm", termux="gradle")
add_tool("mvn", can="build jvm", termux="maven")
add_tool("npm", can="packages", termux="nodejs")
add_tool("pnpm", can="packages", termux="pnpm")
add_tool("yarn", can="packages", termux="yarn")
add_tool("pip", "pip3", "pip", can="packages", termux="python-pip")
add_tool("uv", can="packages", termux="uv")
add_tool("poetry", can="packages", pip="poetry")
add_tool("composer", can="packages", termux="composer")
add_tool("bundle", can="packages", termux="ruby")


@lru_cache(maxsize=None)
def find(name: str) -> Found | None:
    tool = TOOLS.get(name) or Tool(name, (name,), ())
    path = next((found for command in tool.commands if (found := shutil.which(command))), None)
    if path is None:
        return None
    version = ""
    if tool.version_args:
        try:
            result = subprocess.run([path, *tool.version_args], text=True, errors="replace", capture_output=True,
                                    timeout=60, stdin=subprocess.DEVNULL)
            match = re.search(r"\d+(?:\.\d+)+", result.stdout + result.stderr)
            version = match[0] if match else ""
        except (OSError, subprocess.TimeoutExpired):
            pass
    return Found(tool, path, version)


def missing(names) -> list[str]:
    return [name for name in names if shutil.which(name) is None and
            not any(shutil.which(command) for command in (TOOLS[name].commands if name in TOOLS else ()))]


def install_hint(name: str) -> str:
    install = TOOLS[name].install if name in TOOLS else {}
    return " or ".join(f"{command} {package}" for command, package in install.items()) or "no known package here"


def inventory() -> list[dict]:
    rows = []
    for name, tool in TOOLS.items():
        found = find(name)
        rows.append({"tool": name, "available": found is not None, "version": found.version if found else "",
                     "path": found.path if found else "", "capabilities": list(tool.capabilities),
                     "install": "" if found else install_hint(name)})
    return rows
