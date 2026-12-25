from __future__ import annotations

import glob
import json
import re
import tomllib
from dataclasses import replace
from pathlib import PurePosixPath

from fca.languages.registry import Adapter, Context, Plan, Tree, Unit, Unsupported, language_of, register, step
from fca.languages.scripting import directory, interpreted_target, python_check

_NODE_ENV = {"NPM_CONFIG_UPDATE_NOTIFIER": "false", "npm_config_manage_package_manager_versions": "false",
             "pnpm_config_manage_package_manager_versions": "false"}
_PYTHON_ENV = {"PIP_DISABLE_PIP_VERSION_CHECK": "1", "UV_PYTHON_DOWNLOADS": "never", "POETRY_VIRTUALENVS_CREATE": "false"}
_GUARD = re.compile(r"^if\s+__name__\s*==\s*['\"]__main__['\"]", re.M)
_ENTRY_POINT = """import functools, importlib, sys
point, *paths = sys.argv[1:]
sys.path[:0] = paths
module, _, name = point.partition(":")
sys.argv[1:] = []
sys.exit(functools.reduce(getattr, name.split("."), importlib.import_module(module))())
"""


def _beside(tree: Tree, marker: str, *names: str) -> bool:
    return any(PurePosixPath(marker).with_name(name).as_posix() in tree.files for name in names)


def _uses(manager: str, *locks: str):
    def accepts(tree: Tree, marker: str) -> bool:
        return _beside(tree, marker, *locks) or bool(
            re.search(rf'"packageManager"\s*:\s*"{manager}@', tree.text(marker)))
    return accepts


def _package_json(context: Context) -> dict:
    try:
        package = json.loads(context.read("package.json"))
    except ValueError as exc:
        raise Unsupported(f"package.json is not valid JSON: {exc}")
    if not isinstance(package, dict):
        raise Unsupported("package.json is not an object")
    return package


def _node_plan(context: Context, manager: str, online: tuple, offline: tuple | None, pack: tuple) -> Plan:
    interpreted_target(context)
    tool = context.tool(manager)
    package = _package_json(context)
    if (context.work / "binding.gyp").is_file():
        context.host_only()
    steps = []
    count = sum(len(package.get(group) or {}) for group in ("dependencies", "devDependencies", "optionalDependencies"))
    if count or package.get("workspaces") or (context.work / "pnpm-workspace.yaml").is_file():
        if not context.online and offline is None:
            raise Unsupported(f"{count} dependencies to download; pass --online")
        steps.append(step(tool, *(online if context.online else offline), env=_NODE_ENV))
    has_build = "build" in (package.get("scripts") or {})
    if has_build:
        steps.append(step(tool, "run", "build", env=_NODE_ENV))
    artifacts = []
    if package.get("name") and package.get("version"):
        steps.append(step(tool, *pack, env=_NODE_ENV))
        artifacts.append(glob.escape(str(context.out)) + "/*.tgz")
    elif not has_build:
        raise Unsupported("package.json has neither name and version nor a build script")
    if has_build:
        artifacts += ["dist/**/*", "build/index.html", "out/index.html"]
    entry = package.get("bin") or package.get("main") or ("index.js" if (context.work / "index.js").is_file() else "")
    if isinstance(entry, dict):
        entry = next(iter(entry.values()), "")
    return Plan(f"{manager}-package", tuple(steps), tuple(artifacts), ("node", entry) if entry else (), portable=True)


def npm_package(context: Context, unit: Unit) -> Plan:
    locked = any((context.work / name).is_file() for name in ("package-lock.json", "npm-shrinkwrap.json"))
    install = ("ci" if locked else "install", "--no-audit", "--no-fund")
    return _node_plan(context, "npm", install, (*install, "--offline"), ("pack", "--pack-destination", context.out))


def pnpm_package(context: Context, unit: Unit) -> Plan:
    locked = (context.work / "pnpm-lock.yaml").is_file()
    install = ("install", "--frozen-lockfile" if locked else "--no-frozen-lockfile")
    return _node_plan(context, "pnpm", install, (*install, "--offline"), ("pack", "--pack-destination", context.out))


def yarn_package(context: Context, unit: Unit) -> Plan:
    classic = context.version("yarn") < (2,)
    name = context.out / f"{unit.name}.tgz"
    install = ("install", "--frozen-lockfile", "--non-interactive") if classic else ("install", "--immutable")
    return _node_plan(context, "yarn", install, (*install, "--offline") if classic else None,
                      ("pack", "--filename" if classic else "--out", name))


def bun_package(context: Context, unit: Unit) -> Plan:
    locked = any((context.work / name).is_file() for name in ("bun.lock", "bun.lockb"))
    return _node_plan(context, "bun", ("install", *(["--frozen-lockfile"] if locked else [])), None,
                      ("pm", "pack", "--destination", context.out))


def _pyproject(context: Context) -> dict:
    try:
        return tomllib.loads(context.read("pyproject.toml"))
    except tomllib.TOMLDecodeError as exc:
        raise Unsupported(f"pyproject.toml is not valid TOML: {exc}")


def _wheel_plan(context: Context, name: str, build, install) -> Plan:
    interpreted_target(context)
    data = _pyproject(context)
    project, poetry = data.get("project") or {}, (data.get("tool") or {}).get("poetry") or {}
    scripts = {**(poetry.get("scripts") or {}), **(project.get("scripts") or {})}
    point = next((value for value in scripts.values() if isinstance(value, str) and ":" in value), "")
    dependencies = bool(project.get("dependencies")) or bool(set(poetry.get("dependencies") or {}) - {"python"})
    site = context.out / "site"
    steps = [build]
    if dependencies and context.online:
        steps.append(install(site))
    run = ()
    if point and (context.online or not dependencies):
        run = (PurePosixPath(context.tool("python")).name, "-I", "-c", _ENTRY_POINT, point, "{artifact}", str(site))
    pure = "" if context.target.is_host else "-none-any"
    return Plan(name, tuple(steps), (f"{glob.escape(str(context.out))}/*{pure}.whl",), run, portable=True)


def _pip_install(context: Context):
    return lambda site: step(context.tool("python"), "-m", "pip", "install", "--upgrade", "--target", site, ".", env=_PYTHON_ENV)


def pip_wheel(context: Context, unit: Unit) -> Plan:
    if not any((context.work / name).is_file() for name in ("pyproject.toml", "setup.py")):
        raise Unsupported("not a package: only requirements.txt")
    isolation = () if context.online else ("--no-build-isolation",)
    return _wheel_plan(context, "pip-wheel", step(context.tool("python"), "-m", "pip", "wheel", "--no-deps", *isolation,
                                                  "-w", context.out, ".", env=_PYTHON_ENV), _pip_install(context))


def pip_requirements(context: Context, unit: Unit) -> Plan:
    wanted = [line for line in context.read("requirements.txt").splitlines() if line.strip() and not line.strip().startswith("#")]
    files = [name for name in Tree(context.work).files if language_of(name) == "Python"]
    if not files:
        raise Unsupported("no Python files beside requirements.txt")
    entries = [name for name in files if _GUARD.search(context.read(name))]
    entries += [name for name in files if PurePosixPath(name).stem in ("main", "app")]
    entry = min(entries, key=lambda name: (name.count("/"), PurePosixPath(name).stem not in ("main", "app")), default="")
    after = ()
    if wanted:
        if not context.online:
            raise Unsupported(f"{len(wanted)} requirements to download; pass --online")
        context.host_only()
        after = (step(context.tool("python"), "-m", "pip", "install", "--target", context.out / "app",
                      "-r", "requirements.txt", env=_PYTHON_ENV),)
    unit = replace(unit, entry=entry, files=tuple(name for name in files if name != entry))
    return directory(context, unit, "pip-requirements", python_check(context, files),
                     (PurePosixPath(context.tool("python")).name, "{artifact}"), "Python", after=after)


def uv_wheel(context: Context, unit: Unit) -> Plan:
    uv, python = context.tool("uv"), context.tool("python")
    backend = (_pyproject(context).get("build-system") or {}).get("build-backend", "")
    offline = () if context.online else ("--offline", *(() if backend == "uv_build" else ("--no-build-isolation",)))
    return _wheel_plan(
        context, "uv-wheel",
        step(uv, "build", "--wheel", "--python", python, "--out-dir", context.out, *offline, env=_PYTHON_ENV),
        lambda site: step(uv, "pip", "install", "--python", python, "--target", site, ".", env=_PYTHON_ENV))


def poetry_wheel(context: Context, unit: Unit) -> Plan:
    return _wheel_plan(context, "poetry-wheel", step(context.tool("poetry"), "build", "--no-interaction", "--format", "wheel",
                                                     "--output", context.out, env=_PYTHON_ENV), _pip_install(context))


def _python_package(tree: Tree, marker: str) -> bool:
    if PurePosixPath(marker).name != "pyproject.toml":
        return True
    return bool(re.search(r"^\[(?:project|build-system|tool\.poetry)\]", tree.text(marker), re.M)) or _beside(
        tree, marker, "setup.py", "requirements.txt")


def _uses_uv(tree: Tree, marker: str) -> bool:
    return _beside(tree, marker, "uv.lock") or bool(re.search(r"^\[tool\.uv\b|uv_build", tree.text(marker), re.M))


def _uses_poetry(tree: Tree, marker: str) -> bool:
    return _beside(tree, marker, "poetry.lock") or bool(re.search(r"^\[tool\.poetry\b|poetry\.core", tree.text(marker), re.M))


def _add(name: str, languages: tuple, plans: tuple, markers: tuple, priority: int, accepts=None) -> None:
    register(Adapter(name, "build-system", languages, plans, markers, priority=priority, runs_project_code=True, accepts=accepts))


_WEB, _PYTHON = ("JavaScript", "TypeScript"), ("Python",)
_add("pnpm", _WEB, (pnpm_package,), ("package.json",), 60, _uses("pnpm", "pnpm-lock.yaml"))
_add("yarn", _WEB, (yarn_package,), ("package.json",), 60, _uses("yarn", "yarn.lock"))
_add("bun", _WEB, (bun_package,), ("package.json",), 60, _uses("bun", "bun.lock", "bun.lockb"))
_add("npm", _WEB, (npm_package,), ("package.json",), 50)
_add("uv", _PYTHON, (uv_wheel,), ("pyproject.toml",), 60, _uses_uv)
_add("poetry", _PYTHON, (poetry_wheel,), ("pyproject.toml",), 60, _uses_poetry)
_add("pip", _PYTHON, (pip_wheel, pip_requirements), ("pyproject.toml", "requirements.txt", "setup.py"), 50, _python_package)
