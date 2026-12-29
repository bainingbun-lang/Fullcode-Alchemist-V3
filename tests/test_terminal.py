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
    assert(assume_default_colors(7,0)==OK);
    assert(assume_default_colors(300,0)==ERR);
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
    assert(mvaddstr(3,5,"▀▄█◂─│") == OK);
    assert((mvinch(3,5)&A_CHARTEXT)==ACS_UHALF);
    assert((mvinch(3,6)&A_CHARTEXT)==ACS_LHALF);
    assert((mvinch(3,7)&A_CHARTEXT)==ACS_BLOCK);
    assert((mvinch(3,8)&A_CHARTEXT)=='<');
    assert((mvinch(3,9)&A_CHARTEXT)=='-');
    assert((mvinch(3,10)&A_CHARTEXT)=='|');
    assert(mvaddstr(5,0,"╭═║╯░▒☆　１🚩💣|") == OK);
    const char *drawn="+=|+:#*  1 F * |";
    for (int i=0; drawn[i]; ++i) assert((mvinch(5,i)&A_CHARTEXT)==(unsigned char)drawn[i]);
    attrset(0);
    mvaddstr(3,5,"▀▄");
    assert(refresh()==OK);
    SDL_Rect half={5*12,3*16,1,1};
    assert(SDL_RenderReadPixels(renderer,&half,SDL_PIXELFORMAT_RGB888,&pixel,4)==0);
    assert((pixel&0xffffff)==0xffffff);
    half.y+=12;
    assert(SDL_RenderReadPixels(renderer,&half,SDL_PIXELFORMAT_RGB888,&pixel,4)==0);
    assert((pixel&0xffffff)==0);
    half.x+=12;
    assert(SDL_RenderReadPixels(renderer,&half,SDL_PIXELFORMAT_RGB888,&pixel,4)==0);
    assert((pixel&0xffffff)==0xffffff);
    keypad(stdscr,TRUE);
    timeout(100);
    MEVENT mouse;
    mmask_t old;
    assert(getmouse(&mouse)==ERR);
    assert(mousemask(BUTTON1_CLICKED,&old)==BUTTON1_CLICKED && old==0);
    SDL_Event down={.type=SDL_FINGERDOWN};
    down.tfinger.x=0.25f;
    down.tfinger.y=0.25f;
    assert(SDL_PushEvent(&down)==1);
    down.type=SDL_FINGERUP;
    assert(SDL_PushEvent(&down)==1);
    assert(getch()==KEY_MOUSE);
    assert(getmouse(&mouse)==OK && mouse.x==20 && mouse.y==10 && mouse.bstate==BUTTON1_CLICKED);
    assert(getmouse(&mouse)==ERR);
    assert(mousemask(BUTTON1_PRESSED|BUTTON1_RELEASED,&old)==(BUTTON1_PRESSED|BUTTON1_RELEASED));
    assert(old==BUTTON1_CLICKED);
    SDL_Event button={.type=SDL_MOUSEBUTTONDOWN};
    button.button.button=SDL_BUTTON_LEFT;
    button.button.x=35;
    button.button.y=77;
    assert(SDL_PushEvent(&button)==1);
    button.type=SDL_MOUSEBUTTONUP;
    assert(SDL_PushEvent(&button)==1);
    assert(getch()==KEY_MOUSE && getmouse(&mouse)==OK && mouse.bstate==BUTTON1_PRESSED);
    assert(mouse.x==2 && mouse.y==4);
    assert(getch()==KEY_MOUSE && getmouse(&mouse)==OK && mouse.bstate==BUTTON1_RELEASED);
    assert(mousemask(0,NULL)==0);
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


_OVER = r"""
#include <assert.h>
#include <curses.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int holding(void)
{
    return (mvinch(0,3)&A_CHARTEXT)=='7' && (mvinch(LINES-2,0)&A_CHARTEXT)=='e' &&
           (mvinch(LINES-1,0)&A_CHARTEXT)=='S';
}

static void tap(void)
{
    SDL_Event e={.type=SDL_FINGERDOWN};
    SDL_PushEvent(&e);
    e.type=SDL_FINGERUP;
    SDL_PushEvent(&e);
}

static void *player(void *arg)
{
    (void)arg;
    SDL_Event up={.type=SDL_FINGERUP};
    for (int i=0; !holding(); ++i) { assert(i<300); usleep(10000); }
    usleep(100000);
    SDL_PushEvent(&up);
    tap();
    usleep(900000);
    assert(holding());
    SDL_PushEvent(&up);
    usleep(100000);
    assert(write(3,"waited",6)==6);
    tap();
    return NULL;
}

int main(int argc, char **argv)
{
    pthread_t thread;
    assert(initscr());
    mvaddstr(1,3,"7");
    mvaddstr(LINES-1,0,"end");
    refresh();
    erase();
    assert(!pthread_create(&thread,NULL,player,NULL));
    endwin();
    printf("\033[1mScore: %d\033[0m\n",7);
    if (argc>1) exit(3);
    (void)argv;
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

    def test_compile_failure_names_the_error(self):
        report = {"configured": True, "compiled": 1, "units": 2, "gaps": [{"key": "undeclared thing"}]}
        with patch.object(terminal.native, "ndk_sysroot", return_value=self.root), \
             patch.object(terminal.native, "survey", return_value=report), \
             patch.object(terminal.sdlapk, "package") as package:
            with self.assertRaisesRegex(ValueError, "undeclared thing"):
                make_apk(self.source, self.root / "result", jobs=1)
            package.assert_not_called()

    def test_system_folders_move_into_the_app(self):
        (self.source / "scores.c").write_text(
            'const char *dir="/var/games/demo/save/";\n'
            'const char *make="mkdir -p /var/games/demo/save";\n'
            'const char *other="/proc/self/var/games/";\n'
            '/* don\'t touch /tmp/note */\n'
            '// "/tmp/line"\n'
            'char quote=\'"\'; int ratio=a /tmp/b;\n')
        target = self.root / "generated"
        terminal.prepare(self.source, target)
        code = (target / "game" / "scores.c").read_text()
        self.assertIn('"var/games/demo/save/"', code)
        self.assertIn('"mkdir -p var/games/demo/save"', code)
        self.assertIn('"/proc/self/var/games/"', code)
        for kept in ("touch /tmp/note */", '// "/tmp/line"', "a /tmp/b;"):
            self.assertIn(kept, code)
        self.assertIn('"var/games/demo/save",', (target / "include" / "fca_folders.h").read_text())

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

    def test_terminal_size_and_cancellation(self):
        (self.source / "main.c").write_text(r"""
#include <curses.h>
#include <pthread.h>
int main(void) {
    printf("\033[8;44;104t");
    printf("\e[8;999;999t");
    initscr();
    pthread_cancel(pthread_self());
}
""")
        target = self.root / "generated"
        terminal.prepare(self.source, target)
        script = (target / "CMakeLists.txt").read_text()
        self.assertIn("LINES=44 COLS=104", script)
        self.assertIn("cancel.c", script)
        self.assertIn("fca_cancel.h", script)

    @unittest.skipUnless(shutil.which("cc"), "needs a C compiler")
    def test_cooperative_cancel(self):
        test = self.root / "worker.c"
        test.write_text(r"""
#include <assert.h>
#include <errno.h>
#include <fca_cancel.h>
static void *loop(void *arg)
{
    (void)arg;
    for (;;) usleep(1000);
    return NULL;
}
static void *finish(void *arg)
{
    pthread_exit(arg);
}
int main(void)
{
    pthread_t thread;
    void *result;
    for (int i=0;i<16;i++) {
        assert(!pthread_create(&thread,NULL,loop,NULL));
        assert(!pthread_cancel(thread));
        assert(!pthread_join(thread,&result));
        assert(result==PTHREAD_CANCELED);
        assert(!pthread_create(&thread,NULL,finish,&thread));
        assert(!pthread_join(thread,&result));
        assert(result==&thread);
    }
    assert(pthread_cancel(pthread_self())==ESRCH);
}
""")
        exe = self.root / "worker"
        subprocess.run(["cc", "-pthread", "-Wall", "-Wextra", "-Werror", "-I", terminal._RUNTIME / "include",
                        terminal._RUNTIME / "cancel.c", test, "-o", exe], check=True)
        subprocess.run([exe], check=True, timeout=5)

    def test_invalid_path(self):
        (self.source / "bad${name}.c").touch()
        with self.assertRaises(ValueError):
            terminal.prepare(self.source, self.root / "generated")

    @unittest.skipUnless(shutil.which("cmake") and shutil.which("pkg-config") and
                         subprocess.run(["pkg-config", "--exists", "sdl2"]).returncode == 0, "needs SDL2 and CMake")
    def test_last_screen_waits_for_a_new_press(self):
        (self.source / "main.c").write_text(_OVER)
        target, build = self.root / "generated", self.root / "build"
        terminal.prepare(self.source, target)
        script = target / "CMakeLists.txt"
        wrapped = "if(ANDROID)\ntarget_link_options"
        self.assertIn(wrapped, script.read_text())
        script.write_text(script.read_text().replace(wrapped, "if(TRUE)\ntarget_link_options"))
        subprocess.run(["cmake", "-S", target, "-B", build, "-DCMAKE_C_FLAGS=-include SDL2/SDL.h -pthread",
                        "-DCMAKE_EXE_LINKER_FLAGS=-pthread"], check=True)
        subprocess.run(["cmake", "--build", build], check=True)
        executable, = build.glob("terminal*")
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_RENDER_DRIVER="software")
        for args, code in (([], 0), (["exit"], 3)):
            done = subprocess.run(["sh", "-c", 'exec "$@" 3>&1 >/dev/null', "sh", executable, *args],
                                  capture_output=True, timeout=10, env=env)
            self.assertEqual((done.returncode, done.stdout), (code, b"waited"), done.stderr)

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
