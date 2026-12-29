#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <GL/glut.h>

static SDL_Window *window;
static SDL_GLContext context;
static int width = 300, height = 300, dirty, running;
static unsigned mode;
static void (*display)(void), (*idle)(void);
static void (*reshape)(int, int), (*motion)(int, int), (*passive)(int, int);
static void (*keyboard)(unsigned char, int, int);
static void (*special)(int, int, int);
static void (*mouse)(int, int, int, int);

void glutInit(int *argc, char **argv) { SDL_Init(SDL_INIT_VIDEO); }
void glutInitDisplayMode(unsigned flags) { mode = flags; }
void glutInitWindowSize(int w, int h) { width = w; height = h; }
void glutInitWindowPosition(int x, int y) {}
void glutDisplayFunc(void (*fn)(void)) { display = fn; }
void glutIdleFunc(void (*fn)(void)) { idle = fn; }
void glutReshapeFunc(void (*fn)(int, int)) { reshape = fn; }
void glutKeyboardFunc(void (*fn)(unsigned char, int, int)) { keyboard = fn; }
void glutSpecialFunc(void (*fn)(int, int, int)) { special = fn; }
void glutMouseFunc(void (*fn)(int, int, int, int)) { mouse = fn; }
void glutMotionFunc(void (*fn)(int, int)) { motion = fn; }
void glutPassiveMotionFunc(void (*fn)(int, int)) { passive = fn; }
void glutPostRedisplay(void) { dirty = 1; }
void glutSwapBuffers(void) { SDL_GL_SwapWindow(window); }
void glutLeaveMainLoop(void) { running = 0; }

int glutGet(int key)
{
    switch (key) {
    case GLUT_WINDOW_WIDTH: return width;
    case GLUT_WINDOW_HEIGHT: return height;
    case GLUT_ELAPSED_TIME: return SDL_GetTicks();
    default: return -1;
    }
}

int glutCreateWindow(const char *title)
{
    if (window) return 0;
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
    if (mode & GLUT_DEPTH) SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE, 16);
    if (mode & GLUT_STENCIL) SDL_GL_SetAttribute(SDL_GL_STENCIL_SIZE, 8);
    if (mode & GLUT_ALPHA) SDL_GL_SetAttribute(SDL_GL_ALPHA_SIZE, 8);
    window = SDL_CreateWindow(title, 0, 0, width, height, SDL_WINDOW_OPENGL);
    if (!window) return 0;
    context = SDL_GL_CreateContext(window);
    if (!context) {
        SDL_DestroyWindow(window);
        window = NULL;
        return 0;
    }
    SDL_GL_GetDrawableSize(window, &width, &height);
    return 1;
}

static void resize(void)
{
    SDL_GL_GetDrawableSize(window, &width, &height);
    if (reshape) reshape(width, height);
    else glViewport(0, 0, width, height);
    dirty = 1;
}

static void dispatch(const SDL_Event *e)
{
    switch (e->type) {
    case SDL_QUIT:
        running = 0;
        break;
    case SDL_WINDOWEVENT:
        if (e->window.event == SDL_WINDOWEVENT_SIZE_CHANGED) resize();
        if (e->window.event == SDL_WINDOWEVENT_EXPOSED) dirty = 1;
        if (e->window.event == SDL_WINDOWEVENT_CLOSE) running = 0;
        break;
    case SDL_MOUSEBUTTONDOWN:
    case SDL_MOUSEBUTTONUP:
        if (mouse && e->button.button >= 1 && e->button.button <= 3)
            mouse(e->button.button - 1, e->type == SDL_MOUSEBUTTONDOWN ? GLUT_DOWN : GLUT_UP,
                  e->button.x, e->button.y);
        break;
    case SDL_MOUSEMOTION:
        if (e->motion.state && motion) motion(e->motion.x, e->motion.y);
        if (!e->motion.state && passive) passive(e->motion.x, e->motion.y);
        break;
    case SDL_KEYDOWN: {
        int x, y, key = e->key.keysym.sym;
        SDL_GetMouseState(&x, &y);
        if (key >= 0 && key < 128 && keyboard) keyboard(key, x, y);
        if (!special) break;
        switch (key) {
        case SDLK_LEFT: special(GLUT_KEY_LEFT, x, y); break;
        case SDLK_UP: special(GLUT_KEY_UP, x, y); break;
        case SDLK_RIGHT: special(GLUT_KEY_RIGHT, x, y); break;
        case SDLK_DOWN: special(GLUT_KEY_DOWN, x, y); break;
        }
        break;
    }
    }
}

struct timer {
    Uint64 due;
    void (*callback)(int);
    int value;
    struct timer *next;
};

static struct timer *timers;

void glutTimerFunc(unsigned delay, void (*callback)(int), int value)
{
    struct timer *item = SDL_malloc(sizeof(*item));
    if (!item) return;
    Uint64 due = SDL_GetTicks64() + delay;
    struct timer **slot = &timers;
    while (*slot && (*slot)->due <= due) slot = &(*slot)->next;
    *item = (struct timer){due, callback, value, *slot};
    *slot = item;
}

void glutMainLoop(void)
{
    if (!window) return;
    running = 1;
    resize();
    while (running) {
        SDL_Event event;
        Uint64 now = SDL_GetTicks64();
        if (timers && timers->due <= now) {
            struct timer *item = timers;
            timers = item->next;
            item->callback(item->value);
            SDL_free(item);
        } else if (!dirty && !idle) {
            int timeout = timers ? (int)SDL_min(timers->due - now, 2147483647u) : -1;
            if (SDL_WaitEventTimeout(&event, timeout)) dispatch(&event);
        }
        while (running && SDL_PollEvent(&event)) dispatch(&event);
        if (!running) break;
        if (dirty && display) {
            dirty = 0;
            display();
            if (!(mode & GLUT_DOUBLE)) glutSwapBuffers();
        } else if (idle) idle();
        else dirty = 0;
    }
    while (timers) {
        struct timer *item = timers;
        timers = item->next;
        SDL_free(item);
    }
    SDL_GL_DeleteContext(context);
    SDL_DestroyWindow(window);
    window = NULL;
    SDL_QuitSubSystem(SDL_INIT_VIDEO);
}
