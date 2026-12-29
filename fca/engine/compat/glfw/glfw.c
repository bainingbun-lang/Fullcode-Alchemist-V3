#define GLFW_INCLUDE_NONE
#include <GLFW/glfw3.h>
#include <SDL.h>
#include <stdlib.h>
#include <string.h>

struct GLFWwindow {
    SDL_Window *window;
    SDL_GLContext context;
    int width, height, close, cursor_mode;
    double cursor_x, cursor_y;
    void *user;
    char keys[GLFW_KEY_LAST + 1], buttons[GLFW_MOUSE_BUTTON_LAST + 1];
    GLFWkeyfun key;
    GLFWcharfun character;
    GLFWcharmodsfun charmods;
    GLFWmousebuttonfun button;
    GLFWcursorposfun cursor;
    GLFWcursorenterfun enter;
    GLFWscrollfun scroll;
    GLFWwindowsizefun size;
    GLFWframebuffersizefun framebuffer;
    GLFWwindowclosefun closing;
    GLFWwindowrefreshfun refresh;
    GLFWwindowfocusfun focus;
    GLFWwindowiconifyfun iconify;
    GLFWwindowposfun position;
    GLFWwindowmaximizefun maximize;
    GLFWwindowcontentscalefun content_scale;
    GLFWdropfun drop;
};

static GLFWwindow *main_window;
static GLFWerrorfun error_callback;
static int announced, hint_samples, started;
static Uint64 time_origin;

static void report(int code, const char *text) { if (error_callback) error_callback(code, text); }

int glfwInit(void)
{
    if (started) return GLFW_TRUE;
    SDL_SetMainReady();
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER | SDL_INIT_EVENTS) != 0) {
        report(GLFW_PLATFORM_ERROR, SDL_GetError());
        return GLFW_FALSE;
    }
    started = 1;
    time_origin = SDL_GetPerformanceCounter();
    return GLFW_TRUE;
}

void glfwTerminate(void)
{
    if (main_window) glfwDestroyWindow(main_window);
    if (started) SDL_Quit();
    started = 0;
}

void glfwInitHint(int hint, int value) {}
void glfwGetVersion(int *major, int *minor, int *rev)
{
    if (major) *major = GLFW_VERSION_MAJOR;
    if (minor) *minor = GLFW_VERSION_MINOR;
    if (rev) *rev = GLFW_VERSION_REVISION;
}
const char *glfwGetVersionString(void) { return "3.4 FCA SDL2"; }
int glfwGetError(const char **description) { if (description) *description = NULL; return GLFW_NO_ERROR; }
GLFWerrorfun glfwSetErrorCallback(GLFWerrorfun callback)
{
    GLFWerrorfun previous = error_callback;
    error_callback = callback;
    return previous;
}
int glfwGetPlatform(void) { return GLFW_PLATFORM_X11; }
int glfwPlatformSupported(int platform) { return platform == GLFW_PLATFORM_X11; }

static SDL_DisplayMode display(void)
{
    SDL_DisplayMode mode;
    if (SDL_GetDesktopDisplayMode(0, &mode) != 0) { mode.w = 1280; mode.h = 720; mode.refresh_rate = 60; }
    return mode;
}

static GLFWmonitor *monitor_list[1];
GLFWmonitor *glfwGetPrimaryMonitor(void) { return (GLFWmonitor *)&hint_samples; }
GLFWmonitor **glfwGetMonitors(int *count)
{
    monitor_list[0] = glfwGetPrimaryMonitor();
    if (count) *count = 1;
    return monitor_list;
}
const GLFWvidmode *glfwGetVideoMode(GLFWmonitor *monitor)
{
    static GLFWvidmode mode;
    SDL_DisplayMode found = display();
    mode.width = found.w;
    mode.height = found.h;
    mode.redBits = mode.greenBits = mode.blueBits = 8;
    mode.refreshRate = found.refresh_rate ? found.refresh_rate : 60;
    return &mode;
}
const GLFWvidmode *glfwGetVideoModes(GLFWmonitor *monitor, int *count) { if (count) *count = 1; return glfwGetVideoMode(monitor); }
void glfwGetMonitorPos(GLFWmonitor *monitor, int *x, int *y) { if (x) *x = 0; if (y) *y = 0; }
void glfwGetMonitorWorkarea(GLFWmonitor *monitor, int *x, int *y, int *w, int *h)
{
    SDL_DisplayMode mode = display();
    if (x) *x = 0;
    if (y) *y = 0;
    if (w) *w = mode.w;
    if (h) *h = mode.h;
}
void glfwGetMonitorPhysicalSize(GLFWmonitor *monitor, int *w, int *h) { if (w) *w = 520; if (h) *h = 290; }
void glfwGetMonitorContentScale(GLFWmonitor *monitor, float *x, float *y) { if (x) *x = 1; if (y) *y = 1; }
const char *glfwGetMonitorName(GLFWmonitor *monitor) { return "Android"; }
void glfwSetMonitorUserPointer(GLFWmonitor *monitor, void *pointer) {}
void *glfwGetMonitorUserPointer(GLFWmonitor *monitor) { return NULL; }
GLFWmonitorfun glfwSetMonitorCallback(GLFWmonitorfun callback) { return NULL; }
void glfwSetGamma(GLFWmonitor *monitor, float gamma) {}
const GLFWgammaramp *glfwGetGammaRamp(GLFWmonitor *monitor) { return NULL; }
void glfwSetGammaRamp(GLFWmonitor *monitor, const GLFWgammaramp *ramp) {}

void glfwDefaultWindowHints(void) { hint_samples = 0; }
void glfwWindowHint(int hint, int value) { if (hint == GLFW_SAMPLES) hint_samples = value; }
void glfwWindowHintString(int hint, const char *value) {}

GLFWwindow *glfwCreateWindow(int width, int height, const char *title, GLFWmonitor *monitor, GLFWwindow *share)
{
    if (main_window || !glfwInit()) return NULL;
    GLFWwindow *window = calloc(1, sizeof *window);
    SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE, 24);
    SDL_GL_SetAttribute(SDL_GL_STENCIL_SIZE, 8);
    SDL_GL_SetAttribute(SDL_GL_DOUBLEBUFFER, 1);
    window->window = SDL_CreateWindow(title, 0, 0, width, height, SDL_WINDOW_OPENGL | SDL_WINDOW_FULLSCREEN_DESKTOP);
    if (window->window) window->context = SDL_GL_CreateContext(window->window);
    if (!window->context) {
        report(GLFW_PLATFORM_ERROR, SDL_GetError());
        if (window->window) SDL_DestroyWindow(window->window);
        free(window);
        return NULL;
    }
    window->width = width > 0 ? width : display().w;
    window->height = height > 0 ? height : display().h;
    window->cursor_mode = GLFW_CURSOR_NORMAL;
    window->cursor_x = window->width / 2.0;
    window->cursor_y = window->height / 2.0;
    announced = 0;
    return main_window = window;
}

void glfwDestroyWindow(GLFWwindow *window)
{
    if (!window) return;
    SDL_GL_DeleteContext(window->context);
    SDL_DestroyWindow(window->window);
    if (window == main_window) main_window = NULL;
    free(window);
}

int glfwWindowShouldClose(GLFWwindow *window) { return window ? window->close : GLFW_TRUE; }
void glfwSetWindowShouldClose(GLFWwindow *window, int value) { if (window) window->close = value; }
const char *glfwGetWindowTitle(GLFWwindow *window) { return SDL_GetWindowTitle(window->window); }
void glfwSetWindowTitle(GLFWwindow *window, const char *title) {}
void glfwSetWindowIcon(GLFWwindow *window, int count, const GLFWimage *images) {}
void glfwGetWindowPos(GLFWwindow *window, int *x, int *y) { if (x) *x = 0; if (y) *y = 0; }
void glfwSetWindowPos(GLFWwindow *window, int x, int y) {}
void glfwGetWindowSize(GLFWwindow *window, int *w, int *h) { if (w) *w = window->width; if (h) *h = window->height; }
void glfwSetWindowSizeLimits(GLFWwindow *window, int a, int b, int c, int d) {}
void glfwSetWindowAspectRatio(GLFWwindow *window, int a, int b) {}
void glfwSetWindowSize(GLFWwindow *window, int w, int h) {}
void glfwGetFramebufferSize(GLFWwindow *window, int *w, int *h) { SDL_GL_GetDrawableSize(window->window, w, h); }
void glfwGetWindowFrameSize(GLFWwindow *window, int *a, int *b, int *c, int *d)
{
    if (a) *a = 0;
    if (b) *b = 0;
    if (c) *c = 0;
    if (d) *d = 0;
}
void glfwGetWindowContentScale(GLFWwindow *window, float *x, float *y) { if (x) *x = 1; if (y) *y = 1; }
float glfwGetWindowOpacity(GLFWwindow *window) { return 1; }
void glfwSetWindowOpacity(GLFWwindow *window, float opacity) {}
void glfwIconifyWindow(GLFWwindow *window) {}
void glfwRestoreWindow(GLFWwindow *window) {}
void glfwMaximizeWindow(GLFWwindow *window) {}
void glfwShowWindow(GLFWwindow *window) {}
void glfwHideWindow(GLFWwindow *window) {}
void glfwFocusWindow(GLFWwindow *window) {}
void glfwRequestWindowAttention(GLFWwindow *window) {}
GLFWmonitor *glfwGetWindowMonitor(GLFWwindow *window) { return NULL; }
void glfwSetWindowMonitor(GLFWwindow *window, GLFWmonitor *monitor, int x, int y, int w, int h, int rate) {}
int glfwGetWindowAttrib(GLFWwindow *window, int attribute)
{
    return attribute == GLFW_FOCUSED || attribute == GLFW_VISIBLE || attribute == GLFW_HOVERED;
}
void glfwSetWindowAttrib(GLFWwindow *window, int attribute, int value) {}
void glfwSetWindowUserPointer(GLFWwindow *window, void *pointer) { window->user = pointer; }
void *glfwGetWindowUserPointer(GLFWwindow *window) { return window->user; }

#define SETTER(name, type, field) \
    type name(GLFWwindow *window, type callback) { type previous = window->field; window->field = callback; return previous; }
SETTER(glfwSetKeyCallback, GLFWkeyfun, key)
SETTER(glfwSetCharCallback, GLFWcharfun, character)
SETTER(glfwSetCharModsCallback, GLFWcharmodsfun, charmods)
SETTER(glfwSetMouseButtonCallback, GLFWmousebuttonfun, button)
SETTER(glfwSetCursorPosCallback, GLFWcursorposfun, cursor)
SETTER(glfwSetCursorEnterCallback, GLFWcursorenterfun, enter)
SETTER(glfwSetScrollCallback, GLFWscrollfun, scroll)
SETTER(glfwSetWindowSizeCallback, GLFWwindowsizefun, size)
SETTER(glfwSetFramebufferSizeCallback, GLFWframebuffersizefun, framebuffer)
SETTER(glfwSetWindowCloseCallback, GLFWwindowclosefun, closing)
SETTER(glfwSetWindowRefreshCallback, GLFWwindowrefreshfun, refresh)
SETTER(glfwSetWindowFocusCallback, GLFWwindowfocusfun, focus)
SETTER(glfwSetWindowIconifyCallback, GLFWwindowiconifyfun, iconify)
SETTER(glfwSetWindowPosCallback, GLFWwindowposfun, position)
SETTER(glfwSetWindowMaximizeCallback, GLFWwindowmaximizefun, maximize)
SETTER(glfwSetWindowContentScaleCallback, GLFWwindowcontentscalefun, content_scale)
SETTER(glfwSetDropCallback, GLFWdropfun, drop)

static int translate(SDL_Scancode code)
{
    if (code >= SDL_SCANCODE_A && code <= SDL_SCANCODE_Z) return GLFW_KEY_A + (code - SDL_SCANCODE_A);
    if (code >= SDL_SCANCODE_1 && code <= SDL_SCANCODE_9) return GLFW_KEY_1 + (code - SDL_SCANCODE_1);
    if (code >= SDL_SCANCODE_F1 && code <= SDL_SCANCODE_F12) return GLFW_KEY_F1 + (code - SDL_SCANCODE_F1);
    if (code >= SDL_SCANCODE_KP_1 && code <= SDL_SCANCODE_KP_9) return GLFW_KEY_KP_1 + (code - SDL_SCANCODE_KP_1);
    switch (code) {
    case SDL_SCANCODE_0: return GLFW_KEY_0;
    case SDL_SCANCODE_KP_0: return GLFW_KEY_KP_0;
    case SDL_SCANCODE_SPACE: return GLFW_KEY_SPACE;
    case SDL_SCANCODE_RETURN: return GLFW_KEY_ENTER;
    case SDL_SCANCODE_KP_ENTER: return GLFW_KEY_KP_ENTER;
    case SDL_SCANCODE_ESCAPE: return GLFW_KEY_ESCAPE;
    case SDL_SCANCODE_AC_BACK: return GLFW_KEY_ESCAPE;
    case SDL_SCANCODE_TAB: return GLFW_KEY_TAB;
    case SDL_SCANCODE_BACKSPACE: return GLFW_KEY_BACKSPACE;
    case SDL_SCANCODE_INSERT: return GLFW_KEY_INSERT;
    case SDL_SCANCODE_DELETE: return GLFW_KEY_DELETE;
    case SDL_SCANCODE_RIGHT: return GLFW_KEY_RIGHT;
    case SDL_SCANCODE_LEFT: return GLFW_KEY_LEFT;
    case SDL_SCANCODE_DOWN: return GLFW_KEY_DOWN;
    case SDL_SCANCODE_UP: return GLFW_KEY_UP;
    case SDL_SCANCODE_PAGEUP: return GLFW_KEY_PAGE_UP;
    case SDL_SCANCODE_PAGEDOWN: return GLFW_KEY_PAGE_DOWN;
    case SDL_SCANCODE_HOME: return GLFW_KEY_HOME;
    case SDL_SCANCODE_END: return GLFW_KEY_END;
    case SDL_SCANCODE_LSHIFT: return GLFW_KEY_LEFT_SHIFT;
    case SDL_SCANCODE_RSHIFT: return GLFW_KEY_RIGHT_SHIFT;
    case SDL_SCANCODE_LCTRL: return GLFW_KEY_LEFT_CONTROL;
    case SDL_SCANCODE_RCTRL: return GLFW_KEY_RIGHT_CONTROL;
    case SDL_SCANCODE_LALT: return GLFW_KEY_LEFT_ALT;
    case SDL_SCANCODE_RALT: return GLFW_KEY_RIGHT_ALT;
    case SDL_SCANCODE_MINUS: return GLFW_KEY_MINUS;
    case SDL_SCANCODE_EQUALS: return GLFW_KEY_EQUAL;
    case SDL_SCANCODE_LEFTBRACKET: return GLFW_KEY_LEFT_BRACKET;
    case SDL_SCANCODE_RIGHTBRACKET: return GLFW_KEY_RIGHT_BRACKET;
    case SDL_SCANCODE_BACKSLASH: return GLFW_KEY_BACKSLASH;
    case SDL_SCANCODE_SEMICOLON: return GLFW_KEY_SEMICOLON;
    case SDL_SCANCODE_APOSTROPHE: return GLFW_KEY_APOSTROPHE;
    case SDL_SCANCODE_GRAVE: return GLFW_KEY_GRAVE_ACCENT;
    case SDL_SCANCODE_COMMA: return GLFW_KEY_COMMA;
    case SDL_SCANCODE_PERIOD: return GLFW_KEY_PERIOD;
    case SDL_SCANCODE_SLASH: return GLFW_KEY_SLASH;
    default: return GLFW_KEY_UNKNOWN;
    }
}

static int modifiers(void)
{
    SDL_Keymod state = SDL_GetModState();
    return (state & KMOD_SHIFT ? GLFW_MOD_SHIFT : 0) | (state & KMOD_CTRL ? GLFW_MOD_CONTROL : 0)
        | (state & KMOD_ALT ? GLFW_MOD_ALT : 0);
}

static void move(GLFWwindow *window, int x, int y, int dx, int dy)
{
    int width = window->width, height = window->height;
    SDL_GetWindowSize(window->window, &width, &height);
    if (width <= 0 || height <= 0) return;
    double scale_x = (double)window->width / width, scale_y = (double)window->height / height;
    if (window->cursor_mode == GLFW_CURSOR_DISABLED) {
        window->cursor_x += dx * scale_x;
        window->cursor_y += dy * scale_y;
    } else {
        window->cursor_x = x * scale_x;
        window->cursor_y = y * scale_y;
    }
    if (window->cursor) window->cursor(window, window->cursor_x, window->cursor_y);
}

static void press(GLFWwindow *window, int button, int action)
{
    window->buttons[button] = action == GLFW_PRESS ? 1 : 2;
    if (window->button) window->button(window, button, action, modifiers());
}

static void text(GLFWwindow *window, const unsigned char *bytes)
{
    while (*bytes) {
        unsigned value = *bytes++;
        int more = value >= 0xf0 ? 3 : value >= 0xe0 ? 2 : value >= 0xc0 ? 1 : 0;
        if (more) value &= 0x3f >> more;
        while (more-- && *bytes) value = value << 6 | (*bytes++ & 0x3f);
        if (window->character) window->character(window, value);
        if (window->charmods) window->charmods(window, value, modifiers());
    }
}

static void handle(const SDL_Event *event)
{
    GLFWwindow *window = main_window;
    if (!window) return;
    switch (event->type) {
    case SDL_QUIT:
        window->close = GLFW_TRUE;
        if (window->closing) window->closing(window);
        break;
    case SDL_KEYDOWN:
    case SDL_KEYUP: {
        int key = translate(event->key.keysym.scancode);
        int action = event->type == SDL_KEYUP ? GLFW_RELEASE : event->key.repeat ? GLFW_REPEAT : GLFW_PRESS;
        if (key >= 0) window->keys[key] = action == GLFW_RELEASE ? 2 : 1;
        if (window->key) window->key(window, key, event->key.keysym.scancode, action, modifiers());
        break;
    }
    case SDL_TEXTINPUT:
        text(window, (const unsigned char *)event->text.text);
        break;
    case SDL_MOUSEMOTION:
        move(window, event->motion.x, event->motion.y, event->motion.xrel, event->motion.yrel);
        break;
    case SDL_MOUSEBUTTONDOWN:
    case SDL_MOUSEBUTTONUP: {
        int button = event->button.button == SDL_BUTTON_RIGHT ? GLFW_MOUSE_BUTTON_RIGHT
            : event->button.button == SDL_BUTTON_MIDDLE ? GLFW_MOUSE_BUTTON_MIDDLE : GLFW_MOUSE_BUTTON_LEFT;
        if (window->cursor_mode != GLFW_CURSOR_DISABLED) move(window, event->button.x, event->button.y, 0, 0);
        press(window, button, event->type == SDL_MOUSEBUTTONDOWN ? GLFW_PRESS : GLFW_RELEASE);
        break;
    }
    case SDL_MOUSEWHEEL:
        if (window->scroll) window->scroll(window, event->wheel.x, event->wheel.y);
        break;
    case SDL_WINDOWEVENT:
        if (event->window.event == SDL_WINDOWEVENT_SIZE_CHANGED) announced = 0;
        break;
    }
}

static void announce(void)
{
    GLFWwindow *window = main_window;
    if (!window || announced) return;
    int width, height;
    SDL_GL_GetDrawableSize(window->window, &width, &height);
    announced = 1;
    if (window->framebuffer) window->framebuffer(window, width, height);
    if (window->size) window->size(window, window->width, window->height);
}

void glfwPollEvents(void)
{
    SDL_Event event;
    announce();
    while (SDL_PollEvent(&event)) handle(&event);
}
void glfwWaitEventsTimeout(double timeout)
{
    SDL_Event event;
    announce();
    if (SDL_WaitEventTimeout(&event, (int)(timeout * 1000))) handle(&event);
    glfwPollEvents();
}
void glfwWaitEvents(void) { glfwWaitEventsTimeout(0.1); }
void glfwPostEmptyEvent(void)
{
    SDL_Event event = {0};
    event.type = SDL_USEREVENT;
    SDL_PushEvent(&event);
}

int glfwGetInputMode(GLFWwindow *window, int mode) { return mode == GLFW_CURSOR ? window->cursor_mode : 0; }
void glfwSetInputMode(GLFWwindow *window, int mode, int value) { if (mode == GLFW_CURSOR) window->cursor_mode = value; }
int glfwRawMouseMotionSupported(void) { return GLFW_FALSE; }
const char *glfwGetKeyName(int key, int scancode)
{
    static char name[2];
    if (key >= GLFW_KEY_A && key <= GLFW_KEY_Z) name[0] = 'a' + key - GLFW_KEY_A;
    else if (key >= GLFW_KEY_0 && key <= GLFW_KEY_9) name[0] = '0' + key - GLFW_KEY_0;
    else return NULL;
    return name;
}
int glfwGetKeyScancode(int key)
{
    for (int code = 0; code < SDL_NUM_SCANCODES; code++)
        if (translate(code) == key) return code;
    return -1;
}
static int state(char *value)
{
    int pressed = *value != 0;
    if (*value == 2) *value = 0;
    return pressed ? GLFW_PRESS : GLFW_RELEASE;
}
int glfwGetKey(GLFWwindow *window, int key) { return key >= 0 && key <= GLFW_KEY_LAST ? state(&window->keys[key]) : GLFW_RELEASE; }
int glfwGetMouseButton(GLFWwindow *window, int button)
{
    return button >= 0 && button <= GLFW_MOUSE_BUTTON_LAST ? state(&window->buttons[button]) : GLFW_RELEASE;
}
void glfwGetCursorPos(GLFWwindow *window, double *x, double *y) { if (x) *x = window->cursor_x; if (y) *y = window->cursor_y; }
void glfwSetCursorPos(GLFWwindow *window, double x, double y) { window->cursor_x = x; window->cursor_y = y; }
GLFWcursor *glfwCreateCursor(const GLFWimage *image, int x, int y) { return NULL; }
GLFWcursor *glfwCreateStandardCursor(int shape) { return NULL; }
void glfwDestroyCursor(GLFWcursor *cursor) {}
void glfwSetCursor(GLFWwindow *window, GLFWcursor *cursor) {}

int glfwJoystickPresent(int joystick) { return GLFW_FALSE; }
const float *glfwGetJoystickAxes(int joystick, int *count) { *count = 0; return NULL; }
const unsigned char *glfwGetJoystickButtons(int joystick, int *count) { *count = 0; return NULL; }
const unsigned char *glfwGetJoystickHats(int joystick, int *count) { *count = 0; return NULL; }
const char *glfwGetJoystickName(int joystick) { return NULL; }
const char *glfwGetJoystickGUID(int joystick) { return NULL; }
void glfwSetJoystickUserPointer(int joystick, void *pointer) {}
void *glfwGetJoystickUserPointer(int joystick) { return NULL; }
int glfwJoystickIsGamepad(int joystick) { return GLFW_FALSE; }
GLFWjoystickfun glfwSetJoystickCallback(GLFWjoystickfun callback) { return NULL; }
int glfwUpdateGamepadMappings(const char *text) { return GLFW_TRUE; }
const char *glfwGetGamepadName(int joystick) { return NULL; }
int glfwGetGamepadState(int joystick, GLFWgamepadstate *state) { return GLFW_FALSE; }
void glfwSetClipboardString(GLFWwindow *window, const char *value) { SDL_SetClipboardText(value); }
const char *glfwGetClipboardString(GLFWwindow *window)
{
    static char *held;
    SDL_free(held);
    return held = SDL_GetClipboardText();
}

double glfwGetTime(void) { return (double)(SDL_GetPerformanceCounter() - time_origin) / SDL_GetPerformanceFrequency(); }
void glfwSetTime(double value) { time_origin = SDL_GetPerformanceCounter() - (Uint64)(value * SDL_GetPerformanceFrequency()); }
uint64_t glfwGetTimerValue(void) { return SDL_GetPerformanceCounter(); }
uint64_t glfwGetTimerFrequency(void) { return SDL_GetPerformanceFrequency(); }

void glfwMakeContextCurrent(GLFWwindow *window)
{
    SDL_GL_MakeCurrent(window ? window->window : NULL, window ? window->context : NULL);
}
GLFWwindow *glfwGetCurrentContext(void) { return SDL_GL_GetCurrentContext() ? main_window : NULL; }
void glfwSwapBuffers(GLFWwindow *window) { announce(); SDL_GL_SwapWindow(window->window); }
void glfwSwapInterval(int interval) { SDL_GL_SetSwapInterval(interval); }
int glfwExtensionSupported(const char *extension) { return SDL_GL_ExtensionSupported(extension); }

typedef void (*viewport_function)(int, int, int, int);
void __real_glViewport(int, int, int, int);

void __wrap_glViewport(int x, int y, int width, int height)
{
    if (main_window && !x && !y && width == main_window->width && height == main_window->height)
        SDL_GL_GetDrawableSize(main_window->window, &width, &height);
    __real_glViewport(x, y, width, height);
}

GLFWglproc glfwGetProcAddress(const char *name)
{
    if (!strcmp(name, "glViewport")) return (GLFWglproc)__wrap_glViewport;
    return (GLFWglproc)SDL_GL_GetProcAddress(name);
}
int glfwVulkanSupported(void) { return GLFW_FALSE; }
const char **glfwGetRequiredInstanceExtensions(uint32_t *count) { if (count) *count = 0; return NULL; }
