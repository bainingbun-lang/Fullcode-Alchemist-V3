"""Package a Qt 5 program as an APK. Qt 5's own tool wants Gradle, so the manifest is written here."""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path
from xml.sax.saxutils import quoteattr

from fca.engine import desktopgl, qtapk, sdlapk
from fca.engine.qtapk import ABI

PLUGINS = ("platforms", "imageformats", "iconengines", "audio", "mediaservice")


def _needed(library: Path) -> list[str]:
    lines = subprocess.run(["llvm-readelf", "-d", str(library)], check=True, text=True,
                           capture_output=True).stdout.splitlines()
    return [line.split("[")[1].rstrip("]") for line in lines if "(NEEDED)" in line]


def _manifest(port: dict) -> str:
    def meta(name: str, value: str, kind: str = "value") -> str:
        return f'<meta-data android:name="{name}" android:{kind}="{value}"/>'

    files = port.get("files_access", False)
    permissions = ('<uses-permission android:name="android.permission.MANAGE_EXTERNAL_STORAGE"/>\n'
                   '  <uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE"'
                   ' android:maxSdkVersion="29"/>') if files else ""
    legacy = 'android:requestLegacyExternalStorage="true" ' if files else ""
    app = "android.app."
    body = "\n      ".join([
        meta(app + "lib_name", port["name"]), meta(app + "qt_libs_resource_id", "@array/qt_libs", "resource"),
        meta(app + "bundled_libs_resource_id", "@array/bundled_libs", "resource"),
        meta(app + "load_local_libs_resource_id", "@array/load_local_libs", "resource"),
        meta(app + "use_local_qt_libs", "1"), meta(app + "bundle_local_qt_libs", "1"),
        meta(app + "static_init_classes", "org.qtproject.qt5.android.multimedia.QtMultimediaUtils"),
        meta(app + "extract_android_style", "none"), meta("fca.ui_lines", str(port.get("ui_lines", 0)))])
    return f"""<?xml version="1.0"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{port['package']}"
    android:versionCode="1" android:versionName={quoteattr(port['version'])}>
  {permissions}
  <application {legacy}android:name="org.qtproject.qt5.android.bindings.QtApplication" android:label={quoteattr(port['name'])}
      android:icon="@drawable/icon" android:hardwareAccelerated="true" android:extractNativeLibs="true"
      android:largeHeap="true">
    <activity android:name="org.fca.qt5.FcaActivity" android:exported="true"
        android:screenOrientation="sensorLandscape" android:launchMode="singleTop"
        android:theme="@android:style/Theme.DeviceDefault.NoActionBar.Fullscreen"
        android:configChanges="orientation|uiMode|screenLayout|screenSize|smallestScreenSize|layoutDirection|locale|fontScale|keyboard|keyboardHidden|navigation|mcc|mnc|density">
      <intent-filter>
        <action android:name="android.intent.action.MAIN"/>
        <category android:name="android.intent.category.LAUNCHER"/>
      </intent-filter>
      {body}
    </activity>
  </application>
</manifest>
"""


def package(port: dict, source: Path, build: Path, output: Path, sysroot: Path, qt: Path, prefix: Path) -> Path:
    shutil.rmtree(output, ignore_errors=True)
    native = output / "native"
    native.mkdir(parents=True)
    commands = subprocess.run(["ninja", "-C", str(build), "-t", "commands", port["program"]], check=True, text=True,
                              capture_output=True).stdout.splitlines()
    words = shlex.split(commands[-1].removeprefix(": && ").split(" && ")[0])
    main = native / f"lib{port['name']}_{ABI}.so"
    subprocess.run(sdlapk.shared_link(words, ["-lEGL"], str(main)), cwd=build, check=True)
    # programs the application runs; Qt reports the library folder as the application's
    for helper in port.get("helpers", ()):
        shutil.copy2(build / helper, native / f"lib{Path(helper).name}.so")
    plugins = [p for kind in PLUGINS for p in sorted((qt / "plugins" / kind).glob(f"*_{ABI}.so"))]
    for plugin in plugins:
        shutil.copy2(plugin, native)
    system = sysroot / "usr/lib/aarch64-linux-android"
    search = (*sorted({p.parent for p in build.rglob("*.so")}), qt / "lib", prefix / "lib", system)
    pending = [main, *(native / p.name for p in plugins)]
    if port.get("desktop_gl"):
        shutil.copy2(prefix / "lib/libctxhook.so", native)
        pending.append(native / "libctxhook.so")
    while pending:
        for name in _needed(pending.pop()):
            if (native / name).exists() or (system / "28" / name).exists():
                continue
            found = next((folder / name for folder in search if (folder / name).exists()), None)
            if found is None or not name.endswith(".so"):
                raise ValueError(f"cannot bundle {name}")
            shutil.copy2(found, native / name)
            pending.append(native / name)
    for library in native.glob("*.so"):
        library.chmod(0o755)
        subprocess.run(["llvm-strip", "--strip-unneeded", str(library)], check=True)
    if port.get("desktop_gl"):
        for name, imports in desktopgl.REDIRECTS.items():
            desktopgl.redirect(native / f"{name}_{ABI}.so", imports)

    plugin_names = {p.name for p in plugins}
    libraries = [p.name[3:-3] for p in native.glob("*.so") if p.name not in plugin_names and p != main]
    libraries = sorted((n for n in libraries if n == "c++_shared" or n.startswith("Qt5")),
                       key=lambda n: (n != "c++_shared", n != "Qt5Core_" + ABI, n != "Qt5Gui_" + ABI, n))

    def array(name: str, items: list[str]) -> str:
        return f'<array name="{name}">' + "".join(f"<item>{ABI};{item}</item>" for item in items) + "</array>"

    values, icons = output / "res/values", output / "res/drawable"
    values.mkdir(parents=True)
    icons.mkdir()
    (values / "libs.xml").write_text("<resources>" + array("qt_libs", libraries) + array("bundled_libs", [])
                                     + array("load_local_libs", [":".join(sorted(plugin_names))]) + "</resources>")
    shutil.copy2(source / port["icon"], icons / "icon.png")
    manifest = output / "AndroidManifest.xml"
    manifest.write_text(_manifest(port))
    assets = output / "assets"
    assets.mkdir()
    for folder, name in port.get("assets", {}).items():
        shutil.copytree(source / folder, assets / name)
    # aapt2 drops hidden files, and with them the folders that hold nothing else
    for keep in assets.rglob(".gitkeep"):
        keep.rename(keep.with_name("gitkeep"))

    platform_jar = Path(os.environ.get("ANDROID_JAR", qtapk.deps() / "android.jar"))
    jars = [qt / "jar/QtAndroid.jar", qt / "jar/QtMultimedia.jar"]
    classes, dex = output / "classes", output / "dex"
    dex.mkdir()
    sources = [*sorted((qt / "src/android/java/src").rglob("*.java")),
               *sorted(Path(__file__).with_name("qt5java").rglob("*.java"))]

    def run(*command) -> None:
        subprocess.run([str(part) for part in command], check=True)

    run("javac", "-nowarn", "--release", "11", "-classpath", os.pathsep.join(map(str, (platform_jar, *jars))),
        "-d", classes, *sources)
    run("d8", "--min-api", "28", "--lib", platform_jar, "--output", dex, *jars, *sorted(classes.rglob("*.class")))
    run("aapt2", "compile", "--dir", output / "res", "-o", output / "res.zip")
    apk = output / f"{port['name']}.apk"
    qtapk.assemble(run, output, apk, manifest, platform_jar, dex, native, assets, (output / "res.zip",))
    return apk
