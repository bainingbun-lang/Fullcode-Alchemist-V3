from __future__ import annotations

import fcntl
import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from fca.analysis.diagnostics import parse
from fca.languages.registry import ADAPTERS, Context, Plan, Tree, Unavailable, Unit, Unsupported, detect
from fca.platform import runner
from fca.platform.binaries import identify, matches
from fca.platform.targets import Target
from fca.platform.tools import TOOLS, find, install_hint

SCHEMA = 1


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sync(source: Path, work: Path, tree: Tree) -> str:
    work.mkdir(parents=True, exist_ok=True)
    record = work.with_name(work.name + ".files.json")
    before = json.loads(record.read_text()) if record.is_file() else {}
    after = {}
    digest = hashlib.sha256()
    for name in tree.files:
        path, target = source / name, work / name
        if not path.is_file():
            continue
        info = path.stat()
        stamp = [info.st_size, info.st_mtime_ns]
        known = before.get(name)
        if not known or known[:2] != stamp or not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.unlink(missing_ok=True)
            shutil.copy2(path, target)
            if known:
                os.utime(target)
            known = [*stamp, _digest(path)]
        after[name] = known
        digest.update(f"{name}\0{known[2]}\0".encode())
    for name in before.keys() - after.keys():
        (work / name).unlink(missing_ok=True)
    record.write_text(json.dumps(after))
    return digest.hexdigest()


def _wait_for_memory(limit: int = 60) -> None:
    needed = int(os.environ.get("FCA_MIN_FREE_MB", "1200")) * 1024
    for _ in range(limit):
        try:
            available = int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
        except (OSError, IndexError):
            return
        if available >= needed:
            return
        time.sleep(1)


def _execute(plan: Plan, context: Context, log, timeout: int) -> tuple[int, str]:
    output = ""
    for item in plan.steps:
        env = {**os.environ, "CI": "1", "NO_COLOR": "1", **{key: str(value) for key, value in item.env.items()}}
        _wait_for_memory()
        cwd = context.work / item.cwd
        cwd.mkdir(parents=True, exist_ok=True)
        log.write(f"$ {' '.join(item.argv)}\n")
        with tempfile.TemporaryFile("w+", errors="replace") as captured:
            process = subprocess.Popen(runner.executable(item.argv), cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=captured,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = process.wait(timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                code = 124
            except BaseException:
                os.killpg(process.pid, signal.SIGKILL)
                raise
            captured.seek(0)
            text = captured.read()
        log.write(text)
        output += text
        if code:
            return code, output + (f"\nerror: timed out after {timeout} s" if code == 124 else "")
    return 0, output


def _artifacts(plan: Plan, context: Context) -> list[Path]:
    found = []
    for pattern in plan.artifacts:
        path = Path(pattern)
        base = Path(path.anchor) if path.is_absolute() else context.work
        relative = path.relative_to(path.anchor).as_posix() if path.is_absolute() else pattern
        if any(mark in relative for mark in "*?["):
            found += [item for item in sorted(base.glob(relative)) if item.is_file()]
        elif (base / relative).is_file():
            found.append(base / relative)
    return list(dict.fromkeys(found))


def _describe(paths: list[Path], output: Path) -> list[dict]:
    return [{"path": path.relative_to(output).as_posix() if path.is_relative_to(output) else str(path),
             "size": path.stat().st_size, "sha256": _digest(path), **identify(path)} for path in paths]


def _fingerprint(plan: Plan, unit: Unit, target: Target, sources: str) -> str:
    tools = {item.argv[0] for item in plan.steps}
    versions = sorted(f"{found.path}={found.version}" for name, tool in TOOLS.items()
                      if tools & {shutil.which(command) for command in tool.commands} and (found := find(name)))
    payload = [SCHEMA, unit.ident, str(target), sources, plan.name, versions, list(plan.artifacts), list(plan.run),
               [[list(item.argv), sorted(item.env.items()), item.cwd] for item in plan.steps]]
    return hashlib.sha256(json.dumps(payload, default=str).encode()).hexdigest()


def _run_plan(plan: Plan, context: Context, output: Path, target: Target, paths: list[Path]) -> dict:
    argv = [part.replace("{artifact}", str(paths[0]) if paths else "") for part in plan.run]
    return runner.run(target, argv, context.work)


@contextmanager
def _slot():
    count = max(1, int(os.environ.get("FCA_BUILD_SLOTS", "1")))
    files = [(Path(tempfile.gettempdir()) / f"fca-build-{index}.lock").open("w") for index in range(count)]
    try:
        while True:
            for item in files:
                try:
                    fcntl.flock(item, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    yield
                    return
                except BlockingIOError:
                    continue
            time.sleep(0.5)
    finally:
        for item in files:
            item.close()


def build_group(group: list[Unit], target: Target, source: Path, output: Path, tree: Tree, *, trust: bool, online: bool,
                jobs: int, run: bool, timeout: int, plan_filter: str = "") -> dict:
    attempts = []
    base = {"unit": group[0].ident, "root": group[0].root, "languages": list(group[0].languages), "target": str(target)}
    work = output / "work" / str(target)
    sources = sync(source, work, tree)
    for unit in group:
        adapter = ADAPTERS[unit.adapter]
        if adapter.runs_project_code and not trust:
            attempts.append({"adapter": adapter.name, "status": "untrusted", "reason": "runs the project's build scripts; pass --trust"})
            continue
        for make_plan in adapter.plans:
            slug = f"{unit.ident.replace('/', '__')}"
            context = Context(target, work / unit.root, output / "out" / str(target) / slug / make_plan.__name__.strip("_"),
                              online, jobs)
            attempt = {"adapter": adapter.name, "plan": make_plan.__name__.strip("_")}
            try:
                plan = make_plan(context, unit)
            except Unavailable as exc:
                attempts.append({**attempt, "status": "unavailable", "reason": f"missing {exc}: {install_hint(str(exc))}"})
                continue
            except Unsupported as exc:
                attempts.append({**attempt, "status": "unsupported", "reason": str(exc)})
                continue
            attempt["plan"] = plan.name
            if plan_filter and plan_filter not in plan.name:
                continue
            key = _fingerprint(plan, unit, target, sources)
            record = context.out.with_name(context.out.name + ".json")
            paths = _artifacts(plan, context)
            saved = json.loads(record.read_text()) if record.is_file() else {}
            started = time.monotonic()
            if saved.get("key") == key and paths and saved["artifacts"] == _describe(paths, output):
                status, diagnostics = "cached", saved["diagnostics"]
            else:
                record.unlink(missing_ok=True)
                for path in paths:
                    path.unlink()
                context.out.mkdir(parents=True, exist_ok=True)
                with context.out.with_name(context.out.name + ".log").open("w") as log:
                    try:
                        code, text = _execute(plan, context, log, timeout)
                    except OSError as exc:
                        code, text = 127, f"error: {exc}"
                diagnostics = [item.as_dict() for item in parse(text, context.work)][:200]
                paths = _artifacts(plan, context)
                wrong = [item for item in _describe(paths, output) if not matches(item, target)] if not plan.portable else []
                if code or not paths or wrong:
                    reason = (f"exit code {code}" if code else "the build ended without the expected artifacts" if not paths
                              else f"built for {wrong[0]['format']} {wrong[0]['arch']} instead of {target}")
                    attempts.append({**attempt, "status": "failed", "reason": reason, "diagnostics": diagnostics,
                                     "tail": text[-1500:]})
                    continue
                for path in paths:
                    if identify(path)["kind"] == "executable":
                        path.chmod(path.stat().st_mode | 0o111)
                status = "built"
                record.write_text(json.dumps({"key": key, "artifacts": _describe(paths, output), "diagnostics": diagnostics}))
            result = {**base, "unit": unit.ident, "status": status, "adapter": adapter.name, "plan": plan.name,
                      "seconds": round(time.monotonic() - started, 1), "artifacts": _describe(paths, output),
                      "diagnostics": diagnostics, "attempts": attempts}
            library = plan.run[:1] == ("{artifact}",) and paths[0].parent.name == "lib"
            if run and plan.run and not library:
                result["run"] = _run_plan(plan, context, output, target, paths)
            return result
    states = {item["status"] for item in attempts}
    status = next((name for name in ("failed", "untrusted", "unavailable") if name in states), "unsupported")
    return {**base, "status": status, "attempts": attempts}


def build(source: Path, output: Path, targets=("host",), *, trust=False, online=False, jobs=2, run=False, only=(),
          timeout=1800, plan="") -> dict:
    source, output = Path(source).resolve(), Path(output).resolve()
    if not source.is_dir():
        raise ValueError(f"not a directory: {source}")
    if output == source or output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError("--output must be outside the source")
    groups = detect(source)
    if only:
        groups = [kept for group in groups if (kept := [unit for unit in group if unit.adapter in only or set(unit.languages) & set(only)])]
    if not groups:
        raise ValueError("no known language or build system found")
    output.mkdir(parents=True, exist_ok=True)
    tree = Tree(source)
    results = []
    with _slot():
        for name in targets:
            for group in groups:
                results.append(build_group(group, Target.parse(name), source, output, tree, trust=trust, online=online,
                                           jobs=jobs, run=run, timeout=timeout, plan_filter=plan))
    report = {"schema_version": SCHEMA, "source": str(source), "skipped_links": tree.skipped, "results": results}
    (output / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return report
