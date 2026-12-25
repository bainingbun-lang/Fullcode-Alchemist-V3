from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from fca.platform.binaries import identify
from fca.platform.targets import Target, host

_WASI = """import {WASI} from 'node:wasi';import {readFile} from 'node:fs/promises';
const [file,...args]=process.argv.slice(1);const wasi=new WASI({version:'preview1',args:[file,...args],env:{},preopens:{'.':'.'}});
const module=await WebAssembly.compile(await readFile(file));
const instance=await WebAssembly.instantiate(module,wasi.getImportObject());process.exitCode=wasi.start(instance)??0;"""


def executable(argv) -> list[str]:
    path = shutil.which(argv[0]) or argv[0]
    try:
        with open(path, "rb") as stream:
            first = stream.readline(256)
    except OSError:
        return list(argv)
    words = first[2:].decode("utf-8", "replace").split() if first.startswith(b"#!") else []
    if not words or os.path.exists(words[0]):
        return list(argv)
    if words[0].endswith("/env"):
        words = [word for word in words[1:] if word != "-S"]
    program = shutil.which(os.path.basename(words[0])) if words else None
    return [program, *words[1:], path, *argv[1:]] if program else list(argv)


def command(target: Target, argv: list[str]) -> tuple[list[str], str] | None:
    path = Path(argv[0])
    info = identify(path) if path.is_file() else {"format": "command"}
    if info["format"] == "WebAssembly":
        if shutil.which("wasmtime"):
            return ["wasmtime", *argv], "wasmtime"
        return (["node", "--no-warnings", "--input-type=module", "-e", _WASI, "--", *argv], "node-wasi") if shutil.which("node") else None
    if info["format"] in ("command", "script", "data"):
        return executable(argv), "host"
    if info["format"] == "PE":
        return (["wine", *argv], "wine") if shutil.which("wine") and target.arch == host().arch else None
    if info["format"] == "ELF":
        if target.is_host or (info["arch"] == host().arch and target.os == "linux" and not info["interpreter"]
                              and host().os in ("linux", "android")):
            return list(argv), "host"
        if target.os == "linux" and not info["interpreter"] and shutil.which(target.qemu):
            return [target.qemu, *argv], target.qemu
    return None


def run(target: Target, argv: list[str], cwd: Path, timeout: int = 120) -> dict:
    prepared = command(target, argv)
    if prepared is None:
        return {"status": "not-run", "reason": f"nothing here can execute {target} programs"}
    line, engine = prepared
    env = dict(os.environ)
    if engine.startswith("qemu"):
        env.pop("LD_PRELOAD", None)
    try:
        result = subprocess.run(line, cwd=cwd, env=env, text=True, errors="replace", capture_output=True,
                                timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "engine": engine}
    except OSError as exc:
        return {"status": "failed", "engine": engine, "reason": str(exc)}
    return {"status": "passed" if result.returncode == 0 else "failed", "engine": engine, "exit_code": result.returncode,
            "stdout": result.stdout[-4000:], "stderr": result.stderr[-2000:]}
