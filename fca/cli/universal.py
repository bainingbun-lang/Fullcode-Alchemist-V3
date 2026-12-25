from __future__ import annotations

import json
import signal
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

from fca.analysis.importer import import_project
from fca.build.universal import build
from fca.languages.registry import ADAPTERS, detect, load_adapters
from fca.verify.matrix import run_matrix
from fca.platform.targets import KNOWN, Target, host
from fca.platform.tools import inventory

COMMANDS = ("build", "ecosystems", "toolchains", "targets", "adapters", "matrix")


def add_universal(commands) -> None:
    make = commands.add_parser("build", help="detect languages and build systems and build them for one or more targets")
    make.add_argument("source", type=Path)
    make.add_argument("--output", type=Path, required=True, help="directory outside the source; reused as a cache")
    make.add_argument("--target", action="append", default=[], help="host, windows, wasm, riscv64-linux-musl... (repeatable)")
    make.add_argument("--trust", action="store_true", help="run the project's build scripts")
    make.add_argument("--online", action="store_true", help="allow package managers to download dependencies")
    make.add_argument("--run", action="store_true", help="also execute the result when this machine can")
    make.add_argument("--only", action="append", default=[], help="adapter or language name (repeatable)")
    make.add_argument("--plan", default="", help="only use plans whose name contains this text")
    make.add_argument("--jobs", type=int, default=2)
    make.add_argument("--timeout", type=int, default=1800, help="seconds allowed for each step")
    make.add_argument("--json", action="store_true")
    look = commands.add_parser("ecosystems", help="list the units found in a project and the adapters for each one")
    look.add_argument("source", type=Path)
    tools = commands.add_parser("toolchains", help="list compilers, runtimes and build tools and how to install the missing ones")
    tools.add_argument("--json", action="store_true")
    grid = commands.add_parser("matrix", help="build and run the fixtures, and record what really works")
    grid.add_argument("names", nargs="*", help="fixtures (default: all)")
    grid.add_argument("--fixtures", type=Path, default=Path("tests/fixtures/polyglot"))
    grid.add_argument("--output", type=Path, required=True)
    grid.add_argument("--record", type=Path, default=Path("compatibility.json"))
    grid.add_argument("--target", action="append", default=[])
    grid.add_argument("--online", action="store_true")
    grid.add_argument("--timeout", type=int, default=240)
    commands.add_parser("targets", help="list known targets")
    commands.add_parser("adapters", help="list registered adapters, plugins included")


def _print_result(item: dict) -> None:
    print(f"{item['status']:<12}{item['target']:<26}{item['unit']}  {item.get('plan', '')}")
    for artifact in item.get("artifacts", [])[:5]:
        print(f"{'':12}{artifact['format']} {artifact['arch']} {artifact['path']}")
    if "run" in item:
        run = item["run"]
        print(f"{'':12}run: {run['status']} {run.get('engine', '')} {run.get('reason', '')} {run.get('stdout', '').strip()[:200]}")
    if item["status"] not in ("built", "cached"):
        for attempt in item["attempts"]:
            print(f"{'':12}{attempt['adapter']}/{attempt.get('plan', '')}: {attempt['status']}: {attempt['reason']}")
            for found in [entry for entry in attempt.get("diagnostics", []) if entry["severity"] == "error"][:5]:
                print(f"{'':14}{found['file']}:{found['line']} {found['message']}")


def run_universal(args) -> int:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    if args.command == "toolchains":
        rows = inventory()
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        for row in rows:
            print(f"{'yes' if row['available'] else 'no':<4}{row['tool']:<12}{row['version'] or row['install']}")
        return 0
    if args.command == "matrix":
        names = args.names or sorted(path.name for path in args.fixtures.iterdir() if path.is_dir())
        pairs = [(name, target) for target in args.target or ["host"] for name in names]
        rows = run_matrix(args.fixtures, args.output, args.record, pairs, online=args.online, timeout=args.timeout)
        return 2 if any(row["level"] == "fallo" for row in rows) else 0
    if args.command == "targets":
        print(f"host: {host()}")
        for name in KNOWN:
            target = Target.parse(name)
            print(f"{name:<28}rust={target.rust}  go={'/'.join(list(target.go.values())[:2]) if target.go else '-'}  dotnet={target.dotnet or '-'}")
        return 0
    if args.command == "adapters":
        load_adapters()
        for item in sorted(ADAPTERS.values(), key=lambda entry: (entry.kind, entry.name)):
            print(f"{item.kind:<13}{item.name:<14}{', '.join(item.languages)[:70]}")
        return 0
    if args.command == "ecosystems":
        if args.source.is_dir():
            groups = detect(args.source)
        else:
            with tempfile.TemporaryDirectory(prefix="fca-detect-") as temp:
                groups = detect(import_project(args.source, Path(temp) / "project", None))
        print(json.dumps([[asdict(unit) for unit in group] for group in groups], indent=2, ensure_ascii=False))
        return 0
    report = build(args.source, args.output, args.target or ["host"], trust=args.trust, online=args.online, jobs=args.jobs,
                   run=args.run, only=tuple(args.only), timeout=args.timeout, plan=args.plan)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for item in report["results"]:
            _print_result(item)
    good = all(item["status"] in ("built", "cached") and item.get("run", {}).get("status") not in ("failed", "timeout")
               for item in report["results"])
    return 0 if good else 2
