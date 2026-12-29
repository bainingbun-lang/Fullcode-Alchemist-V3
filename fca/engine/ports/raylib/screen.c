#include <rcore.c>
#include <stdint.h>

int32_t __real_ANativeWindow_setBuffersGeometry(ANativeWindow *, int32_t, int32_t, int32_t);

int32_t __wrap_ANativeWindow_setBuffersGeometry(ANativeWindow *window, int32_t width, int32_t height, int32_t format)
{
    int sw = CORE.Window.screen.width, sh = CORE.Window.screen.height;
    int dw = CORE.Window.display.width, dh = CORE.Window.display.height;
    if (sw > 0 && sh > 0 && dw > 0 && dh > 0 && (sw > dw || sh > dh) &&
        width == dw && height == dh && window == platform.app->window) {
        int64_t w = sw, h = sh;
        if ((int64_t)sw * dh < (int64_t)sh * dw) w = ((int64_t)sh * dw + dh / 2) / dh;
        else h = ((int64_t)sw * dh + dw / 2) / dw;
        if (w <= 4096 && h <= 4096) {
            int32_t result = __real_ANativeWindow_setBuffersGeometry(window, w, h, format);
            if (result == 0) {
                CORE.Window.renderOffset.x = w - sw;
                CORE.Window.renderOffset.y = h - sh;
                CORE.Window.screenScale = MatrixIdentity();
                return result;
            }
        }
    }
    return __real_ANativeWindow_setBuffersGeometry(window, width, height, format);
}
