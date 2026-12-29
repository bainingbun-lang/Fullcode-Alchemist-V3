"""Ports FCA knows by heart: the patch and build settings that no general rule would find."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from fca.engine import desktopgl, native, qt, qt5apk, recipes

PORTS = Path(__file__).with_name("ports")


def find(source: Path) -> dict | None:
    for file in sorted(PORTS.glob("*/port.json")):
        port = json.loads(file.read_text())
        if all((source / name).is_file() and text in (source / name).read_text(errors="replace")
               for name, text in port["match"].items()):
            return {**port, "folder": file.parent}
    return None


def build(port: dict, source: Path, output: Path, *, jobs: int = 2) -> Path:
    folder, sysroot = port["folder"], native.ndk_sysroot()
    copy, prefix, tree = output / "source", output / "deps", output / "build"
    output.mkdir(parents=True, exist_ok=True)
    if not copy.exists():
        partial = output / "source.partial"
        shutil.rmtree(partial, ignore_errors=True)
        shutil.copytree(source, partial, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        patch = subprocess.run(["patch", "-p1", "-N", "-d", str(partial), "-i", str(folder / port["patch"])],
                               capture_output=True, text=True)
        if patch.returncode:
            raise ValueError(f"the {port['name']} port was written for {port['written_for']}; its patch failed:\n"
                             + patch.stdout[-600:])
        partial.rename(copy)
    shutil.rmtree(prefix, ignore_errors=True)
    for name in port["recipes"]:
        print(f"library: {name}", flush=True)
        shutil.copytree(recipes.build(name, sysroot, native.Configuration), prefix, dirs_exist_ok=True, symlinks=True)
    if port.get("desktop_gl"):
        desktopgl.build(sysroot, prefix)
    print(f"Qt {port['qt']}", flush=True)
    android = qt.fetch5(tuple(port["qt_modules"]), port["qt"])
    if (folder / "include").is_dir():
        shutil.copytree(folder / "include", prefix / "include", dirs_exist_ok=True)
    values = {"{prefix}": str(prefix), "{qt}": str(android), "{source}": str(copy), "{sysroot}": str(sysroot)}
    with (output / "prebuild.log").open("w") as log:
        script = subprocess.run(["bash", "-e", str(folder / "prebuild.sh")], stdout=log, stderr=subprocess.STDOUT,
                                env={**os.environ, "SOURCE": str(copy), "DEPS": str(prefix), "SYSROOT": str(sysroot)})
    if script.returncode:
        raise ValueError(f"cannot prepare {port['name']}: see {output / 'prebuild.log'}")
    defines = list(port["defines"])
    for key, value in values.items():
        defines = [item.replace(key, value) for item in defines]
    configuration = native.Configuration(copy / port["cmake"], tree, sysroot, tuple(defines))
    configuration.prefixes = [prefix, android]
    if not (tree / "build.ninja").is_file() and not configuration.run():
        raise ValueError(f"cannot configure {port['name']}: see {output / 'configure.log'}")
    print("compiling", flush=True)
    environment = {**os.environ}
    if "PREFIX" in environment:
        environment["LD_LIBRARY_PATH"] = f"{environment['PREFIX']}/lib"
    with (output / "build.log").open("w") as log:
        targets = [Path(name).name for name in (port["program"], *port.get("helpers", ()))]
        made = subprocess.run(["cmake", "--build", str(tree), "-j", str(jobs), "--target", *targets],
                              stdout=log, stderr=subprocess.STDOUT, env=environment)
    if made.returncode:
        raise ValueError(f"cannot compile {port['name']}: see {output / 'build.log'}")
    return qt5apk.package(port, copy, tree, output / "apk", sysroot, android, prefix)
