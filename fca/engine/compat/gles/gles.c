#include <GLES3/gl31.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int SDL_GL_SetAttribute(int, int);
void *__real_SDL_GL_CreateContext(void *);
void *__real_SDL_GL_GetProcAddress(const char *);
void __real_glShaderSource(GLuint, GLsizei, const GLchar *const *, const GLint *);

void *__wrap_SDL_GL_CreateContext(void *window)
{
    SDL_GL_SetAttribute(21, 4);
    SDL_GL_SetAttribute(17, 3);
    SDL_GL_SetAttribute(18, 0);
    return __real_SDL_GL_CreateContext(window);
}

static const char *es_header(void)
{
    static char header[512];
    GLint major = 3, minor = 0;
    glGetIntegerv(GL_MAJOR_VERSION, &major);
    glGetIntegerv(GL_MINOR_VERSION, &minor);
    snprintf(header, sizeof header,
             "#version %d es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2D;\n"
             "precision highp sampler3D;\nprecision highp sampler2DArray;\nprecision highp sampler2DShadow;\n",
             major > 3 || minor > 0 ? 310 : 300);
    return header;
}

void __wrap_glShaderSource(GLuint shader, GLsizei count, const GLchar *const *strings, const GLint *lengths)
{
    size_t total = 0;
    for (GLsizei i = 0; i < count; i++)
        total += lengths && lengths[i] >= 0 ? (size_t)lengths[i] : strlen(strings[i]);
    char *text = malloc(total + 1), *end = text;
    for (GLsizei i = 0; i < count; i++) {
        size_t size = lengths && lengths[i] >= 0 ? (size_t)lengths[i] : strlen(strings[i]);
        memcpy(end, strings[i], size);
        end += size;
    }
    *end = 0;
    char *version = strstr(text, "#version");
    char *rest = version ? strchr(version, '\n') : NULL;
    if (rest && atoi(version + 8) >= 130) {
        const char *header = es_header(), *es = strstr(version, " es");
        if (!es || es > rest) {
            char *changed = malloc(strlen(header) + strlen(rest) + 1);
            strcpy(changed, header);
            strcat(changed, rest + 1);
            free(text);
            text = changed;
        }
    }
    const GLchar *fixed = text;
    __real_glShaderSource(shader, 1, &fixed, NULL);
    free(text);
}

static const GLubyte *desktop_string(GLenum name)
{
    if (name == GL_VERSION) return (const GLubyte *)"3.3.0 FCA";
    if (name == GL_SHADING_LANGUAGE_VERSION) return (const GLubyte *)"3.30";
    return glGetString(name);
}

void *__wrap_SDL_GL_GetProcAddress(const char *name)
{
    if (!strcmp(name, "glShaderSource")) return (void *)__wrap_glShaderSource;
    if (!strcmp(name, "glGetString")) return (void *)desktop_string;
    return __real_SDL_GL_GetProcAddress(name);
}
