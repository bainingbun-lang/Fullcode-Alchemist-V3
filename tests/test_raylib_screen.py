import shutil
import subprocess

import pytest

from fca.engine import raylib


def test_backend_detection(tmp_path):
    assert not raylib._fit_screen(tmp_path)
    backend = tmp_path / "platforms/rcore_android.c"
    backend.parent.mkdir()
    backend.write_text("""
SetupFramebuffer(CORE.Window.display.width, CORE.Window.display.height);
ANativeWindow_setBuffersGeometry(platform.app->window, CORE.Window.render.width, CORE.Window.render.height, format);
CORE.Window.render.width = CORE.Window.screen.width;
CORE.Window.render.height = CORE.Window.screen.height;
""")
    assert raylib._fit_screen(tmp_path)
    backend.write_text(backend.read_text().replace("CORE.Window.screen.width", "width"))
    assert not raylib._fit_screen(tmp_path)


@pytest.mark.skipif(not shutil.which("cc"), reason="requires a C compiler")
def test_raylib_screen(tmp_path):
    (tmp_path / "rcore.c").write_text("""
#include <assert.h>
#include <stdint.h>

typedef int ANativeWindow;
typedef struct { int width, height; } Size;
typedef struct { int x, y; } Point;
typedef struct { Size screen, display; Point renderOffset; float screenScale; } Window;
static struct { Window Window; } CORE;
static ANativeWindow game, other;
static struct App { ANativeWindow *window; } app = {&game};
static struct { struct App *app; } platform = {&app};
static float MatrixIdentity(void) { return 1.0f; }
""")
    test = tmp_path / "test.c"
    test.write_text("""
#include "screen.c"

static int calls, fail;
static Size buffer;
int32_t __real_ANativeWindow_setBuffersGeometry(ANativeWindow *window, int32_t width, int32_t height, int32_t format)
{
    assert(window && format == 42);
    calls++;
    buffer = (Size){width, height};
    return fail && calls == 1 ? -1 : 0;
}

static void fit(int sw, int sh, int dw, int dh, int bw, int bh)
{
    calls = 0;
    CORE.Window = (Window){{sw,sh}, {dw,dh}, {0,0}, 0.75f};
    assert(__wrap_ANativeWindow_setBuffersGeometry(&game,dw,dh,42)==0);
    assert(calls==1 && buffer.width==bw && buffer.height==bh);
    assert(CORE.Window.screenScale==1.0f);
    assert(CORE.Window.renderOffset.x==bw-sw);
    assert(CORE.Window.renderOffset.y==bh-sh);
    assert(CORE.Window.screen.width==sw && CORE.Window.screen.height==sh);
    assert(CORE.Window.display.width==dw && CORE.Window.display.height==dh);
}

int main(void)
{
    fit(768,768,1280,720,1365,768);
    fit(1000,1000,1280,720,1778,1000);
    fit(1600,800,1280,720,1600,900);
    fit(1920,1080,1280,720,1920,1080);
    fit(1920,1080,720,1280,1920,3413);
    CORE.Window = (Window){{800,600},{1280,720},{267,0},1.0f};
    assert(__wrap_ANativeWindow_setBuffersGeometry(&game,1067,600,42)==0);
    assert(buffer.width==1067 && buffer.height==600 && CORE.Window.renderOffset.x==267);
    CORE.Window = (Window){{900,900},{1280,720},{560,0},0.8f};
    assert(__wrap_ANativeWindow_setBuffersGeometry(&other,1280,720,42)==0);
    assert(buffer.width==1280 && buffer.height==720 && CORE.Window.renderOffset.x==560);
    calls=0;
    fail=1;
    assert(__wrap_ANativeWindow_setBuffersGeometry(&game,1280,720,42)==0);
    assert(calls==2 && buffer.width==1280 && buffer.height==720);
    assert(CORE.Window.renderOffset.x==560 && CORE.Window.screenScale==0.8f);
    fail=0;
    CORE.Window.screen=(Size){7680,4320};
    assert(__wrap_ANativeWindow_setBuffersGeometry(&game,1280,720,42)==0);
    assert(buffer.width==1280 && buffer.height==720);
    return 0;
}
""")
    binary = tmp_path / "test"
    subprocess.run(["cc", "-std=c11", "-Wall", "-Werror", "-I", tmp_path, "-I", raylib._SCREEN.parent,
                    test, "-o", binary], check=True)
    subprocess.run([binary], check=True)
