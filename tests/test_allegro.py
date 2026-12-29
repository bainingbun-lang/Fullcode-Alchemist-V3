import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fca.cli.apk import choose, make_apk
from fca.engine import allegro

_GAME = r"""
#include <allegro5/allegro_primitives.h>
#include <assert.h>
#include "draw.cpp"
int main() {
    assert(al_init());
    ALLEGRO_DISPLAY *d=al_create_display(128,72);
    assert(d && al_get_display_width(d)==128);
    draw();
    ALLEGRO_EVENT_QUEUE *q=al_create_event_queue(), *other=al_create_event_queue();
    ALLEGRO_TIMER *t=al_create_timer(0.005);
    al_register_event_source(q,al_get_keyboard_event_source());
    al_register_event_source(q,al_get_timer_event_source(t));
    al_register_event_source(other,al_get_timer_event_source(t));
    al_register_event_source(other,al_get_mouse_event_source());
    SDL_Event s={};
    s.type=SDL_KEYDOWN;
    s.key.keysym.scancode=SDL_SCANCODE_A;
    SDL_PushEvent(&s);
    s.type=SDL_MOUSEBUTTONDOWN;
    s.button.button=SDL_BUTTON_RIGHT;
    s.button.x=18;
    SDL_PushEvent(&s);
    ALLEGRO_EVENT e;
    assert(al_wait_for_event_timed(q,&e,.5) && e.type==ALLEGRO_EVENT_KEY_DOWN);
    assert(e.keyboard.keycode==ALLEGRO_KEY_A);
    ALLEGRO_KEYBOARD_STATE k;
    al_get_keyboard_state(&k);
    assert(al_key_down(&k,ALLEGRO_KEY_A));
    assert(al_is_event_queue_empty(q));
    assert(al_get_next_event(other,&e) && e.type==ALLEGRO_EVENT_MOUSE_BUTTON_DOWN);
    assert(e.mouse.button==2 && e.mouse.x==18);
    al_start_timer(t);
    assert(al_wait_for_event_timed(q,&e,.5) && e.type==ALLEGRO_EVENT_TIMER);
    assert(e.timer.source==t && e.timer.count>=1);
    al_stop_timer(t);
    assert(!al_is_event_queue_empty(other));
    al_destroy_timer(t);
    assert(al_is_event_queue_empty(other));
    assert(!al_wait_for_event_timed(q,&e,.002));
    al_destroy_event_queue(other);
    al_destroy_event_queue(q);
    al_destroy_display(d);
    al_uninstall_system();
}
"""

_DRAW = """
#include <allegro5/allegro.h>
void draw() {
    al_clear_to_color(al_map_rgb(0,0,0));
    al_draw_filled_rectangle(0,0,20,30,al_map_rgb(255,0,0));
    al_draw_circle(45,50,10,al_map_rgb(0,255,0),2);
    al_flip_display();
}
"""


class AllegroTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "Demo"
        self.project = self.root / "project"
        self.data = self.root / "data"
        (self.source / "src").mkdir(parents=True)
        (self.source / "src/main.cpp").write_text(_GAME)
        (self.source / "src/draw.cpp").write_text(_DRAW)

    def test_desktop_cpp_without_return_is_not_miscompiled(self):
        engine = Path(allegro.__file__).parent
        for path in ("compat/fca_android.toolchain.cmake", "compat/sfml.cmake", "raylib.py"):
            self.assertIn("-fno-strict-return", (engine / path).read_text(), path)

    def test_route(self):
        self.assertEqual(choose(self.source), "allegro")
        for p in self.source.glob("src/*"):
            p.write_text("#include <allegro.h>\n")
        self.assertEqual(choose(self.source), "port")
        (self.source / "src/a.h").write_text('# include "allegro5/allegro_font.h"')
        self.assertEqual(choose(self.source), "allegro")

    def test_generated_inputs(self):
        (self.source / "src/a.h").write_text("#include <allegro5/allegro_ttf.h>\n#include <allegro5/allegro_image.h>")
        (self.source / "src/foo.c").write_text("int helper(void){return 0;}")
        (self.source / "CMakeLists.txt").write_text("message(FATAL_ERROR bad)")
        (self.source / "background.png").write_bytes(b"asset")
        (self.source / "src/unsafe.png").symlink_to(self.source / "background.png")
        (self.source / ".private.txt").write_text("private")
        allegro.prepare(self.source, self.project, self.data)
        cmake = (self.project / "CMakeLists.txt").read_text()
        for expected in ("SDL2_ttf::SDL2_ttf", "SDL2_image::SDL2_image", "game/src/foo.c", "game/src/main.cpp"):
            self.assertIn(expected, cmake)
        self.assertNotIn("draw.cpp", cmake)
        self.assertNotIn("FATAL_ERROR", cmake)
        self.assertEqual(list(self.data.rglob("*")), [self.data / "background.png"])

    def test_package(self):
        output = self.root / "result"
        with patch.object(allegro.native, "ndk_sysroot", return_value=self.root), \
                patch.object(allegro.native, "survey", return_value={"configured": True}), \
                patch.object(allegro.sdlapk, "package", return_value=output / "aldemo.apk") as package:
            self.assertEqual(make_apk(self.source, output), output / "aldemo.apk")
            self.assertEqual(package.call_args.args[3], (output / "resources",))
            self.assertFalse(package.call_args.kwargs["internet"])

    @unittest.skipUnless(shutil.which("sdl2-config") and shutil.which("cmake"), "needs SDL2 development files")
    def test_synthetic_game(self):
        allegro.prepare(self.source, self.project, self.data)
        build = self.root / "build"
        subprocess.run(["cmake", "-S", self.project, "-B", build], check=True)
        subprocess.run(["cmake", "--build", build], check=True)
        subprocess.run([build / "aldemo"], env=dict(os.environ, SDL_VIDEODRIVER="dummy"), check=True, timeout=10)

    def test_ndk_objects(self):
        sysroot = Path(os.environ.get("NDK_SYSROOT", Path.home() / "fca-deps/ndk-r28/sysroot"))
        config = Path("/usr/include/x86_64-linux-gnu/SDL2/_real_SDL_config.h")
        if not (shutil.which("clang") and sysroot.is_dir() and config.exists()):
            self.skipTest("needs Clang, NDK sysroot and Debian x86_64 SDL2 headers")
        allegro.prepare(self.source, self.project, self.data)
        runtime = self.project / "runtime"
        main = self.root / "main.c"
        main.write_text('#include <allegro5/allegro.h>\nint main(void) { return al_init() ? 0 : 1; }')
        for source in (runtime / "bridge.c", main):
            obj = source.with_suffix(".o")
            subprocess.run(["clang", "--target=aarch64-linux-android28", f"--sysroot={sysroot}",
                            "-DSDL_DISABLE_IMMINTRIN_H", "-DSDL_MAIN_HANDLED", "-I/usr/include/SDL2",
                            "-idirafter", config.parents[1], "-I", runtime, "-fPIC", "-c", source, "-o", obj],
                           check=True)
            self.assertEqual(obj.read_bytes()[18:20], b"\xb7\x00")
