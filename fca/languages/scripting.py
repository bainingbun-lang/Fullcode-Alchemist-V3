from __future__ import annotations

import glob
import re
import sys
from pathlib import Path, PurePosixPath

from fca.languages.registry import Adapter, Context, Plan, Step, Tree, Unit, Unsupported, language_of, register, step

DATA_LIMIT = 64 * 1024 * 1024
_CHUNK = 200
_CLEAN = "import shutil,sys\nshutil.rmtree(sys.argv[1],ignore_errors=True)"
_COPY = """import os,shutil,sys
for name in sys.argv[2:]:
    path=os.path.join(sys.argv[1],name)
    os.makedirs(os.path.dirname(path),exist_ok=True)
    shutil.copy2(name,path)
"""
_PYZ = """import sys,zipfile
with zipfile.ZipFile(sys.argv[1],sys.argv[2],zipfile.ZIP_DEFLATED,strict_timestamps=False) as bundle:
    if sys.argv[3]: bundle.writestr("__main__.py",sys.argv[3])
    for name in sys.argv[4:]: bundle.write(name,"app/"+name)
"""
_PYZ_MAIN = """import atexit, os, runpy, shutil, sys, tempfile, zipfile
folder = tempfile.mkdtemp(prefix="fca-")
atexit.register(shutil.rmtree, folder, True)
with zipfile.ZipFile(sys.argv[0]) as bundle:
    bundle.extractall(folder)
sys.path[0] = os.path.join(folder, "app")
module = {module!r}
if "." in module:
    runpy.run_module(module, run_name="__main__", alter_sys=True)
else:
    runpy.run_path(os.path.join(sys.path[0], module + ".py"), run_name="__main__")
"""
_NODE_CHECK = r"""const vm=require('vm'),fs=require('fs'),path=require('path');let bad=0;
for(const name of process.argv.slice(1)){const file=path.resolve(name);let code=fs.readFileSync(file,'utf8').replace(/^\uFEFF/,'').replace(/^#!/,'//');
try{if(/\.[cm]?ts$/.test(file))code=require('module').stripTypeScriptTypes(code);
try{vm.compileFunction(code,['exports','require','module','__filename','__dirname'],{filename:file})}
catch(error){if(!/^\s*(import|export)\b|\bawait\b/m.test(code))throw error;new vm.SourceTextModule(code,{identifier:file})}}
catch(error){console.error(error.stack.includes(file)?error.stack:file+':1\n'+error.stack);bad=1}}
process.exitCode=bad;"""
_RUBY_CHECK = """bad = false
ARGV.each do |file|
  begin
    RubyVM::InstructionSequence.compile_file(file)
  rescue SyntaxError => error
    warn error.message
    bad = true
  end
end
exit(bad ? 1 : 0)
"""
_PWSH_CHECK = """$bad = 0
foreach ($file in $env:FCA_FILES -split "`n") {
  $errors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path -LiteralPath $file).Path, [ref]$null, [ref]$errors)
  foreach ($item in $errors) {
    Write-Output "$($file)($($item.Extent.StartLineNumber),$($item.Extent.StartColumnNumber)): error: $($item.Message)"
    $bad = 1
  }
}
exit $bad
"""
_WRITE = "import pathlib,sys\npathlib.Path(sys.argv[1]).write_text(sys.argv[2])"
_TCL_CHECK = """set bad 0
foreach name $argv {
    set stream [open $name]
    set text [read $stream]
    close $stream
    if {![info complete $text]} {
        puts stderr "${name}:1: error: unbalanced braces, brackets or quotes"
        set bad 1
    }
}
exit $bad
"""
_LUA_BUNDLE = """import re,sys
out,entry,*names=sys.argv[1:]
def read(name):
    with open(name,encoding="utf-8",errors="surrogateescape") as stream: return re.sub(r"^#!","--",stream.read())
with open(out,"w",encoding="utf-8",errors="surrogateescape") as bundle:
    for name in names:
        module=name.rsplit(".",1)[0].replace("/",".")
        for alias in {module,module.removesuffix(".init")}:
            bundle.write(f'package.preload["{alias}"] = function(...)\\n{read(name)}\\nend\\n')
    bundle.write(read(entry))
"""


def interpreted_target(context: Context) -> None:
    if context.target.os in ("freestanding", "wasi", "emscripten"):
        raise Unsupported(f"no interpreter runs on {context.target}")


def python_step(code: str, *args, cwd: str = ".") -> Step:
    return step(sys.executable, "-I", "-c", code, *args, cwd=cwd)


def sources_of(unit: Unit) -> list[str]:
    return [name for name in (unit.entry, *unit.files) if name]


def chunks(names: list[str]) -> list[list[str]]:
    return [names[index:index + _CHUNK] for index in range(0, len(names), _CHUNK)]


def _command(path: str) -> str:
    return Path(path).name


def _package(base: Path, sources: list[str], *languages: str) -> tuple[list[str], str]:
    code, data = list(sources), []
    for name in Tree(base).files:
        if any(part.startswith(".") for part in PurePosixPath(name).parts) or not (base / name).is_file():
            continue
        language = language_of(name)
        if language is None:
            data.append(name)
        elif language in languages:
            code.append(name)
    if sum((base / name).stat().st_size for name in data) > DATA_LIMIT:
        return list(dict.fromkeys(code)), "-without-data"
    return list(dict.fromkeys(code + data)), ""


def directory(context: Context, unit: Unit, name: str, checks: list[Step], run: tuple[str, ...], *languages: str,
              after: tuple[Step, ...] = ()) -> Plan:
    interpreted_target(context)
    app = context.out / "app"
    names, suffix = _package(context.work, sources_of(unit), *languages)
    steps = [*checks, python_step(_CLEAN, app), *(python_step(_COPY, app, *part) for part in chunks(names)), *after]
    return Plan(name + suffix, tuple(steps), tuple(glob.escape(str(app / item)) for item in names),
                run if unit.entry else (), portable=True)


def python_check(context: Context, names: list[str]) -> list[Step]:
    return [step(context.tool("python"), "-I", "-m", "py_compile", *part) for part in chunks(names)]


def python_zipapp(context: Context, unit: Unit) -> Plan:
    interpreted_target(context)
    if not unit.entry:
        raise Unsupported("no script to start: every file is a module")
    base, module = context.work, [PurePosixPath(unit.entry).stem]
    for _ in PurePosixPath(unit.root).parts:
        if not (base / "__init__.py").is_file():
            break
        module.insert(0, base.name)
        base = base.parent
    prefix = context.work.relative_to(base)
    names, suffix = _package(base, [(prefix / name).as_posix() for name in sources_of(unit)], "Python")
    artifact = context.out / f"{unit.name}.pyz"
    pack = [python_step(_PYZ, artifact, "a" if index else "w",
                        "" if index else _PYZ_MAIN.format(module=".".join(module)), *part, cwd=str(base))
            for index, part in enumerate(chunks(names))]
    return Plan("python-zipapp" + suffix, (*python_check(context, sources_of(unit)), *pack),
                (glob.escape(str(artifact)),), (_command(context.tool("python")), "{artifact}"), portable=True)


def python_modules(context: Context, unit: Unit) -> Plan:
    return directory(context, unit, "python-directory", python_check(context, sources_of(unit)),
                     (_command(context.tool("python")), "{artifact}"), "Python")


def _node_check(context: Context, names: list[str]) -> list[Step]:
    if any(name.lower().endswith("x") for name in names):
        raise Unsupported("node cannot read JSX")
    return [step(context.tool("node"), "--no-warnings", "--experimental-vm-modules", "-e", _NODE_CHECK, "--", *part)
            for part in chunks(names)]


def node_directory(context: Context, unit: Unit) -> Plan:
    return directory(context, unit, "node-directory", _node_check(context, sources_of(unit)),
                     (_command(context.tool("node")), "{artifact}"), "JavaScript")


def bun_bundle(context: Context, unit: Unit) -> Plan:
    interpreted_target(context)
    if not unit.entry:
        raise Unsupported("no script to start: every file is a module")
    bun = context.tool("bun")
    artifact = context.out / f"{unit.name}.mjs"
    check = [step(bun, "build", *(f"./{name}" for name in part), "--target=node", f"--outdir={context.out / 'check'}")
             for part in chunks(sources_of(unit))]
    return Plan("bun-bundle", (*check, step(bun, "build", f"./{unit.entry}", "--target=node", f"--outfile={artifact}")),
                (glob.escape(str(artifact)),), (_command(context.tool("node", "bun")), "{artifact}"), portable=True)


def typescript_tsc(context: Context, unit: Unit) -> Plan:
    tsc, node = context.tool("tsc"), context.tool("node")
    app = context.out / "app"
    options = ("-p", ".", "--noEmit", "false") if (context.work / "tsconfig.json").is_file() else (
        "--target", "es2022", "--module", "nodenext", "--moduleResolution", "nodenext", "--skipLibCheck",
        "--rewriteRelativeImportExtensions", *sources_of(unit))
    plan = directory(context, Unit(unit.adapter, unit.root, unit.marker), "typescript-tsc", [], (), "JavaScript",
                     after=(step(tsc, *options, "--rootDir", ".", "--outDir", app),))
    if not unit.entry:
        return Plan(plan.name, plan.steps, (glob.escape(str(app)) + "/**/*.*js", *plan.artifacts), portable=True)
    entry = re.sub(r"ts$", "js", unit.entry.removesuffix("x"))
    return Plan(plan.name, plan.steps, (glob.escape(str(app / entry)), glob.escape(str(app)) + "/**/*.*js", *plan.artifacts),
                (_command(node), "{artifact}"), portable=True)


def typescript_node_unchecked(context: Context, unit: Unit) -> Plan:
    flags = () if context.version("node") >= (23, 6) else ("--experimental-strip-types",)
    return directory(context, unit, "typescript-node-unchecked", _node_check(context, sources_of(unit)),
                     (_command(context.tool("node")), "--no-warnings", *flags, "{artifact}"), "TypeScript", "JavaScript")


def _lua(context: Context, unit: Unit, name: str, checks: list[Step], interpreter: str) -> Plan:
    interpreted_target(context)
    if not unit.entry:
        return directory(context, unit, name, checks, (), "Lua")
    artifact = context.out / f"{unit.name}.lua"
    modules = [item for item in _package(context.work, [], "Lua")[0] if language_of(item) == "Lua" and item != unit.entry]
    return Plan(name, (*checks, python_step(_LUA_BUNDLE, artifact, unit.entry, *modules)),
                (glob.escape(str(artifact)),), (_command(interpreter), "{artifact}"), portable=True)


def lua_bundle(context: Context, unit: Unit) -> Plan:
    luac = context.tool("luac")
    return _lua(context, unit, "lua-bundle", [step(luac, "-p", *part) for part in chunks(sources_of(unit))], context.tool("lua"))


def luajit_bundle(context: Context, unit: Unit) -> Plan:
    luajit = context.tool("luajit")
    return _lua(context, unit, "luajit-bundle", [step(luajit, "-b", name, "/dev/null") for name in sources_of(unit)], luajit)


def luau_compile(context: Context, unit: Unit) -> Plan:
    compiler = context.tool("luau-compile")
    return directory(context, unit, "luau-directory", [step(compiler, "--null", *part) for part in chunks(sources_of(unit))],
                     (_command(context.tool("luau")), "{artifact}"), "Luau", "Lua")


def luau_analyze(context: Context, unit: Unit) -> Plan:
    analyzer = context.tool("luau-analyze")
    return directory(context, unit, "luau-analyze", [step(analyzer, *part) for part in chunks(sources_of(unit))],
                     (_command(context.tool("luau")), "{artifact}"), "Luau", "Lua")


def ruby_directory(context: Context, unit: Unit) -> Plan:
    ruby = context.tool("ruby")
    return directory(context, unit, "ruby-directory",
                     [step(ruby, "-W0", "-e", _RUBY_CHECK, "--", *part) for part in chunks(sources_of(unit))],
                     (_command(ruby), "{artifact}"), "Ruby")


def php_directory(context: Context, unit: Unit) -> Plan:
    php = context.tool("php")
    return directory(context, unit, "php-directory", [step(php, "-l", name) for name in sources_of(unit)],
                     (_command(php), "{artifact}"), "PHP")


def perl_directory(context: Context, unit: Unit) -> Plan:
    perl = context.tool("perl")
    app = context.out / "app"
    return directory(context, unit, "perl-directory",
                     [step(perl, "-I.", "-Ilib", "-c", name) for name in sources_of(unit)],
                     (_command(perl), f"-I{app}", f"-I{app / 'lib'}", "{artifact}"), "Perl")


def _shell(context: Context, name: str) -> str:
    match = re.match(r"#!.*?\b(bash|zsh|ksh|dash|sh)\b", context.read(name))
    return context.tool({"dash": "sh"}.get(match[1], match[1]) if match else "bash")


def shell_directory(context: Context, unit: Unit) -> Plan:
    if context.target.os == "windows":
        raise Unsupported("Windows has no POSIX shell")
    return directory(context, unit, "shell-directory",
                     [step(_shell(context, name), "-n", name) for name in sources_of(unit)],
                     (_command(_shell(context, unit.entry)), "{artifact}") if unit.entry else (), "Shell")


def powershell_directory(context: Context, unit: Unit) -> Plan:
    pwsh = context.tool("pwsh")
    flags = ("-NoLogo", "-NoProfile", "-NonInteractive")
    return directory(context, unit, "powershell-directory",
                     [step(pwsh, *flags, "-Command", _PWSH_CHECK, env={"FCA_FILES": "\n".join(part)})
                      for part in chunks(sources_of(unit))],
                     (_command(pwsh), *flags, "-File", "{artifact}"), "PowerShell")


def tcl_directory(context: Context, unit: Unit) -> Plan:
    tclsh = context.tool("tclsh")
    script = context.out / "check.tcl"
    return directory(context, unit, "tcl-directory",
                     [python_step(_WRITE, script, _TCL_CHECK),
                      *(step(tclsh, script, *part) for part in chunks(sources_of(unit)))],
                     (_command(tclsh), "{artifact}"), "Tcl")


register(Adapter("python", "language", ("Python",), (python_zipapp, python_modules),
                 main=r"^if\s+__name__\s*==\s*['\"]__main__['\"]"))
register(Adapter("javascript", "language", ("JavaScript",), (node_directory, bun_bundle)))
register(Adapter("typescript", "language", ("TypeScript",), (typescript_tsc, typescript_node_unchecked, bun_bundle)))
register(Adapter("lua", "language", ("Lua",), (lua_bundle, luajit_bundle)))
register(Adapter("luau", "language", ("Luau",), (luau_compile, luau_analyze)))
register(Adapter("ruby", "language", ("Ruby",), (ruby_directory,), main=r"\A#!.*ruby"))
register(Adapter("php", "language", ("PHP",), (php_directory,)))
register(Adapter("perl", "language", ("Perl",), (perl_directory,), main=r"\A#!.*perl", runs_project_code=True))
register(Adapter("shell", "language", ("Shell",), (shell_directory,), main=r"\A#!.*sh\b"))
register(Adapter("powershell", "language", ("PowerShell",), (powershell_directory,)))
register(Adapter("tcl", "language", ("Tcl",), (tcl_directory,), main=r"\A#!.*tclsh"))
