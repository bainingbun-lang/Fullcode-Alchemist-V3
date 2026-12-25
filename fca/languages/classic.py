from __future__ import annotations

import re
from pathlib import PurePosixPath

from fca.languages.registry import Adapter, Context, Plan, Unit, Unsupported, register, step


def _entry(context: Context, unit: Unit) -> str:
    if not unit.entry:
        raise Unsupported("no program entry point found")
    return unit.entry


def cobc(context: Context, unit: Unit) -> Plan:
    context.host_only()
    artifact = context.out / unit.name
    return Plan("cobc", (step(context.tool("cobc"), "-x", "-o", artifact, _entry(context, unit), *unit.files),),
                (str(artifact),), ("{artifact}",))


def sbcl(context: Context, unit: Unit) -> Plan:
    context.host_only()
    artifact = context.out / unit.name
    save = (f'(sb-ext:save-lisp-and-die "{artifact}" :executable t :toplevel '
            "(lambda () (funcall (intern \"MAIN\")) (finish-output) (sb-ext:exit)))")
    return Plan("sbcl-image", (step(context.tool("sbcl"), "--non-interactive", "--no-userinit", "--load",
                                    _entry(context, unit), "--eval", save),), (str(artifact),), ("{artifact}",))


def guile(context: Context, unit: Unit) -> Plan:
    entry = _entry(context, unit)
    files = [entry, *unit.files]
    artifact = context.out / "app" / entry
    checks = [step(context.tool("guild"), "compile", "-o", context.out / f"{index}.go", name) for index, name in enumerate(files)]
    return Plan("guile-script", (*checks, step("mkdir", "-p", context.out / "app"),
                                 step("cp", "--parents", *files, context.out / "app")),
                (str(artifact),), (context.tool("guile"), "--no-auto-compile", "-e", "main", "-s", "{artifact}"), portable=True)


def janet(context: Context, unit: Unit) -> Plan:
    artifact = context.out / f"{unit.name}.jimage"
    return Plan("janet-image", (step(context.tool("janet"), "-c", _entry(context, unit), artifact),),
                (str(artifact),), (context.tool("janet"), "-i", "{artifact}"), portable=True)


def groovy(context: Context, unit: Unit) -> Plan:
    entry = _entry(context, unit)
    classes = context.out / "classes"
    classes.mkdir(parents=True, exist_ok=True)
    artifact = context.out / f"{unit.name}.jar"
    package = re.search(r"^\s*package\s+([\w.]+)", context.read(entry), re.M)
    main = ".".join(filter(None, (package and package[1], PurePosixPath(entry).stem)))
    return Plan("groovy-jar", (step(context.tool("groovyc"), "-d", classes, entry, *unit.files),
                               step(context.tool("jar"), "--create", "--file", artifact, "-C", classes, ".")),
                (str(artifact),), (context.tool("groovy"), "-cp", "{artifact}", "-e", f"{main}.main()"), portable=True)


register(Adapter("groovy", "language", ("Groovy",), (groovy,), main=r"\bstatic\s+(?:void|def)\s+main\s*\(", runs_project_code=True))
register(Adapter("cobol", "language", ("COBOL",), (cobc,), main=r"^\s*(?i:stop\s+run)"))
register(Adapter("common-lisp", "language", ("Common Lisp",), (sbcl,), main=r"^\(defun\s+main\b", runs_project_code=True))
register(Adapter("scheme", "language", ("Scheme",), (guile,), main=r"^\(define\s+\(main\b", runs_project_code=True))
register(Adapter("janet", "language", ("Janet",), (janet,), main=r"^\(defn\s+main\b", runs_project_code=True))
