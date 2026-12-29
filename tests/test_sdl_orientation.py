import shutil
import subprocess

import pytest

from fca.engine import sdlapk

_STUBS = r"""
#include <assert.h>
#include <string.h>
static const char *hint = "";
static int asked = -1;
int SDL_SetHintWithPriority(const char *name, const char *value, int priority)
{
    assert(!strcmp(name, "SDL_IOS_ORIENTATIONS"));
    hint = value;
    asked = priority;
    return 1;
}
SDL_Window *__real_SDL_CreateWindow(const char *t, int x, int y, int w, int h, unsigned f) { return 0; }
SDL_Renderer *__real_SDL_CreateRenderer(SDL_Window *w, int i, unsigned f) { return 0; }
void __real_SDL_SetWindowSize(SDL_Window *w, int x, int y) {}
unsigned __real_SDL_GetMouseState(int *x, int *y) { return 0; }
SDL_Renderer *SDL_GetRenderer(SDL_Window *w) { return 0; }
int SDL_RenderSetLogicalSize(SDL_Renderer *r, int w, int h) { return 0; }
void SDL_RenderWindowToLogical(SDL_Renderer *r, int x, int y, float *a, float *b) {}

static const char *open_window(int w, int h)
{
    hint = "";
    __wrap_SDL_CreateWindow("", 0, 0, w, h, 0x20u);
    return hint;
}

int main(void)
{
    assert(!strcmp(open_window(960, 544), "LandscapeLeft LandscapeRight"));
    assert(asked == 0);
    assert(!strcmp(open_window(480, 800), "Portrait PortraitUpsideDown"));
    assert(!strcmp(open_window(600, 600), ""));
    return 0;
}
"""


@pytest.mark.skipif(not shutil.which("cc"), reason="no C compiler")
def test_window_shape_decides_the_orientation(tmp_path):
    source = tmp_path / "screen.c"
    source.write_text("#define FCA_ORIENT 1\n" + sdlapk._SCREEN + _STUBS)
    subprocess.run(["cc", "-std=c11", source, "-o", tmp_path / "screen"], check=True)
    subprocess.run([tmp_path / "screen"], check=True)
