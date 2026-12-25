from __future__ import annotations

import os
from pathlib import Path

from fca.languages.registry import Adapter, Context, Plan, Unavailable, Unit, Unsupported, language_of, register, step

_C = ("C", "C++", "Objective-C", "Objective-C++")
_ZIG_FREE = ("android", "ios", "emscripten", "freestanding", "illumos")


def _sources(unit: Unit, *languages: str) -> list[str]:
    return [name for name in dict.fromkeys((unit.entry, *unit.files)) if name and language_of(name) in languages]


def _plan(name: str, context: Context, unit: Unit, *steps, artifact: Path | None = None, run: bool = True) -> Plan:
    artifact = artifact or _program(context, unit)
    return Plan(name, steps, (str(artifact),), ("{artifact}",) if run else ())


def _program(context: Context, unit: Unit) -> Path:
    return context.out / (unit.name + context.target.executable_suffix)


def _need_entry(unit: Unit) -> None:
    if not unit.entry:
        raise Unsupported("no program entry point found: this looks like a library without a build system")


def _cxx(sources: list[str]) -> bool:
    return any(language_of(name) in ("C++", "Objective-C++") for name in sources)


def _objc(sources: list[str]) -> list[str]:
    return ["-lobjc"] if any((language_of(name) or "").startswith("Objective") for name in sources) else []


def _static(context: Context) -> list[str]:
    return ["-static"] if context.target.os == "linux" and context.target.abi.startswith("musl") else []


def zig_target(context: Context) -> str:
    target = context.target
    if target.os in _ZIG_FREE or target.abi == "msvc":
        raise Unsupported(f"zig carries no C library for {target}")
    return target.zig


def _include_flags(context: Context) -> list[str]:
    return ["-I.", *(["-Iinclude"] if (context.work / "include").is_dir() else [])]


def android_clang(context: Context) -> list[str]:
    target = context.target
    triple = {"arm": "arm-linux-androideabi", "x86": "i686-linux-android"}.get(target.arch, f"{target.arch}-linux-android")
    prefix = Path(os.environ.get("PREFIX", "/usr"))
    deps = Path(os.environ.get("FCA_DEPS", Path.home() / "fca-deps"))
    root = Path(os.environ.get("NDK_SYSROOT", deps / "ndk/sysroot"))
    if (root / "usr/lib" / triple).is_dir():
        return [context.tool("clang"), f"--target={target.llvm}", f"--sysroot={root}"]
    multilib = prefix / triple / "lib"
    if (multilib / "libc.so").exists() or (multilib / "libc.a").exists():
        return [context.tool("clang"), f"--target={target.llvm}", f"-L{multilib}", f"-B{multilib}",
                "-Wno-unused-command-line-argument"]
    raise Unsupported(f"no Android sysroot for {triple}: set NDK_SYSROOT")


def host_compiler(context: Context, unit: Unit) -> Plan:
    context.host_only()
    _need_entry(unit)
    sources = _sources(unit, *_C)
    compiler = context.tool("cxx" if _cxx(sources) else "cc")
    return _plan("host-compiler", context, unit, step(compiler, "-O2", *_include_flags(context), *sources, "-o",
                                                       _program(context, unit), "-lm", *_objc(sources)))


def zig_cc(context: Context, unit: Unit) -> Plan:
    target = zig_target(context)
    context.target.is_host and _refuse("the host compiler covers this target")
    _need_entry(unit)
    sources = _sources(unit, *_C)
    if _objc(sources):
        raise Unsupported("Objective-C needs a runtime library for the target")
    return _plan("zig-cc", context, unit, step(context.tool("zig"), "c++" if _cxx(sources) else "cc", "-target", target, "-O2",
                                                *_static(context), *_include_flags(context), *sources, "-o",
                                                _program(context, unit)))


def _refuse(reason: str) -> None:
    raise Unsupported(reason)


def mingw(context: Context, unit: Unit) -> Plan:
    if context.target.os != "windows" or context.target.abi != "gnu":
        raise Unsupported("mingw only builds Windows programs")
    _need_entry(unit)
    sources = _sources(unit, *_C)
    if context.target.arch != "x86_64":
        raise Unsupported("this mingw plan is x86_64 only")
    compiler = context.tool("mingw")
    if _cxx(sources):
        compiler = compiler.replace("-clang", "-clang++").replace("-gcc", "-g++")
    return _plan("mingw", context, unit, step(compiler, "-O2", "-static", *_include_flags(context), *sources, "-o",
                                               _program(context, unit)))


def android_ndk(context: Context, unit: Unit) -> Plan:
    if context.target.os != "android":
        raise Unsupported("only for Android")
    _need_entry(unit)
    sources = _sources(unit, *_C)
    compiler, *flags = android_clang(context)
    return _plan("android-ndk", context, unit, step(compiler + ("++" if _cxx(sources) else ""), *flags, "-O2", "-fPIE", "-pie",
                                                     *_include_flags(context), *sources, "-o", _program(context, unit), "-lm",
                                                     *(["-static-libstdc++"] if _cxx(sources) else [])))


def emscripten(context: Context, unit: Unit) -> Plan:
    if context.target.os != "emscripten":
        raise Unsupported("only for the web target")
    _need_entry(unit)
    artifact = context.out / f"{unit.name}.js"
    plan = _plan("emscripten", context, unit, step(context.tool("emcc"), "-O2", *_include_flags(context),
                                                    *_sources(unit, "C", "C++"), "-o", artifact), artifact=artifact, run=False)
    return Plan(plan.name, plan.steps, (str(artifact), str(artifact.with_suffix(".wasm"))), ("node", "{artifact}"))


def freestanding_objects(context: Context, unit: Unit) -> Plan:
    if context.target.os != "freestanding":
        raise Unsupported("only for targets without an operating system")
    sources = _sources(unit, "C", "C++")
    triple = {"thumb": "thumbv7m-none-eabi", "riscv32": "riscv32-unknown-elf", "avr": "avr"}.get(
        context.target.arch, f"{context.target.arch}-none-elf")
    cpu = ["-mmcu=atmega328p"] if context.target.arch == "avr" else []
    objects = [context.out / f"{index}-{Path(name).stem}.o" for index, name in enumerate(sources)]
    archive = context.out / f"lib{unit.name}.a"
    steps = [step(context.tool("clang"), f"--target={triple}", *cpu, "-ffreestanding", "-Os", *_include_flags(context),
                  "-c", name, "-o", item) for name, item in zip(sources, objects)]
    return _plan("freestanding-objects", context, unit, *steps, step(context.tool("llvm-ar"), "rcs", archive, *objects),
                 artifact=archive, run=False)


def tiny_cc(context: Context, unit: Unit) -> Plan:
    context.host_only()
    _need_entry(unit)
    return _plan("tcc", context, unit, step(context.tool("tcc"), *_include_flags(context), *_sources(unit, "C"), "-o",
                                             _program(context, unit)))


def rustc(context: Context, unit: Unit) -> Plan:
    _need_entry(unit)
    compiler = context.tool("rustc")
    target = context.target
    flags = []
    if not target.is_host:
        installed = Path(compiler).resolve().parent.parent / "lib/rustlib" / target.rust
        if not installed.is_dir():
            raise Unavailable(f"rust-std for {target.rust}")
        flags = ["--target", target.rust]
        if target.os == "android":
            linker, *extra = android_clang(context)
            flags += ["-C", f"linker={linker}", *(item for flag in extra for item in ("-C", f"link-arg={flag}"))]
    return _plan("rustc", context, unit, step(compiler, "--edition=2021", "-O", *flags, unit.entry, "-o", _program(context, unit)))


def zig(context: Context, unit: Unit) -> Plan:
    _need_entry(unit)
    if context.target.os in ("android", "emscripten") and not context.target.is_host or context.target.abi == "msvc":
        raise Unsupported(f"zig carries no C library for {context.target}")
    triple = f"{context.target.arch}-linux-musl" if context.target.is_host else context.target.zig
    return _plan("zig-build-exe", context, unit, step(context.tool("zig"), "build-exe", unit.entry, "-target", triple,
                                                       "-O", "ReleaseSafe", f"-femit-bin={_program(context, unit)}"))


def go_build(context: Context, unit: Unit) -> Plan:
    env = context.target.go
    if env is None:
        raise Unsupported(f"Go has no port for {context.target}")
    _need_entry(unit)
    if context.target.os == "android" and not context.target.is_host:
        env = {**env, "CGO_ENABLED": "1", "CC": " ".join(android_clang(context))}
    files = [unit.entry, *(name for name in unit.files if "/" not in name and not name.endswith("_test.go"))]
    return _plan("go-build", context, unit, step(context.tool("go"), "build", "-trimpath", "-o", _program(context, unit), *files,
                                                  env={**env, "GO111MODULE": "off", "GOTOOLCHAIN": "local"}))


def swift(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _plan("swiftc", context, unit, step(context.tool("swiftc"), "-O", *_sources(unit, "Swift"), "-o",
                                                _program(context, unit)))


_NIM_OS = {"macos": "macosx", "wasi": "linux"}
_NIM_CPU = {"x86_64": "amd64", "x86": "i386", "aarch64": "arm64", "powerpc64le": "powerpc64el"}


def nim(context: Context, unit: Unit) -> Plan:
    _need_entry(unit)
    target = context.target
    flags = [f"--nimcache:{context.out / 'nimcache'}", "-d:release", "--hints:off"]
    if not target.is_host:
        wrapper = compiler_wrappers(context)
        flags += [f"--os:{_NIM_OS.get(target.os, target.os)}", f"--cpu:{_NIM_CPU.get(target.arch, target.arch)}", "--cc:clang",
                  f"--clang.path:{wrapper}", "--clang.exe:cc", "--clang.linkerexe:cc", *(f"--passL:{flag}" for flag in _static(context))]
        if target.arch == "wasm32":
            raise Unsupported("Nim has no WASI runtime here")
    return _plan("nim-c", context, unit, step(context.tool("nim"), "c", *flags, f"-o:{_program(context, unit)}", unit.entry))


def compiler_wrappers(context: Context) -> Path:
    target = zig_target(context)
    folder = context.out / "wrappers"
    folder.mkdir(parents=True, exist_ok=True)
    zig_path = context.tool("zig")
    for name in ("cc", "c++", "ar", "ranlib"):
        path = folder / name
        extra = f" -target {target}" if name in ("cc", "c++") else ""
        path.write_text(f'#!{context.tool("sh")}\nexec {zig_path} {name}{extra} "$@"\n')
        path.chmod(0o755)
    return folder


def crystal(context: Context, unit: Unit) -> Plan:
    context.host_only()
    _need_entry(unit)
    return _plan("crystal", context, unit, step(context.tool("crystal"), "build", "--release", "--no-debug", unit.entry, "-o",
                                                 _program(context, unit), env={"CRYSTAL_CACHE_DIR": context.out / "cache"}))


def ldc(context: Context, unit: Unit) -> Plan:
    context.host_only()
    return _plan("ldc2", context, unit, step(context.tool("ldc2"), "-O", f"-od={context.out}", f"-of={_program(context, unit)}",
                                              *_sources(unit, "D")))


def _fortran_order(context: Context, sources: list[str]) -> list[str]:
    import re
    defines, uses = {}, {}
    for name in sources:
        text = context.read(name)
        for module in re.findall(r"^\s*module\s+(?!procedure\b)(\w+)", text, re.I | re.M):
            defines[module.lower()] = name
        uses[name] = {item.lower() for item in re.findall(r"^\s*use\b(?:.*::)?\s*(\w+)", text, re.I | re.M)}
    ordered: list[str] = []

    def visit(name: str, trail: tuple) -> None:
        if name in ordered or name in trail:
            return
        for module in sorted(uses[name]):
            if module in defines and defines[module] != name:
                visit(defines[module], (*trail, name))
        ordered.append(name)

    for name in sources:
        visit(name, ())
    return ordered


def fortran(context: Context, unit: Unit) -> Plan:
    context.host_only()
    _need_entry(unit)
    return _plan("fortran", context, unit, step(context.tool("fortran"), "-O2",
                                                 *_fortran_order(context, _sources(unit, "Fortran")), "-o", _program(context, unit)))


def gnat(context: Context, unit: Unit) -> Plan:
    context.host_only()
    _need_entry(unit)
    return _plan("gnatmake", context, unit, step(context.tool("gnat"), "-O2", unit.entry, "-D", context.out, "-o",
                                                  _program(context, unit)))


def _assembly_arch(text: str) -> str:
    import re
    for arch, pattern in (("x86_64", r"\b(?:rax|rdi|rsi|rsp|syscall)\b"), ("aarch64", r"\bsvc\s+#?0|\b(?:adrp|x\d+)\b"),
                          ("riscv64", r"\becall\b"), ("x86", r"\b(?:eax|ebx|esp)\b|int\s+(?:\$)?0x80")):
        if re.search(pattern, text):
            return arch
    return ""


def assembly(context: Context, unit: Unit) -> Plan:
    _need_entry(unit)
    arch = _assembly_arch(context.read(unit.entry))
    if arch and arch != context.target.arch:
        raise Unsupported(f"the assembly is written for {arch}")
    if unit.entry.endswith((".asm", ".nasm")):
        raise Unsupported("Intel syntax files need nasm")
    triple = context.target.llvm if context.target.is_host else f"{context.target.arch}-unknown-linux-{context.target.abi or 'musl'}"
    if context.target.os not in ("linux", "android"):
        raise Unsupported("standalone assembly is only linked for Linux and Android")
    objects = [context.out / f"{index}.o" for index, _ in enumerate(_sources(unit, "Assembly"))]
    steps = [step(context.tool("clang"), f"--target={triple}", "-c", name, "-o", item)
             for name, item in zip(_sources(unit, "Assembly"), objects)]
    return _plan("clang-as", context, unit, *steps, step(context.tool("ld.lld"), "-static", *objects, "-o", _program(context, unit)))


def nasm(context: Context, unit: Unit) -> Plan:
    _need_entry(unit)
    formats = {("x86_64", "linux"): "elf64", ("x86", "linux"): "elf32"}
    form = formats.get((context.target.arch, context.target.os))
    if not form:
        raise Unsupported("nasm plans link x86 Linux programs only")
    sources = [name for name in _sources(unit, "Assembly") if name.endswith((".asm", ".nasm"))]
    if not sources:
        raise Unsupported("no Intel syntax files")
    objects = [context.out / f"{index}.o" for index, _ in enumerate(sources)]
    steps = [step(context.tool("nasm", "yasm"), "-f", form, name, "-o", item) for name, item in zip(sources, objects)]
    return _plan("nasm", context, unit, *steps, step(context.tool("ld.lld"), "-static", *objects, "-o", _program(context, unit)))


def wat(context: Context, unit: Unit) -> Plan:
    if context.target.arch != "wasm32":
        raise Unsupported("WebAssembly text only builds for wasm32")
    source = unit.entry or unit.files[0]
    return _plan("wat2wasm", context, unit, step(context.tool("wat2wasm"), source, "-o", _program(context, unit)))


register(Adapter("c-family", "language", _C, (host_compiler, zig_cc, mingw, android_ndk, emscripten, freestanding_objects, tiny_cc),
                 main=r"^\s*(?:int|void|auto|INT)\s+(?:WINAPI\s+|APIENTRY\s+)?w?(?:main|WinMain)\s*\("))
register(Adapter("rust", "language", ("Rust",), (rustc,), main=r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+main\s*\("))
register(Adapter("zig", "language", ("Zig",), (zig,), main=r"^\s*pub\s+fn\s+main\s*\("))
register(Adapter("go", "language", ("Go",), (go_build,), main=r"^func\s+main\s*\(\s*\)"))
register(Adapter("swift", "language", ("Swift",), (swift,), main=r"^@main\b"))
register(Adapter("nim", "language", ("Nim",), (nim,), main=r"^\s*when\s+isMainModule", runs_project_code=True))
register(Adapter("crystal", "language", ("Crystal",), (crystal,), runs_project_code=True))
register(Adapter("d", "language", ("D",), (ldc,), main=r"^\s*(?:void|int|auto)\s+main\s*\("))
register(Adapter("fortran", "language", ("Fortran",), (fortran,), main=r"^\s*(?i:program)\s+\w+"))
register(Adapter("ada", "language", ("Ada",), (gnat,)))
register(Adapter("assembly", "language", ("Assembly",), (assembly, nasm), main=r"^\s*(?:\.globa?l|global)\s+_?(?:start|main)\b"))
register(Adapter("wat", "language", ("WebAssembly",), (wat,)))
