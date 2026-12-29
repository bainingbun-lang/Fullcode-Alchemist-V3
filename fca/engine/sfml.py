from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path

from fca.engine import qtapk
from fca.engines import find_android_jar

_URL = "https://codeload.github.com/SFML/SFML/tar.gz/refs/tags/"
_SHA = "15ff4d608a018f287c6a885db0a2da86ea389e516d2323629e4d4407a7ce047f"
_V3 = "3.1.0"
_SHA3 = "91209a112c2bd0bc6f4ce0d5f3e413cfb48b57c0de59f5507dc81f71b1ad7a5c"


def version_for(source: Path) -> str | None:
    cmake = source / "CMakeLists.txt"
    if not cmake.is_file():
        return None
    text = re.sub(r"(?s)#\[(=*)\[.*?\]\1\]", "", cmake.read_text(errors="replace"))
    text = re.sub(r"#[^\n]*", "", text).lower()
    declared = r'(?:find_package\s*\(\s*sfml\s+|sfml_version\s+|fetchcontent_declare\s*\(\s*sfml\b[^)]*git_tag\s+)"?v?'
    modern = re.search(r"\btarget_link_libraries\s*\([^)]*\bsfml::(?:graphics|window)\b", text)
    if re.search(declared + r"3\b", text):
        return _V3 if modern else None
    if modern and not re.search(declared + r"2\b", text):
        return _V3
    if re.search(r"\btarget_link_libraries\s*\([^)]*\bsfml-(?:graphics|window)\b|find_package\s*\(\s*sfml\s+(?:2\b|(?:required\s+)?components\b)", text):
        return "2.6.2"
    return None


def matches(source: Path) -> bool:
    return version_for(source) is not None


def adapt(root: Path) -> None:
    stream = root / "src/SFML/System/Android/ResourceStream.cpp"
    stream.write_text(stream.read_text().replace("m_file = AAssetManager_open", """
    std::string path(filename);
    while (path.find("../") == 0 || path.find("./") == 0)
        path.erase(0, path.find('/') + 1);
    m_file = AAssetManager_open""").replace("filename.c_str()", "path.c_str()"))
    window = root / "src/SFML/Window/Android/WindowImplAndroid.cpp"
    text = window.read_text().replace("namespace sf\n{", """static float scaleX = 1.f;
static float scaleY = 1.f;

namespace sf
{""", 1)
    text = re.sub(r"WindowImplAndroid::singleInstance->m_size.x = .*?;\s*WindowImplAndroid::singleInstance->m_size.y = .*?;", """
            Vector2u size = singleInstance->m_size;
            int width = ANativeWindow_getWidth(states.window);
            int height = ANativeWindow_getHeight(states.window);
            if (width && height && size.x && size.y)
            {
                scaleX = static_cast<float>(size.x) / width;
                scaleY = static_cast<float>(size.y) / height;
                ANativeWindow_setBuffersGeometry(states.window, size.x, size.y, 0);
            }""", text)
    for axis in "XY":
        text = text.replace(f"static_cast<int>(AMotionEvent_get{axis}(", f"static_cast<int>(scale{axis} * AMotionEvent_get{axis}(")
    text = text.replace("WindowImplAndroid::singleInstance->pushEvent(event);", """
        if (event.type == Event::Resized)
            return;
        if ((event.type == Event::TouchBegan || event.type == Event::TouchEnded || event.type == Event::TouchMoved)
            && event.touch.finger == 0)
        {
            Event mouse = {};
            states.mousePosition = Vector2i(event.touch.x, event.touch.y);
            if (event.type == Event::TouchMoved)
            {
                mouse.type = Event::MouseMoved;
                mouse.mouseMove.x = event.touch.x;
                mouse.mouseMove.y = event.touch.y;
            }
            else
            {
                bool down = event.type == Event::TouchBegan;
                states.isButtonPressed[Mouse::Left] = down;
                mouse.type = down ? Event::MouseButtonPressed : Event::MouseButtonReleased;
                mouse.mouseButton.button = Mouse::Left;
                mouse.mouseButton.x = event.touch.x;
                mouse.mouseButton.y = event.touch.y;
            }
            singleInstance->pushEvent(mouse);
            static Vector2i start;
            if (event.type == Event::TouchBegan)
                start = states.mousePosition;
            AAsset* gestures = event.type == Event::TouchEnded
                ? AAssetManager_open(states.activity->assetManager, "fca-gestures", AASSET_MODE_UNKNOWN) : NULL;
            if (gestures)
            {
                AAsset_close(gestures);
                int dx = event.touch.x - start.x;
                int dy = event.touch.y - start.y;
                int ax = dx < 0 ? -dx : dx;
                int ay = dy < 0 ? -dy : dy;
                Event key = {};
                key.key.code = ax < 40 && ay < 40 ? Keyboard::Enter
                    : ax > ay ? (dx < 0 ? Keyboard::Left : Keyboard::Right)
                    : (dy < 0 ? Keyboard::Up : Keyboard::Down);
                key.type = Event::KeyPressed;
                singleInstance->pushEvent(key);
                key.type = Event::KeyReleased;
                singleInstance->pushEvent(key);
            }
        }
        singleInstance->pushEvent(event);""")
    text = text.replace("#include <SFML/Window/Event.hpp>",
                        "#include <SFML/Window/Event.hpp>\n#include <android/asset_manager.h>", 1)
    text = text.replace("case AKEYCODE_POUND:", "case AKEYCODE_POUND: return Keyboard::Unknown;")
    for key in ("Up", "Down", "Left", "Right", "Center"):
        case = f"case AKEYCODE_DPAD_{key.upper()}:"
        text = text.replace(case, f"{case} return Keyboard::{'Enter' if key == 'Center' else key};")
    window.write_text(text)


def guard_blend_equation(root: Path) -> None:
    target = root / "src/SFML/Graphics/RenderTarget.cpp"
    text = target.read_text()
    old = "if (GLEXT_blend_minmax || GLEXT_blend_subtract)"
    if old not in text:
        raise ValueError("SFML sources changed: the blend equation fix no longer applies")
    target.write_text(text.replace(old, "if (GLEXT_blend_subtract)"))


def disable_missing_texture(root: Path, modern: bool = False) -> None:
    target = root / "src/SFML/Graphics/RenderTarget.cpp"
    text = target.read_text()
    coordinate = "coordinateType" if modern else "Texture::Pixels"
    old = f"    Texture::bind(texture, {coordinate});\n"
    if old not in text:
        raise ValueError("SFML sources changed: the untextured drawing fix no longer applies")
    target.write_text(text.replace(old, old + """    if (texture)
        glCheck(glEnable(GL_TEXTURE_2D));
    else
        glCheck(glDisable(GL_TEXTURE_2D));
""", 1))


def wait_for_surface(root: Path) -> None:
    context = root / "src/SFML/Window/EglContext.cpp"
    text = context.read_text()
    for old, new in (
        ("#include <glad/egl.h>", "#include <glad/egl.h>\n#include <SFML/System/Sleep.hpp>"),
        ("    (void) owner;\n", """    (void) owner;
    for (int i = 0; i < 500 && !states.window; ++i)
    {
        states.updated = true;
        states.mutex.unlock();
        sf::sleep(sf::milliseconds(10));
        states.mutex.lock();
    }
    if (states.window)
        createSurface(states.window);
    states.updated = true;
"""),
        ("    eglCheck(m_surface = eglCreateWindowSurface(",
         "    if (m_surface == EGL_NO_SURFACE)\n        eglCheck(m_surface = eglCreateWindowSurface("),
    ):
        if old not in text:
            raise ValueError("SFML sources changed: the window surface fix no longer applies")
        text = text.replace(old, new, 1)
    context.write_text(text)


def strip_asset_prefixes(root: Path) -> None:
    target = root / "src/SFML/System/Android/ResourceStream.cpp"
    text = target.read_text()
    old = "    m_file.reset(AAssetManager_open(states.activity->assetManager, filename.c_str(), AASSET_MODE_UNKNOWN));\n"
    if old not in text:
        raise ValueError("SFML sources changed: the asset path fix no longer applies")
    target.write_text(text.replace(old, """    std::string path = filename.string();
    while (path.find("../") == 0 || path.find("./") == 0)
        path.erase(0, path.find('/') + 1);
""" + old.replace("filename.c_str()", "path.c_str()"), 1))


def adapt_v3(root: Path) -> None:
    strip_asset_prefixes(root)
    window = root / "src/SFML/Window/Android/WindowImplAndroid.cpp"
    text = window.read_text()
    for old, new in (
        ("WindowImplAndroid* WindowImplAndroid::singleInstance = nullptr;", """
WindowImplAndroid* WindowImplAndroid::singleInstance = nullptr;
static float scaleX = 1.f;
static float scaleY = 1.f;

static void scaleSurface(ANativeWindow* window, Vector2u size)
{
    const auto width = ANativeWindow_getWidth(window);
    const auto height = ANativeWindow_getHeight(window);
    if (width > 0 && height > 0 && size.x && size.y &&
        !ANativeWindow_setBuffersGeometry(window, static_cast<int>(size.x), static_cast<int>(size.y), 0))
    {
        scaleX = static_cast<float>(size.x) / static_cast<float>(width);
        scaleY = static_cast<float>(size.y) / static_cast<float>(height);
    }
}"""),
        ("        ALooper_pollOnce(0, nullptr, nullptr, nullptr);\n    }",
         "        ALooper_pollOnce(0, nullptr, nullptr, nullptr);\n    }\n    scaleSurface(states.window, m_size);"),
        ("""            WindowImplAndroid::singleInstance->m_size = Vector2u(
                Vector2i(ANativeWindow_getWidth(states.window), ANativeWindow_getHeight(states.window)));""",
         "            scaleSurface(states.window, singleInstance->m_size);"),
        ("            forwardEvent(touchMoved);", """            if (id == 0)
            {
                states.mousePosition = touchMoved.position;
                forwardEvent(Event::MouseMoved{{x, y}});
            }
            forwardEvent(touchMoved);"""),
        ("            forwardEvent(touchBegan);", """            if (id == 0)
            {
                states.mousePosition = touchBegan.position;
                states.isButtonPressed[Mouse::Button::Left] = true;
                forwardEvent(Event::MouseButtonPressed{Mouse::Button::Left, {x, y}});
            }
            forwardEvent(touchBegan);"""),
        ("            states.touchEvents.erase(id);", """            if (id == 0)
            {
                states.mousePosition = {x, y};
                states.isButtonPressed[Mouse::Button::Left] = false;
                forwardEvent(Event::MouseButtonReleased{Mouse::Button::Left, {x, y}});
            }
            states.touchEvents.erase(id);"""),
    ):
        if old not in text:
            raise ValueError("SFML sources changed: the touch adapter no longer applies")
        text = text.replace(old, new, 1)
    for axis in "XY":
        text = text.replace(f"static_cast<int>(AMotionEvent_get{axis}(", f"static_cast<int>(scale{axis} * AMotionEvent_get{axis}(")
    window.write_text(text)
    main = root / "src/SFML/Main/MainAndroid.cpp"
    main.write_text("#include <unistd.h>\n" + main.read_text().replace(
        "    ::main(0, nullptr);", """    if (states->activity->internalDataPath)
        (void)chdir(states->activity->internalDataPath);
    ::main(0, nullptr);"""))


def runtime(cache: Path, flags: list[str], jobs: int, run, version: str = "2.6.2") -> tuple[Path, Path]:
    modern = version == _V3
    root = cache / f"SFML-{version}"
    build = cache / "build"
    if not (root / ".adapted").exists():
        cache.mkdir(parents=True, exist_ok=True)
        archive = cache / "sfml.tar.gz"
        if not archive.exists():
            urllib.request.urlretrieve(_URL + version, archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != (_SHA3 if modern else _SHA):
            archive.unlink()
            raise ValueError(f"SFML {version} SHA256 mismatch")
        with tarfile.open(archive) as package:
            package.extractall(cache, filter="data")
        if modern:
            adapt_v3(root)
        else:
            adapt(root)
            wait_for_surface(root)
        guard_blend_equation(root)
        disable_missing_texture(root, modern)
        (root / ".adapted").touch()
    if modern:
        flags = [*flags, "-DFETCHCONTENT_UPDATES_DISCONNECTED=ON"]
        if (build / "CMakeCache.txt").is_file() and (build / "lib/libsfml-graphics.so").is_file():
            run("cmake", "--build", build, "-j", jobs)
            return root, build / "lib"
    run("cmake", "-S", root, "-B", build, *flags, "-DBUILD_SHARED_LIBS=ON")
    run("cmake", "--build", build, "-j", jobs)
    return root, build / "lib"


def configure(ndk: Path) -> list[str]:
    return [f"-DCMAKE_TOOLCHAIN_FILE={ndk}/build/cmake/android.toolchain.cmake", "-DANDROID_ABI=arm64-v8a",
            "-DANDROID_PLATFORM=android-28", "-DANDROID_STL=c++_shared", "-DCMAKE_BUILD_TYPE=Release"]


def manifest(name: str) -> str:
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="org.fca.sfml.{name}" android:versionCode="1" android:versionName="1">
    <uses-feature android:glEsVersion="0x00010001"/>
    <application android:hasCode="false" android:extractNativeLibs="true" android:label="{name}"
        android:theme="@android:style/Theme.NoTitleBar.Fullscreen">
        <activity android:name="android.app.NativeActivity" android:exported="true"
            android:screenOrientation="sensorLandscape" android:configChanges="keyboardHidden|orientation|screenSize">
            <meta-data android:name="android.app.lib_name" android:value="main"/>
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>
</manifest>"""


def keyboard_only(source: Path) -> bool:
    code = " ".join(path.read_text(errors="replace") for path in source.rglob("*")
                    if path.suffix.lower() in {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"}
                    and path.is_file() and not path.is_symlink())
    return "Keyboard::" in code and not re.search(r"Mouse|Touch", code)


def assets(source: Path, dest: Path) -> None:
    extensions = {".ttf", ".otf", ".png", ".jpg", ".jpeg", ".bmp", ".ogg", ".wav", ".flac", ".mp3"}
    for item in source.iterdir():
        if item.is_symlink():
            continue
        if item.is_dir() and item.name.lower() in {"assets", "resources", "res", "data", "fonts", "textures", "sounds", "images", "music"}:
            for path in item.rglob("*"):
                if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(source.resolve()):
                    target = dest / path.relative_to(source)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
        elif item.is_file() and (item.suffix.lower() in extensions or item.stem.lower() in {"license", "copying"}):
            shutil.copyfile(item, dest / item.name)


def prepare(source: Path, dest: Path) -> None:
    shutil.copytree(source, dest, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    for cmake in dest.rglob("CMakeLists.txt"):
        if cmake.is_symlink() or not cmake.is_file():
            continue
        original = cmake.read_bytes()

        def pinned(match):
            block = match[0]
            if re.search(rb'(?i)\bGIT_TAG\s+"?[a-f0-9]{40}\b', block):
                return re.sub(rb"(?i)\bGIT_SHALLOW\s+(TRUE|ON|1)\b", b"GIT_SHALLOW FALSE", block)
            return block

        updated = re.sub(rb"(?i)\bFetchContent_Declare\s*\([^)]*\)", pinned, original)
        if updated != original:
            cmake.write_bytes(updated)


def package(source: Path, output: Path, jobs: int) -> Path:
    jar = find_android_jar()
    if not jar or not os.environ.get("ANDROID_NDK_HOME"):
        raise ValueError("SFML requires ANDROID_JAR and ANDROID_NDK_HOME")
    ndk = Path(os.environ["ANDROID_NDK_HOME"]).resolve()
    host = ndk / "toolchains/llvm/prebuilt/linux-x86_64"
    if not host.is_dir():
        raise ValueError("SFML requires the Linux x86_64 Android NDK")
    release = version_for(source) or "2.6.2"
    version = hashlib.sha256((ndk / "source.properties").read_bytes() + Path(__file__).read_bytes()).hexdigest()[:10]
    cache = qtapk.deps().resolve() / f"sfml-{release}-{version}"
    flags = configure(ndk)
    output.mkdir(parents=True)
    build = output / "app"
    shim = output / "sfml"
    shim.mkdir()
    (shim / "CMakeLists.txt").touch()
    (shim / "SFMLConfig.cmake").write_text("set(SFML_FOUND TRUE)\n")
    (shim / "SFMLConfigVersion.cmake").write_text(
        f"set(PACKAGE_VERSION {release})\nif(NOT PACKAGE_FIND_VERSION VERSION_GREATER PACKAGE_VERSION)\n"
        "set(PACKAGE_VERSION_COMPATIBLE TRUE)\nendif()\n")
    with (output / "sfml.log").open("w") as log:
        def run(*args):
            if subprocess.run(list(map(str, args)), stdout=log, stderr=subprocess.STDOUT).returncode:
                raise ValueError(f"{args[0]} failed, see {log.name}")

        root, lib = runtime(cache, flags, jobs, run, release)
        hook = Path(__file__).with_name("compat") / "sfml.cmake"
        prepare(source, output / "source")
        run("cmake", "-S", output / "source", "-B", build, *flags, f"-DCMAKE_PROJECT_INCLUDE={hook}",
            f"-DFCA_SFML_VERSION={release}", f"-DFCA_LIB={lib}", f"-DFCA_SFML={root}", f"-DFETCHCONTENT_SOURCE_DIR_SFML={shim}",
            f"-DSFML_DIR={shim}", "-DBUILD_TESTING=OFF")
        run("cmake", "--build", build, "-j", jobs)
        apps = list((build / "apps").glob("lib*.so"))
        if len(apps) != 1:
            raise ValueError(f"expected one SFML application, found {len(apps)}")
        name = "app_" + re.sub("[^a-z0-9_]", "_", apps[0].stem[3:].lower())
        native = output / "native"
        native.mkdir()
        shutil.copyfile(apps[0], native / "libmain.so")
        qtapk.bundle_needed(native, build)
        qtapk.bundle_needed(native, lib)
        qtapk.bundle_needed(native, root / "extlibs/libs-android/arm64-v8a")
        shutil.copy2(host / "sysroot/usr/lib/aarch64-linux-android/libc++_shared.so", native)
        for shared in native.glob("*.so"):
            run(host / "bin/llvm-strip", "--strip-unneeded", shared)
        data = output / "assets"
        data.mkdir()
        assets(source, data)
        if keyboard_only(source):
            (data / "fca-gestures").touch()
        shutil.copyfile(root / "license.md", data / "SFML-license.md")
        xml = output / "AndroidManifest.xml"
        xml.write_text(manifest(name))
        apk = output / f"{name}.apk"
        qtapk.assemble(run, output, apk, xml, jar, output / "dex", native, data)
        return apk
