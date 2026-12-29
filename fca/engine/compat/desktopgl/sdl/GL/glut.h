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
#ifdef __cplusplus
}
#endif
