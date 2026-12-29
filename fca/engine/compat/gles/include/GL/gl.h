#ifndef __gl_h_
#define __gl_h_
#define __GL_H__
#include <GLES3/gl32.h>
#include <GLES2/gl2ext.h>
typedef double GLdouble;
typedef double GLclampd;
#define GL_POINT 0x1B00
#define GL_LINE 0x1B01
#define GL_FILL 0x1B02
#define GL_MULTISAMPLE 0x809D
#define GL_PROGRAM_POINT_SIZE 0x8642
#define GL_CLAMP 0x812F
#define GL_DOUBLE 0x140A
#define GL_BGR 0x80E0
#define GL_BGRA 0x80E1
#define GL_QUADS 0x0007
static inline void glPolygonMode(GLenum face, GLenum mode) { (void)face; (void)mode; }
static inline void glPointSize(GLfloat size) { (void)size; }
static inline void glClearDepth(GLdouble depth) { glClearDepthf((GLfloat)depth); }
static inline void glDepthRange(GLdouble near, GLdouble far) { glDepthRangef((GLfloat)near, (GLfloat)far); }
#endif
