import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fca.engine import desktopgl, native, sdlapk


class GlutTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def prepare(self, script):
        (self.root / "CMakeLists.txt").write_text(script)
        font = self.root / "src/src/test/SDL_test_font.c"
        font.parent.mkdir(parents=True, exist_ok=True)
        font.write_text("static unsigned char SDLTest_FontData[] = {\n /* 0x41 */ 0x18, 0x24,\n};\n")
        config = native.Configuration(self.root, self.root / "build", self.root / "sysroot")
        with patch.object(native.recipes, "build", side_effect=lambda name, *_: self.root / name), \
                patch.object(desktopgl.subprocess, "run"):
            native.prepare_graphics(config)
        return config

    def test_unreferenced_example(self):
        example = self.root / "examples"
        example.mkdir()
        (example / "CMakeLists.txt").write_text("find_package(GLUT REQUIRED)")
        self.assertFalse(self.prepare("project(app)").prefixes)

    def test_glut(self):
        for script in ("find_package(GLUT REQUIRED)", "target_link_libraries(app PRIVATE GLUT::GLUT)",
                       "target_link_libraries(app\n freeglut GL)"):
            config = self.prepare(script)
            self.assertEqual([p.name for p in config.prefixes], ["glut", "sdl2", "opengl", "glu"])
            prefix = config.prefixes[0]
            self.assertTrue((prefix / "include/GL/freeglut.h").is_file())
            self.assertIn("-lGLU -lGL", (prefix / "lib/libglut.a").read_text())
            self.assertTrue(any("libSDL2.so" in item for item in config.defines))

    def test_sdl_desktop_only(self):
        for lib in ("GL", "-lGL", "OpenGL::GL", "GLESv2", "GLESv3"):
            config = self.prepare(f"find_package(SDL2 REQUIRED)\ntarget_link_libraries(app {lib})")
            self.assertEqual(config.app_flags, "-DSDL_MAIN_HANDLED")
            self.assertEqual(bool(config.prefixes), not lib.startswith("GLES"))
        config = self.prepare("pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)")
        self.assertEqual(config.app_flags, "-DSDL_MAIN_HANDLED")
        self.assertFalse(self.prepare("# find_package(GLUT REQUIRED)\nfind_package(GLUT QUIET)").prefixes)

    def test_relink_glut_executable_only(self):
        (self.root / "libfcaglut.a").touch()
        (self.root / "libSDL2.so").touch()
        for lib in ("-lglut", "-lfreeglut", "libs/libglut.a"):
            lines = f"clang -pie -L. -o helper helper.o\nclang -pie -L. -o demo demo.o {lib}"
            with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, lines)):
                words = sdlapk.link_command(self.root)
            self.assertIn("-lGL", words)
            self.assertEqual(sdlapk._sdl_library(self.root, words), self.root / "libSDL2.so")

    @unittest.skipUnless(shutil.which("cc") and Path("/usr/include/SDL2/SDL.h").exists()
                         and Path("/usr/include/GL/gl.h").exists(), "needs SDL2 and GL development headers")
    def test_callbacks(self):
        source = desktopgl.HERE / "sdl"
        (self.root / "GL").mkdir()
        (self.root / "GL/glu.h").touch()
        (self.root / "fca_font.h").write_text("static const unsigned char SDLTest_FontData[2048];\n")
        program = self.root / "callbacks.c"
        program.write_text(r"""
#include <assert.h>
#include "glut.c"
static int frames, clicks, keys, tick;
static void timer_callback(int value) { tick = value; glutPostRedisplay(); }
static void draw(void) {
    if (++frames == 2) glutLeaveMainLoop();
    else glutTimerFunc(2, timer_callback, 7);
}
static void click(int b, int s, int x, int y) {
    assert(b == GLUT_LEFT_BUTTON && s == GLUT_DOWN && x == 9);
    clicks++;
}
static void arrow(int k, int x, int y) {
    assert(k == GLUT_KEY_UP);
    keys++;
}
void SDL_GL_GetDrawableSize(SDL_Window *w, int *x, int *y) { *x = 720; *y = 480; }
void SDL_DestroyWindow(SDL_Window *w) {}
void SDL_GL_DeleteContext(SDL_GLContext c) {}
void glViewport(int x, int y, int w, int h) { assert(w == 720 && h == 480); }
int main(void) {
    SDL_Init(SDL_INIT_EVENTS);
    window = (SDL_Window *)1;
    glutInitDisplayMode(GLUT_DOUBLE);
    glutMouseFunc(click);
    glutSpecialFunc(arrow);
    glutDisplayFunc(draw);
    SDL_Event e = {.button = {.type = SDL_MOUSEBUTTONDOWN, .button = SDL_BUTTON_LEFT, .x = 9}};
    SDL_PushEvent(&e);
    e.type = SDL_KEYDOWN;
    e.key.keysym.sym = SDLK_UP;
    SDL_PushEvent(&e);
    glutMainLoop();
    assert(tick == 7 && frames == 2 && clicks == 1 && keys == 1 && glutGet(GLUT_WINDOW_WIDTH) == 720);
    SDL_Quit();
}
""")
        exe = self.root / "callbacks"
        subprocess.run(["cc", f"-I{source}", f"-I{self.root}", "-I/usr/include/SDL2", str(program),
                        "-lSDL2", "-lGL", "-lm", "-Wl,--wrap=glReadPixels", "-o", str(exe)], check=True)
        subprocess.run([exe], check=True, timeout=5)
