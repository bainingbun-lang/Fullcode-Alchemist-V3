import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fca.cli.apk import choose, make_apk
from fca.engine import terminal

_GAME = r"""
#include <assert.h>
#include <argp.h>
#include <ncursesw/curses.h>
#include "game.h"

static void tap(int row, int column)
{
    SDL_Event e={.type=SDL_FINGERDOWN};
    e.tfinger.x=(column+0.5f)/12;
    e.tfinger.y=(480+(row+0.5f)*48)/672;
    assert(SDL_PushEvent(&e)==1);
}

static int parse(int key, char *arg, struct argp_state *state)
{
    assert(!arg);
    if (key==ARGP_KEY_NO_ARGS) *(int *)state->input=1;
    return ARGP_ERR_UNKNOWN;
}

int main(int argc, char **argv)
{
    struct argp spec={.parser=parse};
    int defaults=0;
    assert(argp_parse(&spec,argc,argv,0,NULL,&defaults)==0 && defaults);
    assert(argp_parse(&spec,2,argv,0,NULL,&defaults)==ENOTSUP);
    assert(initscr());
    int y,x;
    getmaxyx(stdscr,y,x);
    assert(y==30 && x==80);
    assert(init_color(10,0,1000,0)==OK);
    assert(init_pair(4,10,-1)==OK);
    assert(init_pair(4,256,0)==ERR);
    attron(COLOR_PAIR(4)|A_BOLD);
    mvprintw(2,3,"hp %d",health());
    assert(mvinch(2,6)==('7'|COLOR_PAIR(4)|A_BOLD));
    assert(mvaddch(-1,0,'x')==ERR);
    assert(mvinch(2,6)==inch());
    attroff(A_BOLD|COLOR_PAIR(4));
    box(stdscr,0,0);
    assert(mvinch(0,1)=='-');
    assert(refresh()==OK);
    SDL_Renderer *renderer=SDL_GetRenderer(SDL_GetWindowFromID(1));
    SDL_Rect area={6*12,2*16,1,1};
    Uint32 pixel=0;
    assert(SDL_RenderReadPixels(renderer,&area,SDL_PIXELFORMAT_RGB888,&pixel,4)==0);
    assert((pixel&0xffffff)==0x00ff00);
    init_pair(5,0,196);
    mvaddch(4,6,' '|COLOR_PAIR(5));
    assert(refresh()==OK);
    SDL_Rect bright={6*12,4*16,1,1};
    assert(SDL_RenderReadPixels(renderer,&bright,SDL_PIXELFORMAT_RGB888,&pixel,4)==0);
    assert((pixel&0xffffff)==0xff0000);
    keypad(stdscr,TRUE);
    timeout(100);
    tap(1,10);
    tap(2,9);
    tap(2,10);
    tap(2,11);
    tap(1,1);
    tap(3,9);
    tap(1,1);
    tap(3,10);
    tap(3,11);
    tap(0,10);
    assert(getch()==KEY_UP);
    assert(getch()==KEY_LEFT);
    assert(getch()==KEY_DOWN);
    assert(getch()==KEY_RIGHT);
    assert(getch()=='w');
    assert(getch()=='W');
    assert(getch()==' ');
    assert(getch()=='\n');
    assert(getch()==27);
    SDL_Event e={.type=SDL_KEYDOWN};
    e.key.keysym.sym=SDLK_LEFT;
    SDL_PushEvent(&e);
    assert(wgetch(stdscr)==KEY_LEFT);
    nodelay(stdscr,TRUE);
    assert(getch()==ERR);
    timeout(10);
    Uint32 start=SDL_GetTicks();
    assert(getch()==ERR && SDL_GetTicks()-start>=9);
    erase();
    assert(inch()==' ');
    return endwin();
}
"""


class TerminalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "game"
        self.source.mkdir()
        (self.source / "main.c").write_text("#include <ncurses.h>\nint main(void){initscr();return endwin();}")
        (self.source / "CMakeLists.txt").write_text('message(FATAL_ERROR "must not run")')

    def test_route(self):
        self.assertEqual(choose(self.source), "terminal")
        (self.source / "graphics.h").write_text("#include <SDL2/SDL.h>")
        self.assertEqual(choose(self.source), "port")
        (self.source / "graphics.h").unlink()
        (self.source / "main.c").write_text("#include <curses.h>\nint main(void){return 0;}")
        self.assertEqual(choose(self.source), "port")

    def test_ambiguous_or_commented(self):
        extra = self.source / "other.c"
        extra.write_text("int main(void){return 0;}")
        self.assertEqual(choose(self.source), "port")
        extra.unlink()
        (self.source / "main.c").write_text("#include <ncurses.h>\nint main(void){/* initscr(); */return 0;}")
        self.assertEqual(choose(self.source), "port")

    def test_packaging(self):
        output = self.root / "result"
        apk = output / "game.apk"
        with patch.object(terminal.native, "ndk_sysroot", return_value=self.root), \
             patch.object(terminal.native, "survey", return_value={"configured": True}) as survey, \
             patch.object(terminal.sdlapk, "package", return_value=apk) as package:
            self.assertEqual(make_apk(self.source, output, jobs=3), apk)
            survey.assert_called_once_with(output / "terminal", output, jobs=3, sysroot=self.root)
            package.assert_called_once_with(output / "build", output, self.root, (), None, (), None, internet=False)
        self.assertIn("FATAL_ERROR", (self.source / "CMakeLists.txt").read_text())

    def test_invalid_path(self):
        (self.source / "bad${name}.c").touch()
        with self.assertRaises(ValueError):
            terminal.prepare(self.source, self.root / "generated")

    @unittest.skipUnless(shutil.which("cmake") and shutil.which("pkg-config") and
                         subprocess.run(["pkg-config", "--exists", "sdl2"]).returncode == 0, "needs SDL2 and CMake")
    def test_synthetic_game(self):
        src = self.source / "src" / "game code"
        src.mkdir(parents=True)
        (src / "game.h").write_text("int health(void);")
        (src / "game.c").write_text("int health(void){return 7;}")
        (self.source / "main.c").write_text(_GAME)
        self.assertEqual(choose(self.source), "terminal")
        target, build = self.root / "generated", self.root / "build"
        terminal.prepare(self.source, target)
        subprocess.run(["cmake", "-S", target, "-B", build, "-DCMAKE_C_FLAGS=-include SDL2/SDL.h -Wall -Wextra -Werror"], check=True)
        subprocess.run(["cmake", "--build", build], check=True)
        executable, = build.glob("terminal*")
        subprocess.run([executable], check=True, timeout=5, env=dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_RENDER_DRIVER="software"))
