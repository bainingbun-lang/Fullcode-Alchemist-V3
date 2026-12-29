import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fca.cli.apk import choose
from fca.engine import desktopgl, native, sdlapk, sdlproject


class SdlProjectTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, text=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_plain_sdl2_program(self):
        self.write("src/main.cpp", '#include <SDL2/SDL.h>\n#include <SDL2/SDL_ttf.h>\n#include "Level.h"\n'
                                   'int main() { TTF_OpenFont("res/a.ttf", 12); return SDLK_SPACE; }\n')
        self.write("src/level.h")
        self.write("res/a.ttf", "font")
        info = sdlproject.describe(self.root)
        self.assertEqual(info["satellites"], ["ttf"])
        self.assertEqual(info["standard"], 14)
        self.assertEqual(choose(self.root), "sdl")
        self.assertEqual(sdlproject.data_root(self.root, info["sources"]), self.root)
        with tempfile.TemporaryDirectory() as generated:
            sdlproject._case_aliases(self.root, ["src"], Path(generated))
            self.assertIn("level.h", (Path(generated) / "Level.h").read_text())
            text = sdlproject.cmake_lists(info, self.root, Path(generated))
        self.assertIn("SDL2_ttf::SDL2_ttf", text)

    def test_folders_already_in_the_output_are_not_deleted(self):
        self.write("game/main.c", "#include <SDL.h>\nint main(void) { return 0; }\n")
        kept = self.write("out/data/mine.txt", "x")
        with self.assertRaisesRegex(ValueError, "empty --output"):
            sdlproject.package(self.root / "game", self.root / "out", 1)
        self.assertTrue(kept.is_file())

    def test_method_names_do_not_ask_for_internet(self):
        self.write("main.cpp", "void f() { connect(a, b); bind(c); listen(); }")
        self.assertFalse(sdlapk.uses_network(self.root, []))
        self.write("net.c", "int f(void) { return socket(2, 1, 0); }")
        self.assertTrue(sdlapk.uses_network(self.root, []))

    def test_windows_program_keeps_the_port_route(self):
        self.write("main.c", "#include <windows.h>\n#include <SDL.h>\nint main(void) { return 0; }\n")
        self.assertIsNone(sdlproject.describe(self.root))
        self.write("main.c", "#ifdef _WIN32\n#include <windows.h>\n#endif\n#include <SDL.h>\n"
                             "int main(void) { return 0; }\n")
        self.assertIsNotNone(sdlproject.describe(self.root))

    def test_data_skips_sources_and_binaries(self):
        self.write("main.c")
        self.write("img/a.png", "png")
        self.write("app.exe", "x")
        with tempfile.TemporaryDirectory() as target:
            sdlproject.copy_data(self.root, Path(target))
            self.assertEqual([p.name for p in Path(target).rglob("*") if p.is_file()], ["a.png"])

    def test_cmake_with_glut_or_pkg_config_is_surveyed(self):
        for script in ("find_package(GLUT REQUIRED)", "pkg_check_modules(SDL2 REQUIRED sdl2)"):
            self.write("CMakeLists.txt", script)
            self.assertEqual(choose(self.root), "survey")

    def test_touch_layout(self):
        layout = sdlproject.touch_layout(["up", "SPACE", "ESCAPE", "p"])
        self.assertTrue(layout["stick"])
        self.assertEqual([b["key"] for b in layout["buttons"]], ["SPACE", "P"])
        self.assertIsNone(sdlproject.touch_layout([]))

    def test_network_permission_only_when_used(self):
        self.write("main.c", "int main(void) { return 0; }\n")
        self.assertFalse(sdlapk.uses_network(self.root, ["-lSDL2"]))
        self.assertTrue(sdlapk.uses_network(self.root, ["-lenet"]))
        self.write("net.c", "void f(void) { socket(1, 2, 3); }\n")
        self.assertTrue(sdlapk.uses_network(self.root, []))

    def test_font_table(self):
        source = self.write("font.c", "static unsigned char SDLTest_FontData[] = {\n /* 0x41 */ 0x18, 0x24,\n};\n")
        self.assertIn("{0x18,0x24}", desktopgl.font_table(source))

    def test_new_returns_zeroed_memory_unless_the_project_replaces_it(self):
        self.assertIn("__attribute__((weak)) void *_Znwm(size_t size) { void *data = calloc", sdlapk.entry_source())

    def test_stick_only_for_programs_that_use_arrows(self):
        self.write("main.c", "int k = SDLK_SPACE;\n")
        self.assertIsNone(sdlproject.arrow_layout(self.root))
        self.write("keys.c", "int k = SDLK_LEFT;\n")
        self.assertTrue(sdlproject.arrow_layout(self.root)["stick"])

    @unittest.skipUnless(shutil.which("cmake"), "needs cmake")
    def test_pkg_config_stand_in(self):
        module = Path(sdlapk.__file__).with_name("compat") / "cmake"
        config = self.write("sdl/SDL2Config.cmake", "add_library(SDL2::SDL2 INTERFACE IMPORTED)\n")
        self.write("app/CMakeLists.txt",
                   "cmake_minimum_required(VERSION 3.16)\nproject(p NONE)\n"
                   f'set(CMAKE_MODULE_PATH "{module}")\nset(FCA_PKG_CONFIG "" CACHE FILEPATH "" FORCE)\n'
                   "find_package(PkgConfig REQUIRED)\npkg_check_modules(SDL REQUIRED IMPORTED_TARGET sdl2>=2.0)\n"
                   "if(NOT TARGET PkgConfig::SDL)\n  message(FATAL_ERROR missing)\nendif()\n")
        subprocess.run(["cmake", "-S", str(self.root / "app"), "-B", str(self.root / "build"),
                        f"-DSDL2_DIR={config.parent}", "-DCMAKE_FIND_PACKAGE_PREFER_CONFIG=ON",
                        "-DCMAKE_MAKE_PROGRAM=/bin/true"], check=True, capture_output=True)

    def test_sanitizers_and_tests_are_turned_off(self):
        cache = "ENABLE_ASAN:BOOL=ON\nGAME_WERROR:BOOL=ON\nBUILD_TESTING:BOOL=ON\nUSE_AUDIO:BOOL=ON\n"
        self.assertEqual(native._TESTS_ON.findall(cache), ["ENABLE_ASAN", "GAME_WERROR", "BUILD_TESTING"])

    def test_scancodes_count_as_keys(self):
        self.assertEqual(sdlproject.used_keys(["SDL_SCANCODE_UP SDLK_a SDL_SCANCODE_UP"]), ["UP", "a"])
