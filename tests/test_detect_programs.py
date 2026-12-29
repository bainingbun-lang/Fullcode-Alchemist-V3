import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fca.analysis.detect import analyze_project
from fca.engine import qmake, sdlapk
from fca.engine.native import needs_immediate_gl


class Project(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write(self, name, text=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def programs(self):
        return [t for t in analyze_project(self.root, port=True)["targets"] if t["type"] == "executable"]


class ScatteredProgramTests(Project):
    def test_windows_entry_in_any_folder(self):
        self.write("code/tool.cpp", '#include "tool.h"\nint WINAPI WinMain(HINSTANCE a, HINSTANCE b, LPSTR c, int d) { return 0; }')
        self.write("code/tool.h", "#include <windows.h>")
        self.assertEqual(self.programs()[0]["sources"], ["code/tool.cpp"])

    def test_stale_makefile_prefers_graphical_program(self):
        self.write("app/Makefile", "SRC = view.c ../src/logic.c\n")
        self.write("app/sdl/view.c", '#include <SDL2/SDL.h>\n#include "../src/logic.h"\nint main(int c, char **v) { return 0; }')
        self.write("app/src/main.c", "int main(void) { return 0; }")
        self.write("app/src/logic.c", '#include "logic.h"')
        self.write("app/src/logic.h")
        self.assertEqual(self.programs()[0]["sources"], ["app/sdl/view.c", "app/src/logic.c"])

    def test_two_graphical_programs_stay_ambiguous(self):
        for name in ("one/a.c", "two/b.c"):
            self.write(name, "#include <SDL2/SDL.h>\nint main(void) { return 0; }")
        self.assertEqual(self.programs(), [])


class QmakeTests(Project):
    def test_application_becomes_cmake(self):
        self.write("App/App.pro", "QT += core gui\ngreaterThan(QT_MAJOR_VERSION, 4): QT += widgets\n"
                                  "win32 {\n  SOURCES += windows.cpp\n}\nSOURCES += \\\n  main.cpp\nFORMS += window.ui\n")
        for name in ("App/main.cpp", "App/windows.cpp", "App/window.ui"):
            self.write(name)
        self.assertTrue(qmake.detects(self.root))
        text = qmake.cmake_lists(self.root, self.root / "App/App.pro")
        self.assertIn("COMPONENTS Core Gui Widgets", text)
        self.assertIn("App/window.ui", text)
        self.assertNotIn("windows.cpp", text)

    def test_prolog_and_cmake_projects_are_left_alone(self):
        self.write("facts.pro", "parent(a, b).\n")
        self.assertFalse(qmake.detects(self.root))
        self.write("App.pro", "SOURCES = main.cpp\n")
        self.write("CMakeLists.txt")
        self.assertFalse(qmake.detects(self.root))


class QmakeConfinementTests(Project):
    def setUp(self):
        super().setUp()
        self.outside = self.root / "host.cpp"
        self.outside.write_text("secret")
        self.root = self.root / "project"
        self.write("main.cpp")
        self.write("App.pro", "SOURCES = main.cpp stolen.cpp\nRESOURCES = app.qrc\n")
        self.write("app.qrc", "<RCC><qresource><file>main.cpp</file></qresource></RCC>")
        (self.root / "stolen.cpp").symlink_to(self.outside)

    def test_links_to_host_files_are_not_sources(self):
        self.assertNotIn("stolen.cpp", qmake.cmake_lists(self.root, self.root / "App.pro"))

    def test_resources_outside_the_project_are_refused(self):
        for entry in ("../host.cpp", str(self.outside), "stolen.cpp", "<![CDATA[../host.cpp]]>"):
            self.write("app.qrc", f"<RCC><qresource><file>{entry}</file></qresource></RCC>")
            with self.assertRaisesRegex(ValueError, "outside the project"):
                qmake.cmake_lists(self.root, self.root / "App.pro")
        self.write("app.qrc", '<RCC xmlns="x"><qresource><file>../host.cpp</file></qresource></RCC>')
        with self.assertRaisesRegex(ValueError, "outside the project"):
            qmake.cmake_lists(self.root, self.root / "App.pro")

    def test_a_dangling_cmake_lists_link_is_not_written_through(self):
        target = self.root.parent / "written"
        (self.root / "CMakeLists.txt").symlink_to(target)
        output = self.root.parent / "output"
        with mock.patch.object(qmake, "survey", return_value={"apk": "app.apk"}):
            qmake.package(self.root, output, 1)
        self.assertFalse(target.exists())
        self.assertFalse((output / "qmake-project/CMakeLists.txt").is_symlink())


class ImmediateGlTests(unittest.TestCase):
    def test_retry_only_when_gles_lacks_immediate_mode(self):
        gaps = [{"key": "glBegin"}]
        self.assertTrue(needs_immediate_gl({"applied": ["built-from-source:fca-gles"], "gaps": gaps}))
        self.assertFalse(needs_immediate_gl({"applied": ["built-from-source:opengl"], "gaps": gaps}))
        self.assertFalse(needs_immediate_gl({"applied": ["built-from-source:fca-gles"], "gaps": []}))

    def test_window_attributes_stay_on_gles(self):
        self.assertIn("-Wl,--wrap=SDL_GL_SetAttribute", sdlapk._GL_WRAPS)
        self.assertIn("__wrap_SDL_GL_SetAttribute", sdlapk._GL)


class FontTests(unittest.TestCase):
    def test_wraps_only_programs_linked_with_sdl_ttf(self):
        self.assertTrue(sdlapk._uses_ttf(["clang++", "-lSDL2", "-lSDL2_ttf"]))
        self.assertTrue(sdlapk._uses_ttf(["/opt/lib/libSDL2_ttf.a"]))
        self.assertFalse(sdlapk._uses_ttf(["-lSDL2", "-lSDL2_image"]))

    def test_desktop_font_paths_fall_back_to_the_android_font(self):
        self.assertIn('"/Library/Fonts/"', sdlapk._FONT)
        self.assertIn("/system/fonts/Roboto-Regular.ttf", sdlapk._FONT)
        self.assertIn("__wrap_TTF_OpenFont", sdlapk._FONT)


if __name__ == "__main__":
    unittest.main()
