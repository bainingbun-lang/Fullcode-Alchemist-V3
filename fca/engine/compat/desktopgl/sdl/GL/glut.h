#pragma once
#include <GL/gl.h>
#include <GL/glu.h>

#define GLUT_RGB 0
#define GLUT_RGBA 0
#define GLUT_SINGLE 0
#define GLUT_DOUBLE 2
#define GLUT_ALPHA 8
#define GLUT_DEPTH 16
#define GLUT_STENCIL 32
#define GLUT_LEFT_BUTTON 0
#define GLUT_MIDDLE_BUTTON 1
#define GLUT_RIGHT_BUTTON 2
#define GLUT_DOWN 0
#define GLUT_UP 1
#define GLUT_KEY_LEFT 100
#define GLUT_KEY_UP 101
#define GLUT_KEY_RIGHT 102
#define GLUT_KEY_DOWN 103
#define GLUT_WINDOW_WIDTH 102
#define GLUT_WINDOW_HEIGHT 103
#define GLUT_ELAPSED_TIME 700
#define GLUT_ACTIVE_SHIFT 1
#define GLUT_ACTIVE_CTRL 2
#define GLUT_ACTIVE_ALT 4
#define GLUT_KEY_REPEAT_OFF 0
#define GLUT_KEY_REPEAT_ON 1
#define GLUT_CURSOR_NONE 101
#define GLUT_ACTION_ON_WINDOW_CLOSE 0x01F9
#define GLUT_ACTION_GLUTMAINLOOP_RETURNS 1
#define GLUT_BITMAP_9_BY_15 ((void *)2)
#define GLUT_BITMAP_8_BY_13 ((void *)3)
#define GLUT_BITMAP_TIMES_ROMAN_10 ((void *)4)
#define GLUT_BITMAP_TIMES_ROMAN_24 ((void *)5)
#define GLUT_BITMAP_HELVETICA_10 ((void *)6)
#define GLUT_BITMAP_HELVETICA_12 ((void *)7)
#define GLUT_BITMAP_HELVETICA_18 ((void *)8)
#define GLUT_STROKE_ROMAN ((void *)0)
#define GLUT_STROKE_MONO_ROMAN ((void *)1)

#ifdef __cplusplus
extern "C" {
#endif
void glutInit(int *, char **);
void glutInitDisplayMode(unsigned);
void glutInitWindowSize(int, int);
void glutInitWindowPosition(int, int);
int glutCreateWindow(const char *);
void glutDisplayFunc(void (*)(void));
void glutTimerFunc(unsigned, void (*)(int), int);
void glutIdleFunc(void (*)(void));
void glutReshapeFunc(void (*)(int, int));
void glutKeyboardFunc(void (*)(unsigned char, int, int));
void glutSpecialFunc(void (*)(int, int, int));
void glutMouseFunc(void (*)(int, int, int, int));
void glutMotionFunc(void (*)(int, int));
void glutPassiveMotionFunc(void (*)(int, int));
int glutGet(int);
void glutSwapBuffers(void);
void glutPostRedisplay(void);
void glutMainLoop(void);
void glutLeaveMainLoop(void);
void glutKeyboardUpFunc(void (*)(unsigned char, int, int));
void glutSpecialUpFunc(void (*)(int, int, int));
void glutIgnoreKeyRepeat(int);
void glutSetKeyRepeat(int);
void glutFullScreen(void);
void glutReshapeWindow(int, int);
void glutPositionWindow(int, int);
void glutSetCursor(int);
void glutSetWindowTitle(const char *);
void glutSetOption(int, int);
void glutVisibilityFunc(void (*)(int));
void glutEntryFunc(void (*)(int));
void glutCloseFunc(void (*)(void));
void glutDestroyWindow(int);
int glutCreateMenu(void (*)(int));
void glutAddMenuEntry(const char *, int);
void glutAddSubMenu(const char *, int);
void glutAttachMenu(int);
int glutGetModifiers(void);
void glutBitmapCharacter(void *, int);
int glutBitmapWidth(void *, int);
int glutBitmapHeight(void *);
int glutBitmapLength(void *, const unsigned char *);
void glutBitmapString(void *, const unsigned char *);
void glutStrokeCharacter(void *, int);
int glutStrokeWidth(void *, int);
void glutSolidCube(double);
void glutWireCube(double);
void glutSolidSphere(double, int, int);
void glutWireSphere(double, int, int);
#ifdef __cplusplus
}
#endif
