from __future__ import annotations

import os
import re
from pathlib import Path, PurePosixPath
from xml.sax.saxutils import quoteattr

from fca.languages.registry import Adapter, Context, Plan, Unavailable, Unit, Unsupported, register, step

_DOTNET_ENV = {"DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "DOTNET_SKIP_FIRST_TIME_EXPERIENCE": "1",
               "DOTNET_GENERATE_ASPNET_CERTIFICATE": "false"}


def _entry(unit: Unit, *suffixes: str) -> str:
    if not unit.entry:
        raise Unsupported("no entry point found")
    if PurePosixPath(unit.entry).suffix.lower() not in suffixes:
        raise Unsupported(f"{unit.entry} is not a compilable source")
    return unit.entry


def _package(context: Context, name: str) -> str:
    match = re.search(r"^\s*package\s+([\w.]+)", context.read(name), re.M)
    return match[1] if match else ""


def _source_root(context: Context, unit: Unit) -> str:
    parts = _package(context, unit.entry).split(".")
    folders = PurePosixPath(unit.root).parts
    return "/".join([".."] * len(parts)) if parts != [""] and folders[-len(parts):] == tuple(parts) else "."


def _package_files(context: Context, unit: Unit, *suffixes: str) -> list[str]:
    base = _source_root(context, unit)
    if base == ".":
        return [name for name in (unit.entry, *unit.files) if name.lower().endswith(suffixes)]
    root = context.work / base
    return sorted(os.path.relpath(path, context.work) for path in root.rglob("*")
                  if path.is_file() and path.name.lower().endswith(suffixes))


def _java_classes(context: Context, unit: Unit) -> tuple[str, tuple]:
    entry = _entry(unit, ".java")
    package = _package(context, entry)
    classes = context.out / "classes"
    files = [entry] if _source_root(context, unit) != "." else [entry, *unit.files]
    compile_step = step(context.tool("javac"), "-encoding", "UTF-8", "-d", classes, "-sourcepath",
                        _source_root(context, unit), *files)
    main = PurePosixPath(entry).stem
    return f"{package}.{main}" if package else main, (compile_step,)


def java_jar(context: Context, unit: Unit) -> Plan:
    main, steps = _java_classes(context, unit)
    artifact = context.out / f"{unit.name}.jar"
    context.tool("java")
    return Plan("java-jar", (*steps, step(context.tool("jar"), "--create", "--file", artifact, "--main-class", main,
                                          "-C", context.out / "classes", ".")),
                (str(artifact),), ("java", "-jar", "{artifact}"), portable=True)


def android_dex(context: Context, unit: Unit) -> Plan:
    if context.target.os != "android":
        raise Unsupported("dex only runs on Android")
    library = os.environ.get("ANDROID_JAR", "")
    if not Path(library).is_file():
        raise Unsupported("set ANDROID_JAR to an android.jar")
    main, steps = _java_classes(context, unit)
    jar, artifact = context.out / "classes.jar", context.out / f"{unit.name}.dex.jar"
    run = ("dalvikvm", "-cp", "{artifact}", main) if context.target.is_host else ()
    return Plan("android-dex", (*steps, step(context.tool("jar"), "--create", "--file", jar, "-C", context.out / "classes", "."),
                                step(context.tool("d8"), "--lib", library, "--min-api", "26", "--output", artifact, jar)),
                (str(artifact),), run, portable=True)


def kotlin_jar(context: Context, unit: Unit) -> Plan:
    _entry(unit, ".kt")
    artifact = context.out / f"{unit.name}.jar"
    context.tool("java")
    return Plan("kotlin-jar", (step(context.tool("kotlinc"), *_package_files(context, unit, ".kt"), "-include-runtime",
                                    "-d", artifact),),
                (str(artifact),), ("java", "-jar", "{artifact}"), portable=True)


def _dotnet_project(context: Context, unit: Unit, suffix: str, files: list[str]) -> Path:
    version = context.version("dotnet")
    folder = context.out / "project"
    folder.mkdir(parents=True, exist_ok=True)
    project = folder / f"{unit.name}{suffix}"
    items = "\n".join(f"    <Compile Include={quoteattr(str(context.work / name))} />" for name in files)
    project.write_text(f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net{version[0]}.{version[1]}</TargetFramework>
    <EnableDefaultCompileItems>false</EnableDefaultCompileItems>
    <ImplicitUsings>enable</ImplicitUsings>
    <NuGetAudit>false</NuGetAudit>
    <InvariantGlobalization>true</InvariantGlobalization>
    <SatelliteResourceLanguages>en</SatelliteResourceLanguages>
    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>
  </PropertyGroup>
  <ItemGroup>
{items}
  </ItemGroup>
</Project>
""")
    return project


def _fsharp_order(context: Context, unit: Unit) -> list[str]:
    pending = {name: context.read(name) for name in unit.files if name.endswith(".fs")}
    modules = {name: match[1].split(".")[-1] for name, text in pending.items()
               if (match := re.search(r"^\s*(?:module|namespace)\s+(?:rec\s+)?([\w.]+)", text, re.M))}
    ordered = []
    while pending:
        ready = [name for name, text in pending.items()
                 if not any(re.search(rf"\b{re.escape(modules[other])}\b", text)
                            for other in pending if other != name and other in modules)]
        for name in ready or list(pending):
            ordered.append(name)
            del pending[name]
    return [*ordered, unit.entry]


def _dotnet_files(context: Context, unit: Unit) -> tuple[str, list[str]]:
    if _entry(unit, ".cs", ".fs").endswith(".fs"):
        return ".fsproj", _fsharp_order(context, unit)
    return ".csproj", [unit.entry, *unit.files]


def dotnet_portable(context: Context, unit: Unit) -> Plan:
    dotnet = context.tool("dotnet")
    project = _dotnet_project(context, unit, *_dotnet_files(context, unit))
    folder = context.out / "bin"
    artifact = folder / f"{unit.name}.dll"
    return Plan("dotnet-portable", (step(dotnet, "build", project, "-c", "Release", "-o", folder, "-nodeReuse:false",
                                         "-p:UseSharedCompilation=false", "-p:UseAppHost=false", "-v:q", "-nologo",
                                         env=_DOTNET_ENV),),
                (str(artifact),), ("dotnet", "{artifact}"), portable=True)


def dotnet_self_contained(context: Context, unit: Unit) -> Plan:
    target = context.target
    if target.is_host or not target.dotnet:
        raise Unsupported(f"no .NET runtime pack route for {target}")
    if not context.online:
        raise Unsupported("the runtime pack comes from NuGet; pass --online")
    dotnet = context.tool("dotnet")
    project = _dotnet_project(context, unit, *_dotnet_files(context, unit))
    folder = context.out / "bin"
    artifact = folder / (unit.name + target.executable_suffix)
    return Plan("dotnet-self-contained", (step(dotnet, "publish", project, "-c", "Release", "-r", target.dotnet,
                                               "--self-contained", "-o", folder, "-nodeReuse:false",
                                               "-p:UseSharedCompilation=false", "-v:q", "-nologo", env=_DOTNET_ENV),),
                (str(artifact),), ("{artifact}",))


def mono(context: Context, unit: Unit) -> Plan:
    _entry(unit, ".cs")
    artifact = context.out / f"{unit.name}.exe"
    context.tool("mono")
    return Plan("mono", (step(context.tool("mcs"), f"-out:{artifact}", unit.entry, *unit.files),), (str(artifact),),
                ("mono", "{artifact}"), portable=True)


def scala_jar(context: Context, unit: Unit) -> Plan:
    entry = _entry(unit, ".scala")
    compiler = context.tool("scalac")
    context.tool("java")
    home = Path(compiler).resolve().parent.parent
    libraries = sorted(home.glob("maven2/org/scala-lang/scala*-library*/*/scala*-library*.jar")) or sorted(home.glob("lib/scala*-library*.jar"))
    if not libraries:
        raise Unavailable("scala-library")
    text = context.read(entry)
    match = (re.search(r"@main\s+def\s+(\w+)", text)
             or re.search(r"\bobject\s+(\w+)(?:\s+extends\s+App\b|[\s\S]*?\bdef\s+main\s*\()", text))
    if not match:
        raise Unsupported(f"no main in {entry}")
    package = _package(context, entry)
    main = f"{package}.{match[1]}" if package else match[1]
    artifact = context.out / f"{unit.name}.jar"
    return Plan("scala-jar", (step(compiler, "-d", artifact, *_package_files(context, unit, ".scala")),), (str(artifact),),
                ("java", "-cp", os.pathsep.join(["{artifact}", *map(str, libraries)]), main), portable=True)


def dart_exe(context: Context, unit: Unit) -> Plan:
    target = context.target
    entry = _entry(unit, ".dart")
    cross = []
    if not target.is_host:
        arch = {"x86_64": "x64", "aarch64": "arm64", "arm": "arm", "riscv64": "riscv64"}.get(target.arch)
        if target.os != "linux" or not arch or target.abi.startswith("musl"):
            raise Unsupported(f"dart compile exe has no route to {target}")
        if not context.online:
            raise Unsupported("dart downloads the target runtime; pass --online")
        cross = ["--target-os", "linux", "--target-arch", arch]
    artifact = context.out / (unit.name + target.executable_suffix)
    return Plan("dart-exe", (step(context.tool("dart"), "compile", "exe", *cross, entry, "-o", artifact),),
                (str(artifact),), ("{artifact}",))


def dart_js(context: Context, unit: Unit) -> Plan:
    entry = _entry(unit, ".dart")
    if re.search(r"import\s+['\"]dart:(?:io|ffi|isolate|mirrors)['\"]", context.read(entry)):
        raise Unsupported("dart:io, dart:ffi, dart:isolate and dart:mirrors do not exist in JavaScript")
    artifact = context.out / f"{unit.name}.js"
    loader = "globalThis.self=globalThis;require(process.argv[1])"
    return Plan("dart-js", (step(context.tool("dart"), "compile", "js", "--no-source-maps", entry, "-o", artifact),),
                (str(artifact),), ("node", "-e", loader, "{artifact}"), portable=True)


def erlang_escript(context: Context, unit: Unit) -> Plan:
    entry = _entry(unit, ".erl")
    if not re.search(r"^main\s*\(\s*[\w\[]", context.read(entry), re.M):
        raise Unsupported(f"{entry} needs main/1")
    context.tool("escript")
    beams = context.out / "ebin"
    beams.mkdir(parents=True, exist_ok=True)
    artifact = context.out / unit.name
    pack = ("[Out, Dir, Main] = init:get_plain_arguments(), "
            "Files = [begin {ok, B} = file:read_file(F), {filename:basename(F), B} end"
            " || F <- filelib:wildcard(filename:join(Dir, \"*.beam\"))], "
            "ok = escript:create(Out, [shebang, {emu_args, \"-escript main \" ++ Main}, {archive, Files, []}]), "
            "ok = file:change_mode(Out, 8#755), halt().")
    return Plan("erlang-escript", (step(context.tool("erlc"), "-o", beams, entry, *(name for name in unit.files if name.endswith(".erl"))),
                                   step(context.tool("erl"), "-noshell", "-eval", pack, "-extra", artifact, beams, PurePosixPath(entry).stem)),
                (str(artifact),), ("escript", "{artifact}"), portable=True)


def elixir_escript(context: Context, unit: Unit) -> Plan:
    entry = _entry(unit, ".ex")
    match = re.search(r"^\s*defmodule\s+([\w.]+)", context.read(entry), re.M)
    if not match:
        raise Unsupported(f"no module in {entry}")
    context.tool("escript")
    project = context.out / "project"
    project.mkdir(parents=True, exist_ok=True)
    artifact = context.out / unit.name
    paths = ", ".join(_elixir_string(str(context.work / name)) for name in (entry, *unit.files) if name.endswith(".ex"))
    (project / "mix.exs").write_text(f"""defmodule Fca.MixProject do
  use Mix.Project

  def project do
    [app: :fca_app, version: "0.1.0", elixirc_paths: [{paths}],
     escript: [main_module: {match[1]}, path: {_elixir_string(str(artifact))}]]
  end
end
""")
    return Plan("elixir-escript", (step(context.tool("mix"), "escript.build", cwd=str(project), env={"MIX_ENV": "prod", "MIX_OS_CONCURRENCY_LOCK": "0"}),),
                (str(artifact),), ("escript", "{artifact}"), portable=True)


def _elixir_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("#{", "\\#{") + '"'


register(Adapter("java", "language", ("Java",), (java_jar, android_dex), main=r"\bstatic\s+(?:final\s+)?void\s+main\s*\("))
register(Adapter("kotlin", "language", ("Kotlin",), (kotlin_jar,), main=r"^\s*(?:suspend\s+)?fun\s+main\s*\("))
register(Adapter("csharp", "language", ("C#",), (dotnet_self_contained, dotnet_portable, mono),
                 main=r"\bstatic\s+(?:async\s+)?(?:void|int|(?:[\w.]+\.)?Task(?:<int>)?)\s+Main\s*\("))
register(Adapter("fsharp", "language", ("F#",), (dotnet_self_contained, dotnet_portable), main=r"\[<\s*EntryPoint\s*>\]"))
register(Adapter("scala", "language", ("Scala",), (scala_jar,), main=r"@main\s+def\b|\bextends\s+App\b|\bdef\s+main\s*\("))
register(Adapter("dart", "language", ("Dart",), (dart_exe, dart_js), main=r"^\s*(?:void\s+|Future<\w+>\s+)?main\s*\("))
register(Adapter("erlang", "language", ("Erlang",), (erlang_escript,), main=r"^main\s*\("))
register(Adapter("elixir", "language", ("Elixir",), (elixir_escript,), main=r"^\s*def\s+main\b", runs_project_code=True))
