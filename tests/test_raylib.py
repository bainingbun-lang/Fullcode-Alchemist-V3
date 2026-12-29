import os
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest.mock import patch

from fca.cli.apk import choose, make_apk
from fca.engine import raylib


class RaylibTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "A & B"
        self.out = self.base / "out"
        self.write("src/main.cpp", '#include "game.h"\nint main() { InitWindow(); return 0; }')
        self.write("include/game.h", "#include <raylib.h>")
        env = patch.dict(os.environ, FCA_DEPS=str(self.base), FCA_RAYLIB_SRC="",
                         ANDROID_NDK_HOME=str(self.base), NDK_SYSROOT=str(self.base))
        env.start()
        self.addCleanup(env.stop)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def test_dispatch_and_gradle_priority(self):
        self.write("CMakeLists.txt", "find_package(SDL2 REQUIRED)")
        with patch.object(raylib, "package", return_value=self.out / "raylib.apk") as build:
            self.assertEqual(make_apk(self.root, self.out, jobs=3), self.out / "raylib.apk")
            build.assert_called_once_with(self.root, self.out, 3)
        self.write("build.gradle", "")
        self.assertEqual(choose(self.root), "gradle")

    def test_ignore_comments_examples_and_library(self):
        self.write("include/game.h", "/*\n#include <raylib.h>\n*/")
        self.write("examples/main.c", "#include <raylib.h>")
        self.write("raylib/src/rcore.c", "#include <raylib.h>")
        self.assertEqual(choose(self.root), "port")
        self.write("src/game.c", '# include "raylib/raylib.h"')
        self.assertEqual(choose(self.root), "raylib")

    def test_dependency_error(self):
        with self.assertRaisesRegex(ValueError, "FCA_RAYLIB_SRC"):
            make_apk(self.root, self.out)

    @unittest.skipUnless(all(shutil.which(tool) for tool in ("clang", "clang++", "ld.lld", "readelf")),
                         "requires clang, lld and readelf")
    def test_synthetic_arm64_native_activity(self):
        self.write("include/game.h", "#include <raylib/raylib.h>")
        prefix = "vendor/raylib/src/"
        for module in raylib._MODULES:
            self.write(prefix + module + ".c", "")
        self.write(prefix + "raylib.h", 'extern "C" void InitWindow(void);')
        self.write(prefix + "rcore.c", """
#if !defined(PLATFORM_ANDROID) || !defined(GRAPHICS_API_OPENGL_ES2)
#error wrong backend
#endif
void InitWindow(void) {}
int main(void);
void android_main(void) { main(); }
""")
        glue = self.base / "sources/android/native_app_glue"
        glue.mkdir(parents=True)
        (glue / "android_native_app_glue.c").write_text(
            "void android_main(void); void ANativeActivity_onCreate(void) { android_main(); }")
        self.write("resources/level.json", "{}")
        self.write("secret.json", "{}")
        self.write("tests/main.c", "#error excluded")
        (self.root / "leak.png").symlink_to(self.root / "secret.json")
        real_run = subprocess.run

        def run(args, **kwargs):
            if args[0] == "aapt2":
                with zipfile.ZipFile(args[args.index("-o") + 1], "w"):
                    pass
            elif args[0] in ("zipalign", "apksigner"):
                return
            elif "-shared" in args:
                real_run([a for a in args if not str(a).startswith("-l") and a != "-static-libstdc++"]
                         + ["-nostdlib", "-fuse-ld=lld"], **kwargs)
            else:
                real_run(args, **kwargs)

        with patch.object(subprocess, "run", side_effect=run):
            make_apk(self.root, self.out)
        work = self.out / "raylib"
        with zipfile.ZipFile(work / "unsigned.apk") as archive:
            self.assertEqual(archive.namelist(), ["lib/arm64-v8a/libmain.so"])
        elf = subprocess.check_output(["readelf", "-hWs", work / "lib/libmain.so"], text=True)
        self.assertIn("AArch64", elf)
        self.assertIn("ANativeActivity_onCreate", elf)
        manifest = ET.parse(work / "AndroidManifest.xml")
        attr = "{http://schemas.android.com/apk/res/android}"
        self.assertEqual(manifest.find("application/activity/meta-data").get(attr + "value"), "main")
        self.assertFalse(manifest.findall("uses-permission"))
        self.assertEqual((work / "assets/resources/level.json").read_text(), "{}")
        self.assertFalse((work / "assets/leak.png").exists())
        self.assertFalse((work / "assets/secret.json").exists())

    def test_reject_linked_library_unit(self):
        for module in raylib._MODULES:
            self.write(f"raylib/src/{module}.c", "")
        (self.root / "raylib/src/raylib.h").symlink_to(self.root / "include/game.h")
        with self.assertRaises(ValueError):
            raylib._library(self.root, self.base)

    def test_picks_program_among_test_mains(self):
        units = [self.write("src/main.cpp", "int main() {}"), self.write("test_model.cpp", "int main() {}"),
                 self.write("src/util.cpp", "int twice(int v) { return v * 2; }")]
        self.assertEqual(raylib._program(units), [units[0], units[2]])
        units.append(self.write("src/editor.cpp", "int main() {}"))
        self.assertEqual(raylib._program(units), [units[0], units[2]])
        with self.assertRaisesRegex(ValueError, "single program"):
            raylib._program([units[3], self.write("src/viewer.cpp", "int main() {}")])

    def test_working_folder_depth(self):
        self.write("res/a.png", "")
        source = self.write("src/main.cpp", 'auto a = "../res/a.png"; auto b = "../../nothing"; // "../../res/a.png"')
        self.assertEqual(raylib._depth([source], self.root), 1)

    def test_touch_buttons(self):
        source = self.write("src/main.cpp", "IsKeyDown(KEY_A); IsKeyDown(KEY_LEFT); IsKeyDown(KEY_D);"
                                            "IsKeyPressed(KEY_P); IsKeyPressed(KEY_SPACE); // KEY_Q")
        self.assertEqual(raylib._buttons([source]), [(263, "<", 0), (68, ">", 1), (32, "SPACE", 4), (80, "P", 5)])
        source.write_text("int key = KEY_SPACE;")
        self.assertEqual(raylib._buttons([source]), [])

    def test_wrapper_headers(self):
        self.write("src/main.cpp", '#include "raylib-cpp.hpp"\nint main() {}')
        self.assertTrue(raylib.detect(self.root))
        files = list(raylib._files(self.root))
        with self.assertRaisesRegex(ValueError, "raylib-cpp"):
            raylib._wrapper(files, self.base)
        header = self.base / "raylib-cpp/include/raylib-cpp.hpp"
        header.parent.mkdir(parents=True)
        header.write_text("")
        self.assertEqual(raylib._wrapper(files, self.base), [header.parent])

    @unittest.skipUnless(shutil.which("clang"), "requires clang")
    def test_asset_extraction(self):
        fake = self.base / "fake"
        (fake / "android").mkdir(parents=True)
        (fake / "android_native_app_glue.h").write_text(
            "#include <android/asset_manager.h>\n"
            "typedef struct { const char *internalDataPath; AAssetManager *assetManager; } ANativeActivity;\n"
            "struct android_app { ANativeActivity *activity; };\n")
        (fake / "android/asset_manager.h").write_text(
            "#pragma once\n#include <stdio.h>\ntypedef struct AAssetManager AAssetManager;\n"
            "typedef FILE AAsset;\n#define AASSET_MODE_BUFFER 3\n#define AASSET_MODE_STREAMING 2\n"
            "AAsset *AAssetManager_open(AAssetManager *, const char *, int);\n"
            "int AAsset_read(AAsset *, void *, size_t);\nvoid AAsset_close(AAsset *);\n")
        packed, data = self.base / "packed", self.base / "data"
        (packed / "res/img").mkdir(parents=True)
        data.mkdir()
        (packed / "res/img/a.png").write_bytes(b"pixels" * 20000)
        (packed / "save.txt").write_text("shipped")
        (data / "save.txt").write_text("played")
        (packed / "fca-files.txt").write_text("res/img/a.png\nsave.txt\n")
        harness = self.base / "harness.c"
        harness.write_text("""
#include <android_native_app_glue.h>
#include <string.h>
int __wrap_main(int, char **);
static ANativeActivity activity;
static struct android_app app = {&activity};
static const char *packed;
struct android_app *GetAndroidApp(void) { return &app; }
AAsset *AAssetManager_open(AAssetManager *m, const char *name, int mode) {
    char path[2048];
    snprintf(path, sizeof(path), "%s/%s", packed, name);
    return fopen(path, "rb");
}
int AAsset_read(AAsset *a, void *out, size_t n) { return (int)fread(out, 1, n, a); }
void AAsset_close(AAsset *a) { fclose(a); }
#ifndef PROBE
#define PROBE "./res/img/a.png"
#endif
int __real_main(int argc, char **argv) { return fopen(PROBE, "rb") ? 0 : 1; }
int main(int argc, char **argv) {
    packed = argv[1];
    activity.internalDataPath = argv[2];
    return __wrap_main(argc, argv);
}
""")
        program = self.base / "harness"
        subprocess.run(["clang", "-D_DEFAULT_SOURCE", f"-I{fake}", str(harness), str(raylib._SHIM), "-o", str(program)],
                       check=True)
        subprocess.run([str(program), str(packed), str(data)], check=True)
        nested = self.base / "nested"
        subprocess.run(["clang", "-D_DEFAULT_SOURCE", "-DFCA_DEPTH=1", '-DPROBE="../res/img/a.png"', f"-I{fake}",
                        str(harness), str(raylib._SHIM), "-o", str(program)], check=True)
        nested.mkdir()
        subprocess.run([str(program), str(packed), str(nested)], check=True)
        self.assertEqual((data / "res/img/a.png").read_bytes(), b"pixels" * 20000)
        self.assertEqual((data / "save.txt").read_text(), "played")
