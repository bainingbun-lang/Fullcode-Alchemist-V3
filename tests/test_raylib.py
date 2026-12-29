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
