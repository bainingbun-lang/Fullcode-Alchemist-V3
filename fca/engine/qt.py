from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import urllib.request
import xml.etree.ElementTree as ElementTree
from pathlib import Path

REPOSITORY_URL = "https://download.qt.io/online/qtsdkrepository/all_os/android"
ARCH = "arm64_v8a"
MODULES = {
    "qtbase": ("Core", "Gui", "Widgets", "Network", "Xml", "PrintSupport", "Concurrent", "Sql", "Test", "OpenGL", "GuiPrivate",
               "CorePrivate"),
    "qtdeclarative": ("Qml", "Quick", "QuickControls2", "QuickWidgets", "QuickPrivate", "QmlPrivate", "QuickDialogs2", "QuickTest"),
    "qtsvg": ("Svg", "SvgWidgets"),
    "qttools": ("LinguistTools", "Tools", "UiTools"),
    "qt5compat": ("Core5Compat",),
    "qtshadertools": ("ShaderTools",),
    "qtnetworkauth": ("NetworkAuth",),
    "qtwebsockets": ("WebSockets",),
    "qtmultimedia": ("Multimedia",),
}


def module_of(component: str) -> str | None:
    return next((module for module, names in MODULES.items() if component in names), None)


def query(name: str) -> str:
    qmake = shutil.which("qmake6") or shutil.which("qmake")
    if not qmake:
        raise ValueError("Qt host tools are missing: pkg install qt6-qtbase qt6-qtdeclarative qt6-qttools qt6-qtshadertools")
    return subprocess.run([qmake, "-query", name], text=True, capture_output=True, check=True).stdout.strip()


def host_version() -> str:
    return query("QT_VERSION")


def host_path() -> Path:
    return Path(query("QT_HOST_PREFIX"))


def store() -> Path:
    return Path(os.environ.get("FCA_DEPS", Path.home() / "fca-deps")) / "qt"


def _read(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def archives(updates: bytes) -> dict[str, tuple[str, str, str]]:
    found = {}
    for package in ElementTree.fromstring(updates).findall("PackageUpdate"):
        name, version = package.findtext("Name"), package.findtext("Version")
        for archive in (package.findtext("DownloadableArchives") or "").split(","):
            archive = archive.strip()
            if archive and "debug" not in name:
                found.setdefault(archive.split("-", 1)[0], (name, version, archive))
    return found


def fetch(module: str, version: str | None = None) -> Path:
    version = version or host_version()
    prefix = store() / version / f"android_{ARCH}"
    marker = prefix / f".fca-{module}"
    if marker.is_file():
        return prefix
    short = version.replace(".", "")
    base = f"{REPOSITORY_URL}/qt6_{short}/qt6_{short}_{ARCH}"
    index = archives(_read(f"{base}/Updates.xml"))
    if module not in index:
        raise ValueError(f"Qt {version} has no Android module named {module}")
    name, release, archive = index[module]
    expected = _unpack(f"{base}/{name}/{release}{archive}", archive, prefix)
    marker.write_text(expected + "\n")
    return prefix


def _unpack(url: str, archive: str, into: Path) -> str:
    data = _read(url)
    expected = _read(url + ".sha1").split()[0].decode()
    if hashlib.sha1(data).hexdigest() != expected:
        raise ValueError(f"checksum mismatch for {archive}")
    into.mkdir(parents=True, exist_ok=True)
    downloaded = into / archive
    downloaded.write_bytes(data)
    subprocess.run(["7z", "x", "-y", f"-o{into}", str(downloaded)], check=True, capture_output=True)
    downloaded.unlink()
    return expected


def fetch5(modules: tuple[str, ...], version: str) -> Path:
    """Qt 5 for Android, with Termux's Qt 5 host tools in place of the x86 ones it ships."""
    prefix = store() / version / "android"
    wanted = [module for module in modules if not (prefix / f".fca-{module}").is_file()]
    if wanted:
        short = version.replace(".", "")
        base = f"https://download.qt.io/online/qtsdkrepository/linux_x64/android/qt5_{short}"
        index = archives(_read(f"{base}/Updates.xml"))
        for module in wanted:
            name, release, archive = index[module]
            expected = _unpack(f"{base}/{name}/{release}{archive}", archive, store())
            (prefix / f".fca-{module}").write_text(expected + "\n")
    for tool in ("moc", "rcc", "uic", "lrelease", "lupdate"):
        host = Path(os.environ.get("PREFIX", "/usr")) / "bin" / tool
        if not host.exists():
            raise ValueError("Qt 5 host tools are missing: pkg install x11-repo && "
                             "pkg install qt5-qtbase-cross-tools qt5-qttools-cross-tools")
        (prefix / "bin" / tool).unlink(missing_ok=True)
        (prefix / "bin" / tool).symlink_to(host)
    return prefix
