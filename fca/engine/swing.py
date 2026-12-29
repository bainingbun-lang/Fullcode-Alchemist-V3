from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import zipfile
import zlib
from pathlib import Path
from xml.sax.saxutils import quoteattr

from fca.analysis.swing import _IGNORED, _blank, _main_class
from fca.engine import qtapk
from fca.engines import find_android_jar

_RUNTIME = Path(__file__).with_name("swingrt")
_TOOLKIT = re.compile(r"\b(?:javax\.swing|java\.awt)\b")
_RENAMED = re.compile(r"\b(?:java\.(awt)|javax\.(swing|imageio|sound(?=\.sampled)))\b")
_PACKAGE = re.compile(r"^[ \t]*package\s+([\w.]+)\s*;", re.MULTILINE)
_CODE_SOURCE = re.compile(
    r"(?:\b[\w.]+\.class|\bgetClass\(\s*\))\s*\.\s*getProtectionDomain\(\s*\)\s*\.\s*getCodeSource\(\s*\)"
    r"\s*\.\s*getLocation\(\s*\)"
)
_FILES = {"File": "file", "FileInputStream": "input", "FileOutputStream": "output", "FileReader": "reader",
          "FileWriter": "writer", "RandomAccessFile": "random"}
_OPENED = re.compile(r"\bnew\s+(?:java\.io\.)?(" + "|".join(_FILES) + r")\s*\(")
_DECLARED = re.compile(r"\b(?:class|interface|enum|record)\s+(" + "|".join(_FILES) + r")\b")
_TESTS = re.compile(r"^[ \t]*import\s+(?:static\s+)?(?:org\.junit|junit\.|org\.testng)", re.MULTILINE)
_SKIPPED = {".git", "build", "dist", "out", "target", "bin", "nbproject", "node_modules"}
_MEDIA = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".wav", ".mid", ".midi", ".mp3", ".ogg", ".au", ".aiff",
          ".ttf", ".otf", ".txt", ".csv", ".properties"}
_KEYS = {"LEFT": 37, "UP": 38, "RIGHT": 39, "DOWN": 40, "SPACE": 32, "ENTER": 10, "ESCAPE": 27, "SHIFT": 16,
         "CONTROL": 17, "BACK_SPACE": 8, **{chr(code): code for code in range(ord("A"), ord("Z") + 1)},
         **{str(digit): 48 + digit for digit in range(10)}}
_KEY_USE = re.compile(r"\bVK_(\w+)\b")
_KEY_NAME = re.compile(r"\bgetKeyStroke\(\s*\"(?:pressed |released )?(\w+)\"")
_SHORTCUT = re.compile(r"setMnemonic\([^;]*;|getKeyStroke\([^;]*?(?:CTRL|META|ALT|Shortcut)[^;]*;")
_LISTENS = re.compile(r"\b(?:KeyListener|KeyAdapter|getInputMap|addKeyListener)\b")
_TYPES = re.compile(r"\bgetKeyChar\s*\(|\bkeyTyped\s*\([^)]*\)\s*\{\s*[^\s}]")
_RIGHT_CLICK = re.compile(r"\b(?:BUTTON3|BUTTON3_MASK|BUTTON3_DOWN_MASK|isRightMouseButton|isMetaDown|isPopupTrigger)\b")
_SOCKET = re.compile(r"\bnew\s+(?:Socket|ServerSocket|DatagramSocket)\b|\.openConnection\s*\(")
_STREAM = re.compile(r"\.openStream\s*\(")
_WEB = re.compile(r"\"(?:https?|ftp)://")
_MANIFEST = """<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{identifier}" android:versionCode="1" android:versionName="1">
{permissions}    <application android:label={label} android:theme="@android:style/Theme.Material.Light.NoActionBar.Fullscreen"
        android:hasCode="true">
        <activity android:name="fca.desktop.Host" android:exported="true" android:screenOrientation="sensorLandscape"
            android:configChanges="orientation|screenSize|screenLayout|smallestScreenSize|keyboard|keyboardHidden|navigation|uiMode|density">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>
</manifest>
"""


def _read(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _files(root: Path):
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        parts = path.relative_to(root).parts
        if any(part in _SKIPPED for part in parts[:-1]) or any(part.startswith(".") for part in parts):
            continue
        yield path


def sources(root: Path) -> list[tuple[Path, str, str]]:
    found = []
    for path in _files(root):
        if path.suffix != ".java" or path.name in ("module-info.java", "package-info.java"):
            continue
        text = _read(path)
        code = _IGNORED.sub(_blank, text)
        if not _TESTS.search(code):
            found.append((path, text, code))
    return found


def detect(root: Path) -> bool:
    found = sources(root)
    return any(_TOOLKIT.search(code) for _, _, code in found) and any(_main_class(code) for _, _, code in found)


def _replace(text: str, code: str, pattern: re.Pattern, replacement) -> tuple[str, str]:
    parts, blanks, position = [], [], 0
    for match in pattern.finditer(code):
        new = replacement(match)
        parts.extend((text[position:match.start()], new))
        blanks.extend((code[position:match.start()], new))
        position = match.end()
    return "".join(parts) + text[position:], "".join(blanks) + code[position:]


def _subclassed(code: str, position: int) -> bool:
    depth = 1
    while position < len(code) and depth:
        depth += {"(": 1, ")": -1}.get(code[position], 0)
        position += 1
    return code[position:].lstrip().startswith("{")


def rewrite(text: str, code: str, own: frozenset[str] = frozenset()) -> str:
    def opened(match: re.Match) -> str:
        if match[1] in own or _subclassed(match.string, match.end()):
            return text[match.start():match.end()]
        return f"fca.desktop.Disk.{_FILES[match[1]]}("

    text, code = _replace(text, code, _OPENED, opened)
    text, code = _replace(text, code, _CODE_SOURCE, lambda _: "fca.desktop.Env.codeLocation()")
    return _replace(text, code, _RENAMED, lambda match: "fca." + (match[1] or match[2]))[0]


def entries(found: list[tuple[Path, str, str]]) -> list[str]:
    names = []
    for _, _, code in found:
        main = _main_class(code)
        if main:
            namespace = _PACKAGE.search(code)
            names.append(f"{namespace[1]}.{main}" if namespace else main)
    if not names:
        raise ValueError("Swing: no 'public static void main(String[])' found")
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise ValueError(f"Swing: {', '.join(repeated)} appears in several folders: select a single project directory")
    return names


def controls(found: list[tuple[Path, str, str]]) -> dict:
    code = "\n".join(_SHORTCUT.sub("", item[2]) for item in found)
    keys, typing = [], bool(_TYPES.search(code))
    if _LISTENS.search(code):
        names = _KEY_USE.findall(code)
        for _, text, _ in found:
            names += _KEY_NAME.findall(text)
        keys = sorted({_KEYS[name] for name in names if name in _KEYS})
    return {"keys": keys, "typing": typing, "right_click": bool(_RIGHT_CLICK.search(code))}


def _source_root(path: Path, code: str) -> Path:
    namespace = _PACKAGE.search(code)
    parts = namespace[1].split(".") if namespace else []
    if parts and list(path.parent.parts[-len(parts):]) == parts:
        return path.parents[len(parts)]
    return path.parent


def resources(root: Path, found: list[tuple[Path, str, str]]) -> dict[str, Path]:
    packed: dict[str, Path] = {}

    def add(name: str, path: Path) -> None:
        reserved = name in ("AndroidManifest.xml", "resources.arsc") or name.startswith(("META-INF/", "lib/"))
        if not reserved and not name.endswith(".dex"):
            packed.setdefault(name, path)

    roots = sorted({_source_root(path, code) for path, _, code in found})
    for base in roots:
        folder, prefix = base, ""
        if not base.is_relative_to(root):
            folder, prefix = root, root.relative_to(base).as_posix() + "/"
        for path in _files(folder):
            if path.suffix.lower() not in (".java", ".class", ".jar"):
                add(prefix + path.relative_to(folder).as_posix(), path)
    for path in _files(root):
        if path.suffix.lower() in _MEDIA:
            add(path.relative_to(root).as_posix(), path)
    return packed


def file_index(source: Path, packed: dict[str, Path]) -> bytes:
    return "".join(f"{zlib.crc32(path.read_bytes()):08x}\t{name}\n"
                   for name, path in packed.items() if path == source / name).encode()


def _java(values) -> str:
    return "{" + ", ".join(values) + "}"


def config(names: list[str], use: dict) -> str:
    return (
        "package fca.desktop;\n\nfinal class Config {\n"
        f"    static final String[] MAINS = {_java(chr(34) + name + chr(34) for name in names)};\n"
        f"    static final int[] KEYS = {_java(str(code) for code in use['keys'])};\n"
        f"    static final boolean TYPING = {str(use['typing']).lower()};\n"
        f"    static final boolean RIGHT_CLICK = {str(use['right_click']).lower()};\n"
        "}\n"
    )


def prepare(source: Path, work: Path) -> tuple[list[str], dict, list]:
    found = sources(source)
    names = entries(found)
    own = frozenset(name for _, _, code in found for name in _DECLARED.findall(code))
    for path, text, code in found:
        target = work / "app" / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rewrite(text, code, own), encoding="utf-8")
    shutil.copytree(_RUNTIME, work / "runtime")
    use = controls(found)
    (work / "runtime" / "fca" / "desktop" / "Config.java").write_text(config(names, use))
    return names, use, found


def manifest(source: Path, names: list[str], found: list) -> str:
    label = names[0].split(".")[-1] if len(names) == 1 else source.name
    identifier = "org.fca.swing.app" + hashlib.sha256("\n".join(names).encode()).hexdigest()[:12]
    online = any(_SOCKET.search(code) for _, _, code in found) or (
        any(_STREAM.search(code) for _, _, code in found) and any(_WEB.search(text) for _, text, _ in found))
    permissions = '    <uses-permission android:name="android.permission.INTERNET"/>\n' if online else ""
    return _MANIFEST.format(identifier=identifier, label=quoteattr(label), permissions=permissions)


def package(source: Path, output: Path) -> Path:
    source, output = source.resolve(), output.resolve()
    jar = find_android_jar()
    if not jar:
        raise ValueError("Swing needs android.jar: set ANDROID_JAR or ANDROID_HOME")
    d8 = shutil.which("d8")
    if not d8 or not shutil.which("javac"):
        raise ValueError("Swing needs javac and the Android build tools (d8, aapt2, zipalign, apksigner) in PATH")
    if output.is_relative_to(source) or output.exists() and any(output.iterdir()):
        raise ValueError("Swing needs an empty output directory outside the source")
    work = output / "src"
    names, _, found = prepare(source, work)
    (output / "AndroidManifest.xml").write_text(manifest(source, names, found))
    classes, dex = output / "classes", output / "dex"
    classes.mkdir()
    dex.mkdir()
    apk = output / "swing.apk"
    with (output / "package.log").open("w") as log:
        def run(*args):
            if subprocess.run(args, stdout=log, stderr=subprocess.STDOUT).returncode:
                raise ValueError(f"{Path(str(args[0])).name} failed, see {log.name}")

        run("javac", "-proc:none", "-nowarn", "--release", "17", "--limit-modules", "java.base,java.logging,java.sql,java.xml",
            "-encoding", "UTF-8", "-classpath", jar, "-d", classes, *sorted(work.rglob("*.java")))
        compiled = output / "classes.jar"
        with zipfile.ZipFile(compiled, "w") as archive:
            for path in sorted(classes.rglob("*.class")):
                archive.write(path, path.relative_to(classes).as_posix())
        run("d8", "--min-api", "28", "--lib", jar, "--output", dex, compiled)
        packed = resources(source, found)
        extra = {name: path.read_bytes() for name, path in packed.items()}
        extra["fca-files.txt"] = file_index(source, packed)
        qtapk.assemble(run, output, apk, output / "AndroidManifest.xml", jar, dex, output / "lib", None, extra=extra)
    return apk
