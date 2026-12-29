import io
import json
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from fca.engine import native, ndk, qt, qtapk, rescue, sdlapk


class NativeTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.configuration = native.Configuration(self.root / "src", self.root / "out/build", None)
        (self.root / "out/build").mkdir(parents=True)

    def test_shared_dependency_is_retried_as_static_once(self):
        log = "  [lame] resolved lib missing:\n  /x/libmp3lame.a\n"
        self.assertTrue(self.configuration.provide(log))
        self.assertEqual(self.configuration.applied, ["static-dependency:lame"])
        self.assertFalse(self.configuration.provide(log))

    def test_known_dependency_gets_its_android_recipe_and_unknown_does_not(self):
        failed = "Command failed (1):\n  cmake;--build;/b/_deps/{}/work/build;--config"
        self.assertFalse(self.configuration.provide(failed.format("mystery")))
        self.assertTrue(self.configuration.provide(failed.format("wxwidgets")))
        self.assertEqual(self.configuration.applied, ["android-recipe:wxwidgets"])

    def test_missing_package_with_a_known_source_is_built(self):
        log = 'package configuration file provided by "{}" with any of'
        with mock.patch.object(native.recipes, "build", return_value=self.root / "prefix") as build:
            self.assertFalse(self.configuration.provide(log.format("Mystery")))
            self.assertTrue(self.configuration.provide(log.format("SDL3")))
        build.assert_called_once_with("sdl3", None, native.Configuration)
        self.assertEqual(self.configuration.prefixes, [self.root / "prefix"])

    @unittest.skipUnless(shutil.which("cmake") and shutil.which("ninja"), "needs cmake and ninja")
    def test_tool_the_project_builds_and_runs_by_name_is_found(self):
        (self.root / "src").mkdir()
        (self.root / "src/tool.sh").write_text("#!/bin/sh\necho done > \"$1\"\n")
        (self.root / "src/CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.20)\nproject(t NONE)\n"
            "add_custom_command(OUTPUT bin/mytool COMMAND mkdir -p bin COMMAND cp ${CMAKE_SOURCE_DIR}/tool.sh bin/mytool COMMAND chmod +x bin/mytool)\n"
            "add_custom_target(mytool DEPENDS ${CMAKE_BINARY_DIR}/bin/mytool)\n"
            "add_custom_command(OUTPUT out COMMAND mytool ${CMAKE_BINARY_DIR}/out)\n"
            "add_custom_target(use ALL DEPENDS ${CMAKE_BINARY_DIR}/out)\n")
        build = self.root / "out/build"
        subprocess.run(["cmake", "-S", str(self.root / "src"), "-B", str(build), "-G", "Ninja"],
                       check=True, capture_output=True)
        native.compile_all(build, 1)
        self.assertEqual((build / "out").read_text(), "done\n")

    @unittest.skipUnless(shutil.which("cmake") and shutil.which("ninja"), "needs cmake and ninja")
    def test_failed_style_check_of_the_project_does_not_stop_the_build(self):
        source = self.root / "out/source"
        source.mkdir(parents=True)
        (source / "check_style.sh").write_text("exit 1\n")
        (source / "CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.20)\nproject(t NONE)\n"
            "add_custom_command(OUTPUT check.stamp COMMAND bash ${CMAKE_SOURCE_DIR}/check_style.sh"
            " COMMAND ${CMAKE_COMMAND} -E touch check.stamp)\n"
            "add_custom_target(check ALL DEPENDS ${CMAKE_BINARY_DIR}/check.stamp)\n")
        build = self.root / "out/build"
        subprocess.run(["cmake", "-S", str(source), "-B", str(build), "-G", "Ninja"], check=True, capture_output=True)
        native.compile_all(build, 1)
        self.assertTrue((build / "check.stamp").exists())

    def test_neighbour_folder_the_project_points_at_is_copied_along(self):
        (self.root / "repo/game").mkdir(parents=True)
        (self.root / "repo/libs").mkdir()
        (self.root / "repo/libs/a.c").write_text("")
        (self.root / "repo/game/CMakeLists.txt").write_text("add_library(a ../libs/a.c)\n")
        native.prepare_source(self.root / "repo/game", self.root / "out")
        self.assertTrue((self.root / "out/libs/a.c").is_file())

    def test_java_that_needs_a_downloaded_library_is_left_out_with_its_users(self):
        for name, text in (("Game", "class Game extends SDLActivity {}"),
                           ("Files", "import androidx.core.content.X;\nclass Files {}"),
                           ("Base", "class Base extends Files {}")):
            (self.root / f"{name}.java").write_text(text)
        self.assertEqual([path.stem for path in sdlapk.buildable_java(self.root)], ["Game"])

    def test_sdl_executable_is_relinked_as_the_library_the_activity_loads(self):
        line = ": && clang++ -fPIE -pie -Xlinker --dependency-file=x/link.d a.o -o game /p/libSDL3.so && :\n"
        tests = line.replace("-o game", "-o game_test")
        done = subprocess.CompletedProcess([], 0, stdout=tests + line)
        with mock.patch.object(sdlapk.subprocess, "run", return_value=done):
            words = sdlapk.link_command(self.root)
        self.assertEqual(sdlapk.shared_link(words, ["e.o"], "libmain.so"),
                         ["clang++", "a.o", "-o", "libmain.so", "/p/libSDL3.so", "e.o", "-shared",
                          "-Wl,-Bsymbolic", "-llog",
                          "-Wl,--as-needed", "-lz", "-lm", "-Wl,--no-undefined"])

    def test_game_wins_over_a_tool_and_project_malloc_header_keeps_the_system_one(self):
        lines = (": && clang++ -pie a.o b.o d.o -o game -L/p -lSDL3 && :\n"
                 ": && clang++ -pie c.o -o extract -L/p -lSDL3 && :\n")
        with mock.patch.object(sdlapk.subprocess, "run",
                               return_value=subprocess.CompletedProcess([], 0, stdout=lines)):
            self.assertIn("game", sdlapk.link_command(self.root))
        (self.root / "src").mkdir()
        (self.root / "src/malloc.h").write_text("#include <stdlib.h>\n")
        target, changed = native.prepare_source(self.root / "src", self.root / "work")
        self.assertIn("#include_next <malloc.h>", (target / "malloc.h").read_text())
        self.assertEqual(changed, ["malloc-shim:malloc.h"])
        self.assertEqual(native.recipes.missing("Could not find SDL3_INCLUDE using the following files"), ["sdl3"])

    def test_sdl_entry_and_launcher_take_env_and_a_game_folder(self):
        self.assertIn('setenv("A", "1", 1);\n    return main', sdlapk.entry_source(("A=1",)))
        self.assertIn("ACTION_OPEN_DOCUMENT_TREE", sdlapk.launcher_source("org.fca.g", "game.exe"))
        self.assertNotIn("ACTION_OPEN_DOCUMENT_TREE", sdlapk.launcher_source("org.fca.g"))
        self.assertNotIn('"fca-data")', sdlapk.launcher_source("org.fca.g", "game.exe"))
        with self.assertRaises(ValueError):
            sdlapk.entry_source(("broken",))
        self.assertIn('"\\042\\303\\261"', sdlapk.entry_source(('B="\u00f1',)))

    @unittest.skipUnless(shutil.which("cmake"), "needs cmake")
    def test_data_is_installed_although_the_programs_were_never_built(self):
        (self.root / "src/data").mkdir(parents=True)
        (self.root / "src/data/a.txt").write_text("x")
        (self.root / "src/m.c").write_text("int main(void) { return 0; }\n")
        (self.root / "src/CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.20)\nproject(t C)\nadd_executable(tool m.c)\n"
            "install(TARGETS tool DESTINATION bin)\ninstall(DIRECTORY data DESTINATION share/t)\n")
        build = self.root / "build"
        subprocess.run(["cmake", "-S", str(self.root / "src"), "-B", str(build)], check=True, capture_output=True)
        with (self.root / "log").open("w") as log:
            sdlapk.install_data(build, self.root / "stage", log)
        self.assertTrue((self.root / "stage/share/t/data/a.txt").is_file())
        self.assertFalse((build / "tool").exists())

    def test_missing_packages_are_read_from_every_way_cmake_reports_them(self):
        log = ('Package "PhysFS" couldn\'t be found with pkg-config\nCould NOT find Botan (missing: x)\n'
               "Package LibtorrentRasterbar >= 1.2.19 not found with CMake\nCould NOT find Mystery")
        self.assertEqual(native.recipes.missing(log), ["physfs", "botan", "libtorrentrasterbar"])

    def test_project_without_cmake_still_gets_a_report_and_a_partial_library(self):
        source = self.root / "loose"
        source.mkdir()
        (source / "good.c").write_text("int good(void) { return 1; }\n")
        (source / "bad.c").write_text('#include "windows_only.h"\n')
        text = rescue.rescue(source, self.root / "rescued").read_text()
        self.assertIn("1/2", text)
        self.assertIn("windows_only.h", text)
        self.assertTrue((self.root / "rescued/partial.a").is_file())

    def test_the_activity_a_project_ships_is_found(self):
        folder = self.root / "mk/android/java/org/game"
        folder.mkdir(parents=True)
        (folder / "Main.java").write_text("package org.game;\npublic class Main extends SDLActivity {}\n")
        self.assertEqual(sdlapk.project_activity(self.root / "mk"), ("org.game.Main", folder))

    @unittest.skipUnless(shutil.which("cmake"), "needs cmake")
    def test_dependency_patch_applies_once(self):
        source = self.root / "_deps/wxwidgets/work/src/include/wx/android"
        source.mkdir(parents=True)
        (source / "config_android.h").write_text("#if !defined(__WXQT__)\n")
        (source / "chkconf.h").write_text("#ifndef __WXQT__\n")
        base = source.parents[2]
        script = self.root / "run.cmake"
        script.write_text(f'set(CMAKE_SOURCE_DIR "{base}")\nset(CMAKE_BINARY_DIR "/b/_deps/wxwidgets/work/build")\n'
                          + native.Configuration.dependency_block("wxwidgets") * 2)
        subprocess.run(["cmake", "-P", str(script)], check=True, capture_output=True)
        for name in ("config_android.h", "chkconf.h"):
            self.assertEqual((source / name).read_text(), "#if !defined(__WXQT__) && !defined(__LP64__)\n")

    def test_test_programs_are_turned_off_once(self):
        cache = "MUSE_ENABLE_UNIT_TESTS:BOOL=ON\nMUSE_ENABLE_UNIT_TESTS_CODE_COVERAGE:BOOL=OFF\n"
        options = native._TESTS_ON.findall(cache)
        self.assertEqual(options, ["MUSE_ENABLE_UNIT_TESTS"])
        self.assertTrue(self.configuration.skip_tests(options))
        self.assertFalse(self.configuration.skip_tests(options))
        self.assertIn("MUSE_ENABLE_UNIT_TESTS=OFF", self.configuration.defines)

    def test_missing_qt_component_without_android_module_is_stubbed(self):
        directory = native.stub_qt_component(self.root, "DBus", "6.12.1")
        self.assertIn("Qt6::DBus", (directory / "Qt6DBusConfig.cmake").read_text())
        self.assertIsNone(qt.module_of("DBus"))
        self.assertEqual(qt.module_of("Quick"), "qtdeclarative")

    def test_measure_counts_units_by_area_and_groups_gaps(self):
        build, source = self.root / "out/build", self.root / "src"
        (build / "a.o").write_text("")
        commands = [{"directory": str(build), "file": str(source / "src/app/a.cpp"), "output": "a.o"},
                    {"directory": str(build), "file": str(source / "src/app/b.cpp"), "output": "b.o"}]
        (build / "compile_commands.json").write_text(json.dumps(commands))
        log = f"{source}/src/app/b.cpp:3:10: fatal error: 'alsa/asoundlib.h' file not found\n"
        report = native.measure(build, source, log)
        self.assertEqual((report["compiled"], report["units"], report["areas"]), (1, 2, {"src/app": "1/2"}))
        self.assertEqual(report["gaps"][0]["key"], "alsa/asoundlib.h")

    def test_host_include_paths_are_rewritten_in_a_copy(self):
        source = self.root / "src"
        source.mkdir()
        original = '  #include "/usr/include/linux/magic.h"\n#include "local.h"\n'
        (source / "a.cpp").write_text(original)
        copy, changed = native.prepare_source(source, self.root / "out")
        self.assertEqual((copy / "a.cpp").read_text(), '  #include <linux/magic.h>\n#include "local.h"\n')
        self.assertEqual(changed, ["host-include:a.cpp"])
        self.assertEqual((source / "a.cpp").read_text(), original)
        self.assertEqual(native.prepare_source(source, self.root / "out")[1], [])

    @unittest.skipUnless(shutil.which("llvm-ar") and shutil.which("clang++"), "needs llvm")
    def test_x11_is_answered_with_a_stub_header_and_an_empty_library(self):
        libraries = native.bionic_libraries(self.root / "lib", self.root / "sysroot")
        self.assertTrue((libraries / "libX11.a").is_file())
        self.assertIn("c++_static", (libraries / "libc++_shared.a").read_text())
        source = "#include <X11/Xlib.h>\nint main() { return XOpenDisplay(nullptr) != nullptr; }\n"
        subprocess.run(["clang++", "-fsyntax-only", "-isystem", str(native.COMPAT / "bionic"), "-x", "c++", "-"],
                       input=source, text=True, check=True)

    @unittest.skipUnless(shutil.which("llvm-nm") and shutil.which("clang"), "needs llvm")
    def test_undefined_symbols_become_imports(self):
        library = self.root / "lib.so"
        source = "int Pa_Open(void) { return 1; } int keep(void) { return Pa_Open(); }\n"
        subprocess.run(["clang", "-shared", "-fPIC", "-x", "c", "-", "-o", str(library)],
                       input=source, text=True, check=True)
        self.assertEqual(qtapk.undefine(library, {"Pa_Open"}), 1)
        self.assertIn("Pa_Open", qtapk._symbols(library, "--undefined-only"))
        self.assertIn("keep", qtapk._symbols(library, "--defined-only"))

    def test_manifest_loses_the_gradle_only_parts(self):
        text = ('<manifest package="org.qtproject.example">\n<application\n a="1">\n'
                '<activity android:name="org.qtproject.qt.android.bindings.QtActivity"/>'
                '<provider authorities="${applicationId}.p">\n<meta-data/>\n</provider>\n</application></manifest>')
        fixed = qtapk.fix_manifest(text, "org.fca.demo")
        self.assertIn('package="org.fca.demo"', fixed)
        self.assertNotIn("provider", fixed)
        self.assertIn('android:name="org.fca.qt.FcaQtActivity"', fixed)
        self.assertIn('android:extractNativeLibs="true"', fixed)

    @unittest.skipUnless(shutil.which("llvm-nm") and shutil.which("patchelf") and shutil.which("clang++"), "needs llvm")
    def test_libraries_using_what_android_lacks_get_the_compat_library(self):
        sysroot = native.ndk_sysroot()
        source = (f'extern "C" long h(const void*, long) __asm__("{qtapk._HASH}"); extern "C" int semget(int, int, int);'
                  ' extern "C" long use() { return h("a", 1) + semget(1, 1, 0); }')
        subprocess.run(["clang++", "--target=aarch64-linux-android28", f"--sysroot={sysroot}", "-shared", "-fPIC",
                        "-nostdlib++", "--unwindlib=none", "-x", "c++", "-", "-o", str(self.root / "libneeds.so")],
                       input=source, text=True, check=True)
        self.assertEqual(qtapk.add_compat(self.root, sysroot), ["libneeds.so"])
        self.assertIn(qtapk._HASH, qtapk._symbols(self.root / "libfca_compat.so", "--defined-only"))
        self.assertLessEqual({"semget", "setenv"}, qtapk._symbols(self.root / "libfca_compat.so", "--defined-only"))

    @unittest.skipUnless(shutil.which("llvm-readelf") and shutil.which("clang"), "needs llvm")
    def test_project_libraries_the_app_needs_are_bundled(self):
        build, apk = self.root / "build", self.root / "apk"
        build.mkdir()
        apk.mkdir()

        def shared(output, *linked):
            subprocess.run(["clang", "-shared", "-fPIC", "-x", "c", "/dev/null", "-x", "none", "-o", str(output),
                            "-Wl,--no-as-needed", f"-Wl,-soname,{output.name}", *map(str, linked)], check=True)

        shared(build / "libinner.so")
        shared(build / "libouter.so", build / "libinner.so")
        shared(apk / "libapp.so", build / "libouter.so")
        self.assertEqual(sorted(qtapk.bundle_needed(apk, build)), ["libinner.so", "libouter.so"])

    def test_ndk_extracts_only_the_requested_level(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as package:
            package.writestr(f"{ndk._PREFIX}28/libc.so", "28")
            package.writestr(f"{ndk._PREFIX}29/libc.so", "29")
        target = ndk.ensure_platform(self.root, 28, archive)
        self.assertEqual([path.name for path in target.iterdir()], ["libc.so"])
        with self.assertRaises(ValueError):
            ndk.ensure_platform(self.root, 99, archive)


if __name__ == "__main__":
    unittest.main()
