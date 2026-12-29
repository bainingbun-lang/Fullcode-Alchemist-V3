#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <GL/glut.h>
#include <math.h>
#include "fca_font.h"

static SDL_Window *window;
static SDL_GLContext context;
static int width = 300, height = 300, dirty, running, resized;
static unsigned mode;
static void (*display)(void), (*idle)(void);
static void (*reshape)(int, int), (*motion)(int, int), (*passive)(int, int);
static void (*keyboard)(unsigned char, int, int), (*keyboard_up)(unsigned char, int, int);
static void (*special)(int, int, int), (*special_up)(int, int, int);
static int ignore_repeat;
static void (*mouse)(int, int, int, int);

void glutInit(int *argc, char **argv) { SDL_Init(SDL_INIT_VIDEO); }
void glutInitDisplayMode(unsigned flags) { mode = flags; }
void glutInitWindowSize(int w, int h) { width = w; height = h; }
void glutInitWindowPosition(int x, int y) {}
void glutDisplayFunc(void (*fn)(void)) { display = fn; }
void glutIdleFunc(void (*fn)(void)) { idle = fn; }
void glutReshapeFunc(void (*fn)(int, int)) { reshape = fn; resized = 1; }
void glutKeyboardFunc(void (*fn)(unsigned char, int, int)) { keyboard = fn; }
void glutSpecialFunc(void (*fn)(int, int, int)) { special = fn; }
void glutKeyboardUpFunc(void (*fn)(unsigned char, int, int)) { keyboard_up = fn; }
void glutSpecialUpFunc(void (*fn)(int, int, int)) { special_up = fn; }
void glutIgnoreKeyRepeat(int ignore) { ignore_repeat = ignore; }
void glutSetKeyRepeat(int mode) { ignore_repeat = mode == 0; }
void glutFullScreen(void) { resized = 1; }
void glutReshapeWindow(int w, int h) {}
void glutPositionWindow(int x, int y) {}
void glutSetCursor(int cursor) {}
void glutSetWindowTitle(const char *title) {}
void glutSetOption(int option, int value) {}
void glutVisibilityFunc(void (*fn)(int)) {}
void glutEntryFunc(void (*fn)(int)) {}
void glutCloseFunc(void (*fn)(void)) {}
void glutDestroyWindow(int id) { running = 0; }
int glutCreateMenu(void (*fn)(int)) { return 1; }
void glutAddMenuEntry(const char *label, int value) {}
void glutAddSubMenu(const char *label, int menu) {}
void glutAttachMenu(int button) {}
int glutGetModifiers(void)
{
    SDL_Keymod state = SDL_GetModState();
    return (state & KMOD_SHIFT ? GLUT_ACTIVE_SHIFT : 0) | (state & KMOD_CTRL ? GLUT_ACTIVE_CTRL : 0)
        | (state & KMOD_ALT ? GLUT_ACTIVE_ALT : 0);
}

static int scale_of(void *font) { return font == GLUT_BITMAP_TIMES_ROMAN_24 || font == GLUT_BITMAP_HELVETICA_18 ? 2 : 1; }

void glutBitmapCharacter(void *font, int character)
{
    int scale = scale_of(font);
    unsigned char rows[32] = {0};
    const unsigned char *glyph = SDLTest_FontData + (character & 255) * 8;
    for (int y = 0; y < 8 * scale; y++) {
        unsigned char bits = glyph[7 - y / scale];
        for (int x = 0; x < 8 * scale; x++)
            if (bits & (1 << (x / scale))) rows[y * scale + x / 8] |= 0x80 >> (x % 8);
    }
    float color[4];
    glGetFloatv(GL_CURRENT_COLOR, color);
    for (int i = 0; i < 4; i++) color[i] = SDL_clamp(color[i], 0.0f, 1.0f);
    glColor4fv(color);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glBitmap(8 * scale, 8 * scale, 0, scale, 8 * scale, 0, rows);
}

int glutBitmapWidth(void *font, int character) { return 8 * scale_of(font); }
int glutBitmapHeight(void *font) { return 10 * scale_of(font); }
int glutBitmapLength(void *font, const unsigned char *text) { return text ? 8 * scale_of(font) * (int)SDL_strlen((const char *)text) : 0; }
void glutBitmapString(void *font, const unsigned char *text)
{
    while (text && *text) glutBitmapCharacter(font, *text++);
}
void glutStrokeCharacter(void *font, int character) {}
int glutStrokeWidth(void *font, int character) { return 0; }

static void cube(double size, GLenum kind)
{
    float h = (float)size / 2;
    for (int axis = 0; axis < 3; axis++)
        for (int side = -1; side <= 1; side += 2) {
            float normal[3] = {0};
            normal[axis] = (float)side;
            glBegin(kind);
            glNormal3fv(normal);
            for (int corner = 0; corner < 4; corner++) {
                float v[3];
                v[axis] = side * h;
                v[(axis + 1) % 3] = corner == 1 || corner == 2 ? h : -h;
                v[(axis + 2) % 3] = corner > 1 ? side * h : -side * h;
                glVertex3fv(v);
            }
            glEnd();
        }
}

static void sphere(double radius, int slices, int stacks, GLenum kind)
{
    for (int i = 0; i < stacks; i++) {
        glBegin(kind);
        for (int j = 0; j <= slices; j++)
            for (int k = 0; k < 2; k++) {
                double polar = M_PI * (i + k) / stacks, turn = 2 * M_PI * j / slices;
                double x = sin(polar) * cos(turn), y = sin(polar) * sin(turn), z = cos(polar);
                glNormal3d(x, y, z);
                glVertex3d(radius * x, radius * y, radius * z);
            }
        glEnd();
    }
}

void glutSolidCube(double size) { cube(size, GL_TRIANGLE_FAN); }
void glutWireCube(double size) { cube(size, GL_LINE_LOOP); }
void glutSolidSphere(double radius, int slices, int stacks) { sphere(radius, slices, stacks, GL_TRIANGLE_STRIP); }
void glutWireSphere(double radius, int slices, int stacks) { sphere(radius, slices, stacks, GL_LINE_STRIP); }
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
    SDL_GL_SetAttribute(SDL_GL_STENCIL_SIZE, 8);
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
    case SDL_KEYDOWN:
    case SDL_KEYUP: {
        int x, y, key = e->key.keysym.sym, down = e->type == SDL_KEYDOWN;
        if (down && e->key.repeat && ignore_repeat) break;
        SDL_GetMouseState(&x, &y);
        void (*plain)(unsigned char, int, int) = down ? keyboard : keyboard_up;
        void (*named)(int, int, int) = down ? special : special_up;
        if (key >= 0 && key < 128 && plain) plain(key, x, y);
        if (!named) break;
        switch (key) {
        case SDLK_LEFT: named(GLUT_KEY_LEFT, x, y); break;
        case SDLK_UP: named(GLUT_KEY_UP, x, y); break;
        case SDLK_RIGHT: named(GLUT_KEY_RIGHT, x, y); break;
        case SDLK_DOWN: named(GLUT_KEY_DOWN, x, y); break;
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

void __real_glReadPixels(GLint, GLint, GLsizei, GLsizei, GLenum, GLenum, void *);

static unsigned stencil_at(GLint x, GLint y)
{
    unsigned value = 0;
    GLint matrix;
    glGetIntegerv(GL_MATRIX_MODE, &matrix);
    glPushAttrib(GL_ALL_ATTRIB_BITS);
    glMatrixMode(GL_PROJECTION);
    glPushMatrix();
    glLoadIdentity();
    glMatrixMode(GL_MODELVIEW);
    glPushMatrix();
    glLoadIdentity();
    glDisable(GL_DEPTH_TEST);
    glDisable(GL_BLEND);
    glDisable(GL_TEXTURE_2D);
    glDisable(GL_LIGHTING);
    glDisable(GL_CULL_FACE);
    glEnable(GL_SCISSOR_TEST);
    glEnable(GL_STENCIL_TEST);
    glScissor(x, y, 1, 1);
    glStencilMask(0);
    glStencilOp(GL_KEEP, GL_KEEP, GL_KEEP);
    glClearColor(0, 0, 0, 1);
    for (int bit = 0; bit < 8; bit++) {
        unsigned char pixel[4] = {0};
        glClear(GL_COLOR_BUFFER_BIT);
        glStencilFunc(GL_EQUAL, 1 << bit, 1 << bit);
        glColor4f(1, 1, 1, 1);
        glRectf(-1, -1, 1, 1);
        __real_glReadPixels(x, y, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
        if (pixel[0] > 127) value |= 1u << bit;
    }
    glMatrixMode(GL_PROJECTION);
    glPopMatrix();
    glMatrixMode(GL_MODELVIEW);
    glPopMatrix();
    glPopAttrib();
    glStencilMask(0xff);
    glMatrixMode(matrix);
    return value;
}

void __wrap_glReadPixels(GLint x, GLint y, GLsizei w, GLsizei h, GLenum format, GLenum type, void *data)
{
    static int picking;
    if (format != GL_STENCIL_INDEX || w != 1 || h != 1 || !display || picking) {
        __real_glReadPixels(x, y, w, h, format, type, data);
        return;
    }
    picking = 1;
    display();
    unsigned value = stencil_at(x, y);
    picking = 0;
    dirty = 1;
    if (type == GL_UNSIGNED_BYTE) *(GLubyte *)data = (GLubyte)value;
    else if (type == GL_FLOAT) *(GLfloat *)data = (GLfloat)value;
    else *(GLuint *)data = value;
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
        } else if (!dirty && !idle && !resized) {
            int timeout = timers ? (int)SDL_min(timers->due - now, 2147483647u) : -1;
            if (SDL_WaitEventTimeout(&event, timeout)) dispatch(&event);
        }
        while (running && SDL_PollEvent(&event)) dispatch(&event);
        if (!running) break;
        if (resized && window) {
            resized = 0;
            resize();
        }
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
