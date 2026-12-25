from __future__ import annotations

import re

from fca.languages.registry import LANGUAGE_OF, LANGUAGES, Adapter, Context, Plan, Unit, Unsupported, register, step
from fca.platform.tools import TOOLS, add_tool

for _language, _suffixes in {
    "Prolog": (".pro", ".prolog"), "Forth": (".fth", ".4th"), "Verilog": (".v", ".sv"), "AWK": (".awk",),
    "SQL": (".sql",), "Octave": (".octave",), "Fish": (".fish",), "Zsh": (".zsh",), "Gleam": (".gleam",),
}.items():
    LANGUAGES.setdefault(_language, _suffixes)
    for _suffix in _suffixes:
        LANGUAGE_OF.setdefault(_suffix, _language)

for _name, _commands, _version, _package in (
    ("swipl", (), "--version", "swi-prolog"), ("gforth", (), "--version", "gforth"),
    ("iverilog", (), "-V", "iverilog"), ("vvp", (), "-V", "iverilog"), ("gawk", (), "--version", "gawk"),
    ("sqlite3", (), "--version", "sqlite"), ("octave", ("octave-cli", "octave"), "--version", "octave"),
    ("fish", (), "--version", "fish"), ("zsh", (), "--version", "zsh"), ("gleam", (), "--version", "gleam"),
):
    if _name not in TOOLS:
        add_tool(_name, *_commands, version=(_version,), termux=_package)

_OTHER_SQL = r"\bAUTO_INCREMENT\b|\bENGINE\s*=|\b(?:BIG)?SERIAL\b|\bplpgsql\b|\bIDENTITY\s*\(|\bVARCHAR2\b|^\s*(?:GO|DELIMITER\b.*)\s*$"
_SQLITE = 'exec "$1" -batch -bail -safe :memory: < "$2"'


def _entry(unit: Unit) -> str:
    if not unit.entry:
        raise Unsupported("no program entry point found")
    return unit.entry


def _script(name: str, context: Context, unit: Unit, checks, run) -> Plan:
    app = context.out / "app"
    files = (_entry(unit), *unit.files)
    return Plan(name, (*checks, step("mkdir", "-p", app), step("cp", "--parents", "--", *files, app)),
                tuple(str(app / name) for name in files), tuple(str(item) for item in run), portable=True)


def prolog(context: Context, unit: Unit) -> Plan:
    entry, swipl = _entry(unit), context.tool("swipl")
    if re.search(r"^:-\s*initialization\b", context.read(entry), re.M):
        check = step(swipl, "-q", "--on-error=status", "-o", context.out / "state", "-c", entry)
        return _script("prolog-script", context, unit, (check,), (swipl, "-q", "-g", "halt", "{artifact}"))
    check = step(swipl, "-q", "--on-error=status", "-g", "halt", entry)
    return _script("prolog-script", context, unit, (check,), (swipl, "-q", "-g", "main", "-t", "halt", "{artifact}"))


def forth(context: Context, unit: Unit) -> Plan:
    return _script("forth-script", context, unit, (), (context.tool("gforth"), "{artifact}", "-e", "bye"))


def verilog(context: Context, unit: Unit) -> Plan:
    entry = _entry(unit)
    if not re.search(r"^\s*module\b", context.read(entry), re.M):
        raise Unsupported(f"{entry} has no Verilog module")
    artifact = context.out / f"{unit.name}.vvp"
    return Plan("iverilog", (step(context.tool("iverilog"), "-g2012", "-I.", "-o", artifact, entry, *unit.files),),
                (str(artifact),), (context.tool("vvp"), "-n", "{artifact}"), portable=True)


def awk(context: Context, unit: Unit) -> Plan:
    gawk, entry = context.tool("gawk"), _entry(unit)
    libraries = [item for name in unit.files for item in ("-f", context.out / "app" / name)]
    sources = [item for name in (*unit.files, entry) for item in ("-f", name)]
    return _script("awk-script", context, unit, (step(gawk, f"-o{context.out / 'checked.awk'}", *sources),),
                   (gawk, *libraries, "-f", "{artifact}"))


def sqlite(context: Context, unit: Unit) -> Plan:
    entry, sqlite3, shell = _entry(unit), context.tool("sqlite3"), context.tool("sh")
    if re.search(_OTHER_SQL, context.read(entry), re.I | re.M):
        raise Unsupported(f"{entry} is written for another database")
    return _script("sqlite-script", context, unit, (step(shell, "-c", _SQLITE, "sh", sqlite3, entry),),
                   ("sh", "-c", _SQLITE, "sh", sqlite3, "{artifact}"))


def octave(context: Context, unit: Unit) -> Plan:
    return _script("octave-script", context, unit, (), (context.tool("octave"), "--norc", "--quiet", "{artifact}"))


def fish(context: Context, unit: Unit) -> Plan:
    shell = context.tool("fish")
    checks = [step(shell, "--no-config", "--no-execute", name) for name in (_entry(unit), *unit.files)]
    return _script("fish-script", context, unit, checks, (shell, "--no-config", "{artifact}"))


def zsh(context: Context, unit: Unit) -> Plan:
    shell = context.tool("zsh")
    checks = [step(shell, "-f", "-n", name) for name in (_entry(unit), *unit.files)]
    return _script("zsh-script", context, unit, checks, (shell, "-f", "{artifact}"))


def gleam_shipment(context: Context, unit: Unit) -> Plan:
    manifest = context.read("gleam.toml")
    needs = re.search(r"^\[(?:dev[-_])?dependencies\]\s*\n(?:\s*(?:#.*)?\n)*\s*[\w\"]", manifest, re.M)
    if needs and not context.online and not (context.work / "build/packages").is_dir():
        raise Unsupported("the project has Hex dependencies; pass --online")
    context.tool("erl")
    shipment = context.out / "shipment"
    return Plan("gleam-shipment", (step(context.tool("gleam"), "export", "erlang-shipment"), step("mkdir", "-p", shipment),
                                   step("cp", "-R", "build/erlang-shipment/.", shipment)),
                (str(shipment / "entrypoint.sh"), str(shipment / "*/ebin/*")), ("sh", "{artifact}", "run"), portable=True)


register(Adapter("prolog", "language", ("Prolog",), (prolog,), main=r"^main\s*(?::-|\.)"))
register(Adapter("forth", "language", ("Forth",), (forth,)))
register(Adapter("verilog", "language", ("Verilog",), (verilog,), main=r"\$finish\b"))
register(Adapter("awk", "language", ("AWK",), (awk,), main=r"^\s*BEGIN\b"))
register(Adapter("sql", "language", ("SQL",), (sqlite,)))
register(Adapter("octave", "language", ("Octave",), (octave,)))
register(Adapter("fish", "language", ("Fish",), (fish,)))
register(Adapter("zsh", "language", ("Zsh",), (zsh,)))
register(Adapter("gleam", "build-system", ("Gleam",), (gleam_shipment,), markers=("gleam.toml",), runs_project_code=True))
